import logging
import queue
import threading

import requests

logger = logging.getLogger(__name__)


class EBPFEventSender:
    def __init__(self, backend_url: str, *, max_queue_size=5000, batch_size=100, flush_seconds=5):
        self.backend_url = backend_url.rstrip("/")
        self.events = queue.Queue(maxsize=max_queue_size)
        self.batch_size = batch_size
        self.flush_seconds = flush_seconds
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="ebpf-backend-sender")
        self._started = False

    def start(self):
        if not self._started:
            self._started = True
            self.thread.start()

    def submit(self, event: dict):
        try:
            self.events.put_nowait(event)
        except queue.Full:
            logger.warning("eBPF sender queue full; dropping event_id=%s", event.get("event_id"))

    def _run(self):
        while not self.stop_event.wait(self.flush_seconds):
            # Kernel events remain queued during the interval and are only
            # processed and sent at the scheduled five-second boundary.
            while True:
                batch = []
                while len(batch) < self.batch_size:
                    try:
                        batch.append(self.events.get_nowait())
                    except queue.Empty:
                        break
                if not batch:
                    break
                try:
                    response = requests.post(
                        f"{self.backend_url}/ebpf/events",
                        json={"events": batch},
                        timeout=(2, 5),
                    )
                    response.raise_for_status()
                    logger.info("Sent %s eBPF events to Backend", len(batch))
                except requests.RequestException:
                    logger.warning("Unable to send eBPF event batch; retaining bounded queue", exc_info=True)
                    for event in reversed(batch):
                        try:
                            self.events.put_nowait(event)
                        except queue.Full:
                            break
                    break

    def close(self):
        self.stop_event.set()
