"""Kafka to FastAPI bridge for normalized eBPF events.

The consumer deliberately keeps Kafka acknowledgement separate from HTTP
delivery.  A source offset is committed only after the existing FastAPI
``/ebpf/events`` endpoint has accepted the complete batch, or after an invalid
message has been durably published to the DLQ.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import random
import signal
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Iterable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

try:  # pragma: no cover - exercised in Kafka/container environments.
    from confluent_kafka import Consumer, KafkaError, Producer, TopicPartition
except ImportError:  # pragma: no cover - allows validation/unit tests without Kafka.
    Consumer = Producer = TopicPartition = None

    class TopicPartition:  # type: ignore[no-redef]
        def __init__(self, topic: str, partition: int, offset: int):
            self.topic, self.partition, self.offset = topic, partition, offset

    class KafkaError:
        PARTITION_EOF = -191

try:  # pragma: no cover - optional observability dependency.
    from prometheus_client import Counter, Histogram, start_http_server
except ImportError:  # pragma: no cover
    Counter = Histogram = None
    start_http_server = None

logger = logging.getLogger("kaisp.ebpf_consumer")


def _metric(factory: Any, name: str, description: str) -> Any:
    if factory is None:
        class Noop:
            def inc(self, _amount: float = 1) -> None: return None
            def observe(self, _amount: float) -> None: return None
        return Noop()
    try:
        return factory(name, description)
    except ValueError:
        return _metric(None, name, description)


MESSAGES_CONSUMED = _metric(Counter, "ebpf_consumer_messages_consumed_total", "eBPF Kafka messages read.")
MESSAGES_PERSISTED = _metric(Counter, "ebpf_consumer_messages_persisted_total", "eBPF events accounted for by the backend.")
MESSAGES_FAILED = _metric(Counter, "ebpf_consumer_messages_failed_total", "eBPF messages that could not be delivered yet.")
MESSAGES_DLQ = _metric(Counter, "ebpf_consumer_messages_dlq_total", "Invalid eBPF messages published to the DLQ.")
RETRIES = _metric(Counter, "ebpf_consumer_retries_total", "Backend delivery retries.")
BATCH_DURATION = _metric(Histogram, "ebpf_consumer_batch_processing_seconds", "eBPF batch processing duration.")
BACKEND_LATENCY = _metric(Histogram, "ebpf_consumer_backend_request_seconds", "Backend request latency.")

MAX_BACKEND_BATCH_SIZE = 500
DEFAULT_TOPIC = "kaisp.ebpf.events"
DEFAULT_DLQ_TOPIC = "kaisp.ebpf.events.dlq"
RETRYABLE_HTTP_STATUSES = {408, 425, 429}


class InvalidEvent(ValueError):
    """The event cannot satisfy the backend's EBPFEvent contract."""


class TemporaryBackendError(RuntimeError):
    """The backend may become available again."""


class PermanentBackendError(RuntimeError):
    """The backend rejected a request for a non-transient reason."""


@dataclass
class ConsumedEvent:
    message: Any
    event: dict[str, Any]


