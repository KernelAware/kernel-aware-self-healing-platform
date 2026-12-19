
import logging
import queue
import threading
import time

import requests

logger = logging.getLogger(__name__)


ALLOWED_EVENTS = {
    "process_start",
    "process_exit",
    "oom_kill",
    "tcp_connect",
    "block_io_latency",
}


class EBPFEventSender:

    def __init__(
        self,
        backend_url,
        *,
        max_queue_size=10000,
        batch_size=100,
        flush_seconds=1,
        max_retries=5
    ):

        if max_queue_size <= 0:
            raise ValueError("Queue capacity must be positive")

        if batch_size <= 0:
            raise ValueError("Batch size must be positive")

        if flush_seconds <= 0:
            raise ValueError("Flush interval must be positive")

        self.endpoint = (
            backend_url.rstrip("/") + "/ebpf/events"
        )

        self.events = queue.Queue(
            maxsize=max_queue_size
        )

        self.batch_size = batch_size
        self.flush_seconds = flush_seconds
        self.max_retries = max_retries

        self.stop_event = threading.Event()

        self.thread = threading.Thread(
            target=self._run,
            daemon=True,
            name="ebpf-backend-sender"
        )

        self.session = requests.Session()

        self._lock = threading.Lock()
        self._started = False

        self.dropped_events = 0

    def start(self):

        with self._lock:

            if self._started:
                return

            self._started = True
            self.thread.start()

    def submit(self, event):

        if event.get("event_type") not in ALLOWED_EVENTS:

            logger.warning(
                "Ignoring unsupported eBPF event: %s",
                event.get("event_type")
            )

            return

        if self.stop_event.is_set():
            return

        try:

            self.events.put_nowait(event)

        except queue.Full:

            self.dropped_events += 1

            # Log every 100 drops, not every event.
            if self.dropped_events % 100 == 1:

                logger.error(
                    "eBPF queue full. Dropped events=%s",
                    self.dropped_events
                )

    def _send_batch(self, batch):

        for attempt in range(self.max_retries + 1):

            try:

                response = self.session.post(
                    self.endpoint,
                    json={"events": batch},
                    timeout=(3, 10)
                )

                response.raise_for_status()

                logger.info(
                    "eBPF batch sent successfully. Events=%s",
                    len(batch)
                )

                return True

            except requests.HTTPError as error:

                response = error.response
                status = response.status_code if response else 0

                # Retry rate limits, timeouts and server errors.
                retryable = (
                    status in (408, 425, 429)
                    or status >= 500
                )

                if not retryable:

                    logger.error(
                        "Backend rejected eBPF batch. "
                        "Status=%s Response=%s",
                        status,
                        response.text[:1000] if response else ""
                    )

                    return True

                logger.warning(
                    "Temporary backend HTTP error: %s",
                    status
                )

            except requests.RequestException as error:

                logger.warning(
                    "eBPF backend connection failed: %s",
                    error
                )

            if attempt < self.max_retries:

                delay = min(2 ** attempt, 8)

                if self.stop_event.wait(delay):
                    break

        logger.error(
            "eBPF batch failed after retries. Dropping batch=%s",
            len(batch)
        )

        return False

    def _run(self):

        pending = []
        last_flush = time.monotonic()

        while (
            not self.stop_event.is_set()
            or not self.events.empty()
            or pending
        ):

            if len(pending) < self.batch_size:

                try:

                    event = self.events.get(
                        timeout=0.05
                    )

                    pending.append(event)

                except queue.Empty:
                    pass

            while len(pending) < self.batch_size:

                try:

                    pending.append(
                        self.events.get_nowait()
                    )

                except queue.Empty:
                    break

            elapsed = time.monotonic() - last_flush

            should_flush = (
                len(pending) >= self.batch_size
                or (
                    pending
                    and elapsed >= self.flush_seconds
                )
                or (
                    pending
                    and self.stop_event.is_set()
                    and self.events.empty()
                )
            )

            if should_flush:

                batch = pending[:self.batch_size]

                self._send_batch(batch)

                pending = pending[len(batch):]

                last_flush = time.monotonic()

        logger.info(
            "eBPF sender stopped. Total dropped=%s",
            self.dropped_events
        )

    def close(self):

        if not self._started:
            return

        self.stop_event.set()

        self.thread.join(timeout=30)

        if self.thread.is_alive():

            logger.error(
                "eBPF sender shutdown timed out. "
                "Pending events=%s",
                self.events.qsize()
            )

            # Do not close a session still being used by the sender.
            return

        self.session.close()
