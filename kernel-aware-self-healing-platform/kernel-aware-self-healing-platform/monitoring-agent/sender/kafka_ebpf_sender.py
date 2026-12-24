"""Asynchronous, durable Kafka transport for normalized eBPF events.

The BCC callback only performs a non-blocking queue operation. JSON encoding,
spool I/O (Redis or SQLite), Kafka calls, retries, and delivery callbacks all run on the sender
worker thread.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

try:
    from confluent_kafka import KafkaException, Producer
except ImportError:  # pragma: no cover - exercised when dependency is absent.
    KafkaException = RuntimeError
    Producer = None

try:
    from prometheus_client import Counter, Gauge
except ImportError:  # pragma: no cover - monitoring-agent requirements install this.
    Counter = Gauge = None


logger = logging.getLogger(__name__)


def _metric(factory: Any, name: str, documentation: str) -> Any:
    """Create a metric without breaking imports in minimal test environments."""

    if factory is None:

        class NoopMetric:
            def inc(self, amount: float = 1) -> None:
                return None

            def set(self, value: float) -> None:
                return None

        return NoopMetric()

    try:
        return factory(name, documentation)
    except ValueError:
        # This can happen when a development server reloads this module.
        class NoopMetric:
            def inc(self, amount: float = 1) -> None:
                return None

            def set(self, value: float) -> None:
                return None

        return NoopMetric()


EVENTS_SUBMITTED = _metric(
    Counter,
    "ebpf_kafka_events_submitted_total",
    "Normalized eBPF events accepted by the Kafka sender.",
)
EVENTS_DELIVERED = _metric(
    Counter,
    "ebpf_kafka_events_delivered_total",
    "Normalized eBPF events confirmed by Kafka.",
)
DELIVERY_FAILURES = _metric(
    Counter,
    "ebpf_kafka_delivery_failures_total",
    "Kafka delivery failures.",
)
QUEUE_OVERFLOWS = _metric(
    Counter,
    "ebpf_kafka_queue_overflow_total",
    "Events placed into the non-blocking overflow handoff.",
)
QUEUE_DROPPED = _metric(
    Counter,
    "ebpf_kafka_queue_dropped_total",
    "Events dropped after both bounded sender queues are full.",
)
PRODUCER_QUEUE_FULL = _metric(
    Counter,
    "ebpf_kafka_producer_queue_full_total",
    "Kafka local producer queue saturation events.",
)
SPOOL_INSERTED = _metric(
    Counter,
    "ebpf_kafka_spool_inserted_total",
    "Events persisted to the local SQLite spool.",
)
SPOOL_REPLAYED = _metric(
    Counter,
    "ebpf_kafka_spool_replayed_total",
    "Events replayed from the local SQLite spool.",
)
SERIALIZATION_FAILURES = _metric(
    Counter,
    "ebpf_kafka_serialization_failures_total",
    "Events rejected because they could not be serialized.",
)
QUEUE_SIZE = _metric(
    Gauge,
    "ebpf_kafka_queue_size",
    "Events waiting in the in-memory Kafka sender queue.",
)
SPOOL_PENDING = _metric(
    Gauge,
    "ebpf_kafka_spool_pending",
    "Events currently pending in the local SQLite spool.",
)


class SpoolFullError(RuntimeError):
    """Raised when the configured local spool size limit is reached."""


class SpoolUnavailableError(RuntimeError):
    """The spool could not be reached; the operation may or may not have run."""


@dataclass(frozen=True)
class SpoolRecord:
    event_id: str
    system_id: str
    payload: str
    attempts: int


class SQLiteEventSpool:
    """Single-worker SQLite durable queue.

    The connection is deliberately created and used only by the Kafka worker;
    the BCC callback never touches SQLite or the filesystem.
    """

    def __init__(self, path: str, max_size_mb: int) -> None:
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._last_prune = 0.0
        self.max_size_bytes = max(1, int(max_size_mb)) * 1024 * 1024
        self.connection = sqlite3.connect(
            self.path,
            timeout=30,
            isolation_level=None,
            check_same_thread=True,
        )
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA synchronous=NORMAL")
        self.connection.execute("PRAGMA busy_timeout=30000")
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS pending_events (
                event_id TEXT PRIMARY KEY,
                system_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at REAL NOT NULL DEFAULT 0,
                inflight INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,
                last_error TEXT
            );
            CREATE TABLE IF NOT EXISTS dead_letter_events (
                event_id TEXT PRIMARY KEY,
                system_id TEXT,
                payload TEXT,
                reason TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS delivered_events (
                event_id TEXT PRIMARY KEY,
                delivered_at REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS pending_due_idx
                ON pending_events (inflight, next_attempt_at, created_at);
            CREATE INDEX IF NOT EXISTS pending_order_idx
                ON pending_events (inflight, created_at);
            CREATE INDEX IF NOT EXISTS delivered_at_idx
                ON delivered_events (delivered_at);
            """
        )
        # A process killed during delivery must make its record replayable.
        self.connection.execute("UPDATE pending_events SET inflight = 0")

    def _database_size(self) -> int:
        page_count, page_size = self.connection.execute(
            "PRAGMA page_count"
        ).fetchone()[0], self.connection.execute("PRAGMA page_size").fetchone()[0]
        wal_size = self.path.with_name(f"{self.path.name}-wal")
        return page_count * page_size + (wal_size.stat().st_size if wal_size.exists() else 0)

    def store(self, event_id: str, system_id: str, payload: str) -> bool:
        return self.store_many([(event_id, system_id, payload)]) == 1

    def store_many(self, records: list[tuple[str, str, str]]) -> int:
        """Persist a producer batch in one durable SQLite transaction."""
        if not records:
            return 0
        estimated_size = sum(len(payload.encode("utf-8")) for _, _, payload in records)
        if self._database_size() + estimated_size > self.max_size_bytes:
            raise SpoolFullError(
                f"Kafka spool reached its {self.max_size_bytes} byte limit"
            )
        now = time.time()
        inserted = 0
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            for event_id, system_id, payload in records:
                existing = self.connection.execute(
                    """SELECT 1 FROM pending_events WHERE event_id = ?
                       UNION ALL
                       SELECT 1 FROM delivered_events WHERE event_id = ?""",
                    (event_id, event_id),
                ).fetchone()
                if existing:
                    continue
                self.connection.execute(
                    """INSERT INTO pending_events
                       (event_id, system_id, payload, created_at)
                       VALUES (?, ?, ?, ?)""",
                    (event_id, system_id, payload, now),
                )
                inserted += 1
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise
        return inserted

    def claim_due(self, limit: int) -> list[SpoolRecord]:
        now = time.time()
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            rows = self.connection.execute(
                """
                SELECT event_id, system_id, payload, attempts
                FROM pending_events
                WHERE inflight = 0 AND next_attempt_at <= ?
                ORDER BY created_at
                LIMIT ?
                """,
                (now, limit),
            ).fetchall()
            if rows:
                self.connection.executemany(
                    "UPDATE pending_events SET inflight = 1 WHERE event_id = ?",
                    [(row[0],) for row in rows],
                )
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise

        return [SpoolRecord(*row) for row in rows]

    def acknowledge(self, event_id: str) -> None:
        self.acknowledge_many([event_id])

    def acknowledge_many(self, event_ids: list[str]) -> None:
        """Acknowledge a whole delivery batch in a single transaction."""
        if not event_ids:
            return
        now = time.time()
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            self.connection.executemany(
                "INSERT OR IGNORE INTO delivered_events (event_id, delivered_at) VALUES (?, ?)",
                [(event_id, now) for event_id in event_ids],
            )
            self.connection.executemany(
                "DELETE FROM pending_events WHERE event_id = ?",
                [(event_id,) for event_id in event_ids],
            )
            # Prune the deduplication ledger once a minute, not once per event.
            if now - self._last_prune >= 60:
                self.connection.execute(
                    "DELETE FROM delivered_events WHERE delivered_at < ?",
                    (now - 7 * 24 * 60 * 60,),
                )
                self._last_prune = now
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise

    def reschedule(self, event_id: str, error: str, delay: float) -> int:
        self.connection.execute(
            """
            UPDATE pending_events
            SET attempts = attempts + 1,
                next_attempt_at = ?,
                inflight = 0,
                last_error = ?
            WHERE event_id = ?
            """,
            (time.time() + delay, error[:2000], event_id),
        )
        row = self.connection.execute(
            "SELECT attempts FROM pending_events WHERE event_id = ?",
            (event_id,),
        ).fetchone()
        return int(row[0]) if row else 0

    def release_many(self, event_ids: list[str]) -> None:
        """Make claimed events that never reached Kafka due again.

        Unlike ``reschedule`` this is not a failed attempt, so ``attempts`` and
        the due time are left alone.
        """
        if not event_ids:
            return
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            self.connection.executemany(
                "UPDATE pending_events SET inflight = 0 WHERE event_id = ?",
                [(event_id,) for event_id in event_ids],
            )
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise

    def quarantine(self, event_id: str, system_id: str, payload: str, reason: str) -> None:
        now = time.time()
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            self.connection.execute(
                """
                INSERT OR REPLACE INTO dead_letter_events
                    (event_id, system_id, payload, reason, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (event_id, system_id, payload, reason[:2000], now),
            )
            self.connection.execute(
                "DELETE FROM pending_events WHERE event_id = ?",
                (event_id,),
            )
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise

    def pending_count(self) -> int:
        return int(
            self.connection.execute("SELECT COUNT(*) FROM pending_events").fetchone()[0]
        )

    def dead_letter_count(self) -> int:
        return int(
            self.connection.execute("SELECT COUNT(*) FROM dead_letter_events").fetchone()[0]
        )

    def close(self) -> None:
        self.connection.close()


class KafkaEBPFEventSender:
    """Reusable asynchronous Kafka sender with durable outage recovery."""

    def __init__(
        self,
        *,
        bootstrap_servers: str | None = None,
        topic: str | None = None,
        max_queue_size: int | None = None,
        delivery_timeout_ms: int | None = None,
        request_timeout_ms: int | None = None,
        spool_enabled: bool | None = None,
        spool_backend: str | None = None,
        spool_path: str | None = None,
        spool_max_size_mb: int | None = None,
        shutdown_timeout_seconds: float | None = None,
        producer_factory: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        self.bootstrap_servers = bootstrap_servers or os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS", "localhost:29092"
        )
        self.topic = topic or os.getenv("KAFKA_EBPF_TOPIC", "kaisp.ebpf.events")
        self.max_queue_size = (
            max_queue_size
            if max_queue_size is not None
            else int(os.getenv("EBPF_QUEUE_CAPACITY", "10000"))
        )
        self.delivery_timeout_ms = delivery_timeout_ms if delivery_timeout_ms is not None else int(
            os.getenv("KAFKA_DELIVERY_TIMEOUT_MS", "120000")
        )
        self.request_timeout_ms = request_timeout_ms if request_timeout_ms is not None else int(
            os.getenv("KAFKA_REQUEST_TIMEOUT_MS", "30000")
        )
        self.spool_enabled = (
            spool_enabled
            if spool_enabled is not None
            else os.getenv("EBPF_SPOOL_ENABLED", "true").lower() in {"1", "true", "yes", "on"}
        )
        self.spool_backend = (
            spool_backend or os.getenv("EBPF_SPOOL_BACKEND") or "redis"
        ).strip().lower()
        if self.spool_backend not in {"redis", "sqlite"}:
            raise ValueError("EBPF_SPOOL_BACKEND must be 'redis' or 'sqlite'")
        self.spool_path = spool_path or os.getenv(
            "EBPF_SPOOL_PATH", "./data/ebpf_spool.db"
        )
        self.spool_max_size_mb = spool_max_size_mb if spool_max_size_mb is not None else int(
            os.getenv("EBPF_SPOOL_MAX_SIZE_MB", "1024")
        )
        self.shutdown_timeout_seconds = shutdown_timeout_seconds if shutdown_timeout_seconds is not None else float(
            os.getenv("EBPF_SHUTDOWN_TIMEOUT_SECONDS", "30")
        )
        if self.max_queue_size <= 0:
            raise ValueError("EBPF_QUEUE_CAPACITY must be positive")

        self._producer_factory = producer_factory
        self._events: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=self.max_queue_size)
        # This is a non-blocking last-resort handoff. It avoids filesystem I/O
        # and blocking in the BCC callback when the primary queue is saturated.
        overflow_capacity = max(
            1,
            int(os.getenv("EBPF_OVERFLOW_QUEUE_CAPACITY", str(self.max_queue_size))),
        )
        self._overflow: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=overflow_capacity)
        self._stop_event = threading.Event()
        self._accepting = threading.Event()
        self._accepting.set()
        self._started = False
        self._lock = threading.Lock()
        self._producer: Any = None
        self._spool: Any = None  # SQLiteEventSpool or RedisEventSpool
        self._inflight: set[str] = set()
        self._inflight_records: dict[str, SpoolRecord] = {}
        self._memory_pending: dict[str, tuple[str, str, str, int]] = {}
        # Spool updates waiting to be written in bulk by _flush_spool_updates.
        self._acked: list[str] = []
        self._unsent: list[str] = []
        self._spool_retry_at = 0.0
        self._publish_retry_at = 0.0
        self._last_pending_report = 0.0
        self._queue_overflow_count = 0
        self._queue_dropped_count = 0
        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name="ebpf-kafka-sender",
        )
        self._fatal_error: str | None = None

    def _producer_config(self) -> dict[str, Any]:
        return {
            "bootstrap.servers": self.bootstrap_servers,
            "acks": "all",
            "enable.idempotence": True,
            "compression.type": os.getenv("KAFKA_COMPRESSION_TYPE", "lz4"),
            "batch.size": int(os.getenv("KAFKA_BATCH_SIZE", "65536")),
            "linger.ms": int(os.getenv("KAFKA_LINGER_MS", "10")),
            "delivery.timeout.ms": self.delivery_timeout_ms,
            "request.timeout.ms": self.request_timeout_ms,
        }

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            if Producer is None and self._producer_factory is None:
                raise RuntimeError(
                    "confluent-kafka is required for the Kafka eBPF sender; "
                    "install monitoring-agent/requirements.txt"
                )
            self._started = True
            self._thread.start()
        logger.info(
            "Kafka eBPF sender started: broker=%s topic=%s spool=%s",
            self.bootstrap_servers,
            self.topic,
            self.spool_backend if self.spool_enabled else "disabled",
        )

    def submit(self, event: dict[str, Any]) -> bool:
        """Submit from the BCC callback without blocking or doing I/O."""

        if not isinstance(event, dict):
            logger.error("Rejected non-dict normalized eBPF event: %r", type(event))
            return False
        if not self._accepting.is_set():
            logger.warning("Rejected eBPF event during Kafka sender shutdown: %s", event.get("event_id"))
            return False

        try:
            self._events.put_nowait(event)
        except queue.Full:
            self._queue_overflow_count += 1
            QUEUE_OVERFLOWS.inc()
            try:
                self._overflow.put_nowait(event)
            except queue.Full:
                self._queue_dropped_count += 1
                QUEUE_DROPPED.inc()
                if self._queue_dropped_count == 1 or self._queue_dropped_count % 1000 == 0:
                    logger.error(
                        "eBPF sender queues full; event dropped: total=%s event_id=%s",
                        self._queue_dropped_count,
                        event.get("event_id"),
                    )
                return False
            if self._queue_overflow_count == 1 or self._queue_overflow_count % 1000 == 0:
                logger.warning(
                    "eBPF Kafka queue saturated; events moved to non-blocking overflow: count=%s event_id=%s",
                    self._queue_overflow_count,
                    event.get("event_id"),
                )
        EVENTS_SUBMITTED.inc()
        QUEUE_SIZE.set(self._events.qsize())
        return True

    def _next_inputs(self, limit: int) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        sources = (self._events, self._overflow)

        def drain(source: queue.Queue[dict[str, Any]], count: int) -> None:
            while len(events) < limit and count > 0:
                try:
                    events.append(source.get_nowait())
                except queue.Empty:
                    break
                count -= 1

        # Reserve capacity for overflow so continuous primary traffic cannot
        # starve events already waiting there.
        primary_quota = max(1, limit // 2)
        drain(sources[0], primary_quota)
        drain(sources[1], limit - len(events))
        drain(sources[0], limit - len(events))
        drain(sources[1], limit - len(events))
        QUEUE_SIZE.set(self._events.qsize())
        return events

    @staticmethod
    def _event_values(event: dict[str, Any]) -> tuple[str, str, str]:
        event_id = str(event.get("event_id") or "")
        system_id = str(event.get("system_id") or "")
        if not event_id:
            raise ValueError("normalized eBPF event has no event_id")
        if not system_id:
            raise ValueError("normalized eBPF event has no system_id")
        payload = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
        return event_id, system_id, payload

    def _ingest_event(self, event: dict[str, Any]) -> None:
        self._ingest_events([event])

    def _ingest_events(self, events: list[dict[str, Any]]) -> None:
        records: list[tuple[str, str, str]] = []
        for event in events:
            try:
                records.append(self._event_values(event))
            except (TypeError, ValueError, json.JSONDecodeError) as error:
                SERIALIZATION_FAILURES.inc()
                logger.error("eBPF event serialization failed; event quarantined: %s", error)
                if self._spool is not None:
                    fallback_id = str(event.get("event_id") or f"invalid-{time.time_ns()}")
                    try:
                        self._spool.quarantine(
                            fallback_id,
                            str(event.get("system_id") or ""),
                            repr(event),
                            str(error),
                        )
                    except SpoolUnavailableError as spool_error:
                        self._spool_failed(spool_error)
                        logger.critical("Unserializable event could not be quarantined: %s", fallback_id)
        if not records:
            return

        if self._spool_ready():
            try:
                SPOOL_INSERTED.inc(self._spool.store_many(records))
                return
            except SpoolFullError as error:
                logger.critical("Kafka spool is full; retaining batch in memory: %s", error)
            except SpoolUnavailableError as error:
                self._spool_failed(error)
        for record in records:
            self._memory_pending.setdefault(record[0], (*record, 0))

    def _spool_ready(self) -> bool:
        return self._spool is not None and time.monotonic() >= self._spool_retry_at

    def _spool_failed(self, error: Exception) -> None:
        """Back off, so an unreachable spool cannot stall the worker on timeouts."""
        self._spool_retry_at = time.monotonic() + 2
        logger.error("Kafka spool unavailable; retrying in 2 seconds: %s", error)

    @staticmethod
    def _is_permanent_delivery_error(error: Any) -> bool:
        text = str(error).upper()
        return any(
            marker in text
            for marker in (
                "MSG_SIZE_TOO_LARGE",
                "INVALID_MSG",
                "TOPIC_AUTHORIZATION_FAILED",
                "CLUSTER_AUTHORIZATION_FAILED",
                "UNSUPPORTED_VERSION",
            )
        )

    def _delivery_callback(self, event_id: str, error: Any, message: Any) -> None:
        self._inflight.discard(event_id)
        record = self._inflight_records.pop(event_id, None)
        if error is None:
            if self._spool is not None:
                self._acked.append(event_id)  # written in bulk by _flush_acks
            self._memory_pending.pop(event_id, None)
            EVENTS_DELIVERED.inc()
            return

        DELIVERY_FAILURES.inc()
        if self._spool is not None and self._is_permanent_delivery_error(error):
            payload = record.payload if record else ""
            system_id = record.system_id if record else ""
            if self._spool_ready():
                try:
                    self._spool.quarantine(event_id, system_id, payload, str(error))
                    self._memory_pending.pop(event_id, None)
                    logger.error("Permanent Kafka delivery failure; event quarantined: %s", error)
                    return
                except SpoolUnavailableError as spool_error:
                    self._spool_failed(spool_error)
            # Not recorded: retry the event, and quarantine it when that fails.
            if event_id not in self._memory_pending:
                self._unsent.append(event_id)
            return

        attempts = 0
        if self._spool is not None and event_id not in self._memory_pending:
            attempts = self._reschedule(
                event_id,
                str(error),
                min(60, 2 ** min(6, record.attempts if record else 0)),
            )
        else:
            item = self._memory_pending.get(event_id)
            if item:
                self._memory_pending[event_id] = (*item[:3], item[3] + 1)
                attempts = item[3] + 1
        logger.warning(
            "Kafka delivery failed; event retained for retry: event_id=%s attempts=%s error=%s",
            event_id,
            attempts,
            error,
        )

    def _reschedule(self, event_id: str, error: str, delay: float) -> int:
        if self._spool_ready():
            try:
                return self._spool.reschedule(event_id, error, delay)
            except SpoolUnavailableError as spool_error:
                self._spool_failed(spool_error)
        self._unsent.append(event_id)  # made due again once the spool is back
        return 0

    def _flush_spool_updates(self) -> bool:
        """Write queued acknowledgements and releases; False if still queued."""
        if not self._acked and not self._unsent:
            return True
        if not self._spool_ready():
            return False
        try:
            if self._acked:
                self._spool.acknowledge_many(self._acked)
                self._acked = []
            if self._unsent:
                self._spool.release_many(self._unsent)
                self._unsent = []
        except SpoolUnavailableError as error:
            self._spool_failed(error)
            return False
        return True

    def _claim_due(self, limit: int) -> list[SpoolRecord]:
        # Older updates go first: replaying a release after its event has been
        # claimed again would publish that event twice.
        if not self._flush_spool_updates() or not self._spool_ready():
            return []
        try:
            return self._spool.claim_due(limit)
        except SpoolUnavailableError as error:
            self._spool_failed(error)
            return []

    def _publish_due(self) -> None:
        if self._producer is None or time.monotonic() < self._publish_retry_at:
            return
        available = int(os.getenv("KAFKA_MAX_IN_FLIGHT", "1000")) - len(self._inflight)
        if available <= 0:
            return

        claimed = self._claim_due(min(1000, available))
        for record in claimed:
            # A store that timed out may have succeeded; the spool copy wins.
            self._memory_pending.pop(record.event_id, None)
        records = [record for record in claimed if record.event_id not in self._inflight]
        records.extend(
            SpoolRecord(*item)
            for event_id, item in self._memory_pending.items()
            if event_id not in self._inflight
        )

        rescheduled: str | None = None
        try:
            for record in records[:available]:
                try:
                    self._producer.produce(
                        self.topic,
                        key=record.system_id,
                        value=record.payload,
                        on_delivery=lambda error, message, event_id=record.event_id: self._delivery_callback(
                            event_id, error, message
                        ),
                    )
                except (BufferError, KafkaException, RuntimeError) as error:
                    if isinstance(error, BufferError):
                        PRODUCER_QUEUE_FULL.inc()
                        delay = 1
                        logger.warning("Kafka local queue full; event retained for retry")
                    else:
                        delay = 2
                        logger.warning("Kafka unavailable; event retained for retry: %s", error)
                    # Without this pause, the released events would be claimed
                    # and released again on every 10 ms worker loop.
                    self._publish_retry_at = time.monotonic() + delay
                    if self._spool is not None and record.event_id not in self._memory_pending:
                        rescheduled = record.event_id
                        self._reschedule(record.event_id, str(error), delay)
                    break
                self._inflight.add(record.event_id)
                self._inflight_records[record.event_id] = record
                if self._spool is not None:
                    SPOOL_REPLAYED.inc()
        finally:
            # Whatever ended the loop, no claimed event may stay in flight in
            # the spool unless Kafka really has it.
            self._unsent.extend(
                record.event_id
                for record in claimed
                if record.event_id not in self._inflight and record.event_id != rescheduled
            )
            self._flush_spool_updates()

    def _open_spool(self) -> None:
        if self.spool_backend == "redis":
            from .redis_spool import RedisEventSpool

            spool: Any = RedisEventSpool()
        else:
            spool = SQLiteEventSpool(self.spool_path, self.spool_max_size_mb)
        SPOOL_PENDING.set(spool.pending_count())
        self._spool = spool

    def _run(self) -> None:
        factory = self._producer_factory or Producer
        next_producer_retry = 0.0
        next_spool_open = 0.0
        shutdown_deadline: float | None = None
        try:
            while True:
                if self._spool_enabled() and self._spool is None and time.monotonic() >= next_spool_open:
                    try:
                        self._open_spool()
                    except Exception as error:
                        self._fatal_error = str(error)
                        next_spool_open = time.monotonic() + 5
                        logger.exception(
                            "Kafka spool initialization failed; events are held in memory, retrying in 5 seconds"
                        )

                if self._producer is None and time.monotonic() >= next_producer_retry:
                    try:
                        self._producer = factory(self._producer_config())
                        self._fatal_error = None
                        logger.info("Kafka producer initialized for %s", self.bootstrap_servers)
                    except Exception as error:
                        self._fatal_error = str(error)
                        next_producer_retry = time.monotonic() + 5
                        logger.exception(
                            "Kafka producer initialization failed; retrying in 5 seconds"
                        )

                ingest_batch_size = max(1, int(os.getenv("EBPF_PRODUCER_BATCH_SIZE", "1000")))
                events = self._next_inputs(ingest_batch_size)
                if events:
                    self._ingest_events(events)
                if self._producer is not None:
                    self._publish_due()
                    self._producer.poll(0)
                    self._flush_spool_updates()
                if self._spool_ready() and time.monotonic() - self._last_pending_report >= 5:
                    self._last_pending_report = time.monotonic()
                    try:
                        SPOOL_PENDING.set(self._spool.pending_count())
                    except SpoolUnavailableError as error:
                        self._spool_failed(error)

                if self._stop_event.is_set():
                    if shutdown_deadline is None:
                        shutdown_deadline = time.monotonic() + self.shutdown_timeout_seconds
                    if not events and not self._inflight and self._input_empty():
                        break
                    if time.monotonic() >= shutdown_deadline:
                        logger.error("Kafka sender shutdown deadline reached; pending events remain in spool")
                        break
                else:
                    time.sleep(0.01)

            if self._producer is not None:
                remaining = max(0.0, (shutdown_deadline or time.monotonic()) - time.monotonic())
                self._producer.flush(remaining or 1.0)
                self._spool_retry_at = 0.0  # last chance: ignore the back-off
                self._flush_spool_updates()
        finally:
            if self._spool is not None:
                try:
                    SPOOL_PENDING.set(self._spool.pending_count())
                    self._spool.close()
                except SpoolUnavailableError as error:
                    logger.error("Kafka spool unavailable during shutdown: %s", error)
                self._spool = None
            logger.info(
                "Kafka eBPF sender stopped; delivered=%s pending=%s",
                getattr(EVENTS_DELIVERED, "_value", "unknown"),
                len(self._inflight),
            )

    def _spool_enabled(self) -> bool:
        return self.spool_enabled

    def _input_empty(self) -> bool:
        return self._events.empty() and self._overflow.empty()

    def close(self) -> None:
        self._accepting.clear()
        if not self._started:
            return
        self._stop_event.set()
        self._thread.join(timeout=self.shutdown_timeout_seconds + 5)
        if self._thread.is_alive():
            logger.error("Kafka sender shutdown timed out; durable pending events remain on disk")