@dataclass(frozen=True)
class ConsumerConfig:
    bootstrap_servers: str = "localhost:9092"
    topic: str = DEFAULT_TOPIC
    dlq_topic: str = DEFAULT_DLQ_TOPIC
    group_id: str = "kaisp-ebpf-backend-consumer"
    auto_offset_reset: str = "earliest"
    enable_auto_commit: bool = False
    backend_url: str = "http://localhost:8000"
    batch_size: int = 100
    flush_seconds: float = 1.0
    backend_timeout_seconds: float = 15.0
    initial_retry_delay: float = 1.0
    max_retry_delay: float = 60.0
    retry_multiplier: float = 2.0
    max_retries: int = 0  # zero means retry indefinitely; events are never dropped.
    dlq_delivery_timeout_seconds: float = 15.0
    shutdown_grace_seconds: float = 30.0

    @classmethod
    def from_env(cls) -> "ConsumerConfig":
        batch_size = min(
            MAX_BACKEND_BATCH_SIZE,
            max(1, int(os.getenv("EBPF_CONSUMER_BATCH_SIZE", "100"))),
        )
        return cls(
            bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
            topic=os.getenv("KAFKA_EBPF_TOPIC", DEFAULT_TOPIC),
            dlq_topic=os.getenv("KAFKA_EBPF_DLQ_TOPIC", DEFAULT_DLQ_TOPIC),
            group_id=os.getenv("KAFKA_EBPF_GROUP_ID", "kaisp-ebpf-backend-consumer"),
            auto_offset_reset=os.getenv("KAFKA_AUTO_OFFSET_RESET", "earliest"),
            enable_auto_commit=_env_bool("KAFKA_ENABLE_AUTO_COMMIT", False),
            backend_url=os.getenv("KAISP_BACKEND_URL", "http://localhost:8000").rstrip("/"),
            batch_size=batch_size,
            flush_seconds=max(0.01, float(os.getenv("EBPF_CONSUMER_FLUSH_SECONDS", "1"))),
            backend_timeout_seconds=max(0.1, float(os.getenv("KAISP_BACKEND_TIMEOUT_SECONDS", "15"))),
            initial_retry_delay=max(0.01, float(os.getenv("EBPF_CONSUMER_RETRY_INITIAL_SECONDS", "1"))),
            max_retry_delay=max(0.01, float(os.getenv("EBPF_CONSUMER_RETRY_MAX_SECONDS", "60"))),
            retry_multiplier=max(1.0, float(os.getenv("EBPF_CONSUMER_RETRY_MULTIPLIER", "2"))),
            max_retries=max(0, int(os.getenv("EBPF_CONSUMER_MAX_RETRIES", "0"))),
            dlq_delivery_timeout_seconds=max(0.1, float(os.getenv("EBPF_CONSUMER_DLQ_TIMEOUT_SECONDS", "15"))),
            shutdown_grace_seconds=max(0.1, float(os.getenv("EBPF_CONSUMER_SHUTDOWN_GRACE_SECONDS", "30"))),
        )


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _decode_bytes(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _fallback_validate(event: Any) -> None:
    """Small fallback for local tests when the backend schema is unavailable.

    In the container, ``schemas.ebpf.EBPFEvent`` is copied from the existing
    backend and is the authoritative validator.  This fallback only keeps the
    module importable in a minimal development environment.
    """

    if not isinstance(event, dict):
        raise InvalidEvent("event must be a JSON object")
    required = {"event_id", "system_id", "event_type", "timestamp"}
    missing = sorted(required - event.keys())
    if missing:
        raise InvalidEvent(f"missing required field(s): {', '.join(missing)}")
    if not isinstance(event["event_id"], str) or not event["event_id"].strip():
        raise InvalidEvent("event_id must be a non-empty string")
    if not isinstance(event["system_id"], int) or isinstance(event["system_id"], bool) or event["system_id"] <= 0:
        raise InvalidEvent("system_id must be a positive integer")
    valid_types = {
        "process_start", "process_exit", "process_exec", "oom_kill", "tcp_connect",
        "tcp_close", "tcp_retransmit", "tcp_reset", "sched_switch", "page_fault",
        "block_io_latency", "signal_send",
        "sched_wakeup", "sched_migrate_task", "mm_page_alloc", "mm_page_free",
        "mm_vmscan_direct_reclaim_begin", "block_rq_requeue", "inet_sock_set_state",
        "packet_drop", "workqueue_execute_start", "workqueue_execute_end",
        "block_rq_issue", "block_rq_complete",
    }
    if not isinstance(event["event_type"], str) or event["event_type"].lower().strip() not in valid_types:
        raise InvalidEvent("unsupported eBPF event type")
    timestamp = event["timestamp"]
    if isinstance(timestamp, (int, float)):
        if timestamp <= 0:
            raise InvalidEvent("timestamp must be positive")
    elif isinstance(timestamp, str):
        try:
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError as error:
            raise InvalidEvent("timestamp must be an ISO-8601 datetime") from error
    else:
        raise InvalidEvent("timestamp must be an ISO-8601 datetime")
    if "severity" in event and str(event["severity"]).lower().strip() not in {"info", "warning", "error", "critical"}:
        raise InvalidEvent("unsupported severity")
    if "event_details" in event and not isinstance(event["event_details"], dict):
        raise InvalidEvent("event_details must be an object")


def validate_event(event: Any) -> dict[str, Any]:
    """Validate using the backend's exact Pydantic schema when available.

    The original dictionary is returned so no producer fields are renamed or
    normalized before the existing backend receives them.
    """

    if not isinstance(event, dict):
        raise InvalidEvent("event must be a JSON object")
    try:
        from schemas.ebpf import EBPFEvent  # type: ignore
    except (ImportError, ModuleNotFoundError):
        _fallback_validate(event)
    else:
        try:
            EBPFEvent.model_validate(event)
        except Exception as error:
            raise InvalidEvent(str(error)) from error
    return event


def correlate_event(event: dict[str, Any]) -> dict[str, Any]:
    """Attach a stable process/system grouping key for downstream correlation.

    PID/TGID values are the kernel identity available on every normalized
    event. Events without a process identity remain independently addressable.
    The original event fields are preserved; correlation metadata is additive.
    """

    correlated = dict(event)
    details = dict(event.get("event_details") or {})
    system_id = event["system_id"]
    process_id = event.get("tgid") or event.get("pid")
    if process_id is not None:
        correlation_id = f"process:{system_id}:{process_id}"
        scope = "process"
    else:
        correlation_id = f"event:{system_id}:{event['event_id']}"
        scope = "event"
    details.setdefault("correlation_id", correlation_id)
    details.setdefault("correlation_scope", scope)
    correlated["event_details"] = details
    return correlated


class BackendClient:
    """HTTP client for the existing FastAPI ingestion endpoint."""

    def __init__(self, base_url: str, timeout_seconds: float = 15.0, opener: Callable[..., Any] | None = None):
        self.url = f"{base_url.rstrip('/')}/ebpf/events"
        self.timeout_seconds = timeout_seconds
        self._opener = opener or urlopen

    def send_batch(self, events: list[dict[str, Any]]) -> dict[str, Any]:
        payload = json.dumps({"events": events}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        request = Request(self.url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with self._opener(request, timeout=self.timeout_seconds) as response:
                status = getattr(response, "status", response.getcode())
                raw_body = response.read()
        except HTTPError as error:
            if error.code in RETRYABLE_HTTP_STATUSES or 500 <= error.code < 600:
                raise TemporaryBackendError(f"backend HTTP {error.code}") from error
            raise PermanentBackendError(f"backend HTTP {error.code}") from error
        except (URLError, TimeoutError, OSError) as error:
            raise TemporaryBackendError(str(error)) from error

        if status in RETRYABLE_HTTP_STATUSES or 500 <= status < 600:
            raise TemporaryBackendError(f"backend HTTP {status}")
        if not 200 <= status < 300:
            raise PermanentBackendError(f"backend HTTP {status}")
        try:
            result = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise TemporaryBackendError("backend returned invalid JSON") from error
        accepted = int(result.get("accepted", 0))
        duplicates = int(result.get("duplicates", 0))
        rejected = int(result.get("rejected", 0))
        if accepted + duplicates != len(events) or rejected:
            raise TemporaryBackendError(
                f"backend did not account for all events: accepted={accepted} duplicates={duplicates} rejected={rejected} expected={len(events)}"
            )
        return result


class DLQPublisher:
    """Publishes an invalid source record and waits for Kafka confirmation."""

    def __init__(self, producer: Any, topic: str, timeout_seconds: float):
        self.producer = producer
        self.topic = topic
        self.timeout_seconds = timeout_seconds

    def publish(self, message: Any, reason: str) -> None:
        raw_value = message.value()
        raw_bytes = raw_value if isinstance(raw_value, bytes) else str(raw_value or "").encode("utf-8")
        envelope = {
            "original_message": raw_bytes.decode("utf-8", errors="replace"),
            "original_message_base64": base64.b64encode(raw_bytes).decode("ascii"),
            "original_key": _decode_bytes(message.key()),
            "original_topic": message.topic(),
            "original_partition": message.partition(),
            "original_offset": message.offset(),
            "error_reason": reason,
            "failure_timestamp": datetime.now(timezone.utc).isoformat(),
        }
        delivered = threading.Event()
        delivery_error: list[Any] = []

        def callback(error: Any, _record: Any) -> None:
            if error is not None:
                delivery_error.append(error)
            delivered.set()

        self.producer.produce(
            self.topic,
            key=_decode_bytes(message.key()),
            value=json.dumps(envelope, ensure_ascii=False, separators=(",", ":")),
            on_delivery=callback,
        )
        deadline = time.monotonic() + self.timeout_seconds
        while not delivered.is_set() and time.monotonic() < deadline:
            self.producer.poll(min(0.2, max(0.01, deadline - time.monotonic())))
        if not delivered.is_set():
            raise RuntimeError("timed out waiting for DLQ delivery confirmation")
        if delivery_error:
            raise RuntimeError(f"DLQ delivery failed: {delivery_error[0]}")


class EBPFKafkaConsumer:
    """Reusable, manually-committing eBPF Kafka consumer."""

    def __init__(
        self,
        config: ConsumerConfig | None = None,
        *,
        consumer: Any | None = None,
        dlq_producer: Any | None = None,
        backend_client: BackendClient | None = None,
    ) -> None:
        self.config = config or ConsumerConfig.from_env()
        self._consumer = consumer
        self._dlq_producer = dlq_producer
        self._backend = backend_client or BackendClient(self.config.backend_url, self.config.backend_timeout_seconds)
        self._stop = threading.Event()
        self._assigned: list[Any] = []
        self._assignment_epoch = 0
        self._started = False

    def _new_clients(self) -> None:
        if self.config.enable_auto_commit:
            raise ValueError("KAFKA_ENABLE_AUTO_COMMIT must remain false for safe offset handling")
        if self._consumer is None:
            if Consumer is None or Producer is None:
                raise RuntimeError("confluent-kafka is required; install consumer/requirements.txt")
            self._consumer = Consumer({
                "bootstrap.servers": self.config.bootstrap_servers,
                "group.id": self.config.group_id,
                "auto.offset.reset": self.config.auto_offset_reset,
                "enable.auto.commit": False,
            })
        if self._dlq_producer is None:
            if Producer is None:
                raise RuntimeError("confluent-kafka is required for DLQ publishing")
            self._dlq_producer = Producer({
                "bootstrap.servers": self.config.bootstrap_servers,
                "acks": "all",
                "enable.idempotence": True,
            })

    def on_assign(self, consumer: Any, partitions: list[Any]) -> None:
        self._assigned = list(partitions)
        self._assignment_epoch += 1
        logger.info("Kafka partitions assigned: %s", partitions)
        consumer.assign(partitions)

    def on_revoke(self, _consumer: Any, partitions: list[Any]) -> None:
        logger.info("Kafka partitions revoked: %s", partitions)
        self._assigned = []
        self._assignment_epoch += 1

    def start(self) -> None:
        self._new_clients()
        self._consumer.subscribe([self.config.topic], on_assign=self.on_assign, on_revoke=self.on_revoke)
        self._started = True
        logger.info(
            "Kafka eBPF consumer started: broker=%s topic=%s group=%s backend=%s auto_commit=%s",
            self.config.bootstrap_servers, self.config.topic, self.config.group_id,
            self._backend.url, False,
        )

    def stop(self) -> None:
        self._stop.set()

    def _pause(self) -> None:
        if self._assigned and hasattr(self._consumer, "pause"):
            self._consumer.pause(self._assigned)

    def _resume(self) -> None:
        if self._assigned and hasattr(self._consumer, "resume"):
            self._consumer.resume(self._assigned)

    def _commit(self, messages: Iterable[Any]) -> None:
        offsets: dict[tuple[str, int], Any] = {}
        for item in messages:
            message = item.message if isinstance(item, ConsumedEvent) else item
            key = (message.topic(), message.partition())
            current = offsets.get(key)
            if current is None or message.offset() > current.offset - 1:
                offsets[key] = TopicPartition(message.topic(), message.partition(), message.offset() + 1)
        values = list(offsets.values())
        if values:
            self._consumer.commit(offsets=values, asynchronous=False)
            logger.info("Committed Kafka offsets: %s", values)

    def _retry_delay(self, attempt: int) -> float:
        base = min(self.config.max_retry_delay, self.config.initial_retry_delay * (self.config.retry_multiplier ** max(0, attempt - 1)))
        return random.uniform(base * 0.5, base * 1.5)

    def _send_batch_with_retry(self, batch: list[Any]) -> bool:
        events = [item.event for item in batch]
        attempt = 0
        assignment_epoch = self._assignment_epoch
        self._pause()
        try:
            # Make one final delivery attempt during graceful shutdown. If it
            # fails, leave offsets uncommitted so Kafka can redeliver on restart.
            while attempt == 0 or not self._stop.is_set():
                started = time.monotonic()
                try:
                    result = self._backend.send_batch(events)
                    BACKEND_LATENCY.observe(time.monotonic() - started)
                    MESSAGES_PERSISTED.inc(len(events))
                    if assignment_epoch != self._assignment_epoch:
                        logger.warning("Kafka assignment changed during backend delivery; leaving batch uncommitted")
                        return False
                    logger.info("Backend persisted eBPF batch: count=%d response=%s", len(events), result)
                    duration = time.monotonic() - started
                    BATCH_DURATION.observe(duration)
                    logger.info("eBPF batch processing duration=%.3fs", duration)
                    return True
                except Exception as error:
                    BACKEND_LATENCY.observe(time.monotonic() - started)
                    attempt += 1
                    MESSAGES_FAILED.inc(len(events))
                    RETRIES.inc()
                    if isinstance(error, PermanentBackendError):
                        logger.error("Permanent backend rejection; retaining batch and leaving offsets uncommitted: %s", error)
                    else:
                        logger.warning("Backend delivery failed; retry=%d error=%s", attempt, error)
                    if self.config.max_retries and attempt >= self.config.max_retries:
                        logger.error("Configured retry limit reached; retaining batch and continuing capped retries")
                    delay = self._retry_delay(attempt)
                    deadline = time.monotonic() + delay
                    while time.monotonic() < deadline and not self._stop.is_set():
                        # Poll while paused so librdkafka can send heartbeats and
                        # process rebalance callbacks during a slow backend.
                        self._consumer.poll(min(0.5, deadline - time.monotonic()))
            return False
        finally:
            self._resume()

    def _process_invalid(self, message: Any, reason: str) -> None:
        logger.warning("Invalid eBPF message at %s/%s/%s; publishing to DLQ: %s", message.topic(), message.partition(), message.offset(), reason)
        assignment_epoch = self._assignment_epoch
        DLQPublisher(self._dlq_producer, self.config.dlq_topic, self.config.dlq_delivery_timeout_seconds).publish(message, reason)
        MESSAGES_DLQ.inc()
        if assignment_epoch != self._assignment_epoch:
            logger.warning("Kafka assignment changed during DLQ delivery; leaving source offset uncommitted")
            return
        self._commit([message])
        logger.info("Invalid eBPF message acknowledged after DLQ delivery")

    def run(self) -> None:
        self.start()
        batch: list[Any] = []
        batch_started = time.monotonic()
        try:
            while not self._stop.is_set():
                message = self._consumer.poll(0.5)
                if message is None:
                    if batch and time.monotonic() - batch_started >= self.config.flush_seconds:
                        if self._send_batch_with_retry(batch):
                            self._commit(batch)
                        batch = []
                    continue
                if message.error():
                    if message.error().code() == KafkaError.PARTITION_EOF:
                        continue
                    logger.error("Kafka poll error: %s", message.error())
                    continue
                try:
                    MESSAGES_CONSUMED.inc()
                    event = json.loads(message.value().decode("utf-8") if isinstance(message.value(), bytes) else message.value())
                    validated = validate_event(event)
                    consumed = ConsumedEvent(
                        message=message,
                        event=correlate_event(validated),
                    )
                except (UnicodeDecodeError, json.JSONDecodeError, InvalidEvent, TypeError, ValueError) as error:
                    self._process_invalid(message, str(error))
                    continue
                batch.append(consumed)
                if len(batch) == 1:
                    batch_started = time.monotonic()
                if len(batch) >= self.config.batch_size or time.monotonic() - batch_started >= self.config.flush_seconds:
                    logger.info("eBPF batch created: count=%d", len(batch))
                    if self._send_batch_with_retry(batch):
                        self._commit(batch)
                    batch = []
        finally:
            if batch:
                if self._send_batch_with_retry(batch):
                    self._commit(batch)
            self.close()

    def close(self) -> None:
        self._stop.set()
        if self._consumer is not None:
            self._consumer.close()
        if self._dlq_producer is not None and hasattr(self._dlq_producer, "flush"):
            self._dlq_producer.flush(self.config.dlq_delivery_timeout_seconds)
        logger.info("Kafka eBPF consumer stopped")


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s")
    metrics_port = int(os.getenv("EBPF_CONSUMER_METRICS_PORT", "0"))
    if start_http_server is not None and metrics_port > 0:
        start_http_server(metrics_port)
        logger.info("Prometheus metrics listening on port %d", metrics_port)
    consumer = EBPFKafkaConsumer()

    def shutdown(signum: int, _frame: Any) -> None:
        logger.info("Received signal %s; stopping Kafka eBPF consumer", signum)
        consumer.stop()

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)
    consumer.run()


if __name__ == "__main__":  # pragma: no cover
    main()
