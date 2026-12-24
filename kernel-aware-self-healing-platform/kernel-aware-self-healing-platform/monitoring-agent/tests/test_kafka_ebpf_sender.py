import json
import os
import sqlite3
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from sender.kafka_ebpf_sender import (
    KafkaEBPFEventSender,
    KafkaException,
    SpoolFullError,
    SpoolUnavailableError,
    SQLiteEventSpool,
)
from sender.redis_spool import RedisError, RedisEventSpool


def setUpModule():
    # Safety net: a test that forgot its fake client must fail to connect
    # instead of reaching the live ebpf:* keys.
    patcher = patch.dict(os.environ, {
        "EBPF_SPOOL_REDIS_URL": "redis://127.0.0.1:1/0",
        "EBPF_SPOOL_REDIS_PREFIX": "test:unset",
    })
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


class FakeMessage:
    def __init__(self, key):
        self._key = key

    def key(self):
        return self._key


class FakeProducer:
    def __init__(self, config):
        self.config = config
        self.available = True
        self.records = []
        self.callbacks = []

    def produce(self, topic, *, key, value, on_delivery):
        if not self.available:
            raise BufferError("simulated Kafka producer queue full")
        self.records.append({"topic": topic, "key": key, "value": value})
        self.callbacks.append((on_delivery, key))

    def poll(self, timeout):
        if not self.available:
            return 0
        callbacks, self.callbacks = self.callbacks, []
        for callback, key in callbacks:
            callback(None, FakeMessage(key))
        return len(callbacks)

    def flush(self, timeout):
        return self.poll(0)


def wait_until(predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


class KafkaEBPFEventSenderTests(unittest.TestCase):
    def event(self, event_id="event-1"):
        return {
            "event_id": event_id,
            "system_id": 3,
            "event_type": "process_start",
            "timestamp": "2026-12-22T00:00:00+00:00",
            "pid": 42,
            "tgid": 42,
            "comm": "demo",
            "device": None,
            "latency_ms": None,
            "severity": "info",
            "source": "ebpf",
            "process_name": "demo",
            "service_name": None,
            "event_details": {},
        }

    def test_async_delivery_uses_system_id_key_and_topic(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = FakeProducer({})
            sender = KafkaEBPFEventSender(
                producer_factory=lambda config: fake,
                spool_backend="sqlite",
                spool_path=str(Path(directory) / "spool.db"),
                max_queue_size=2,
            )
            sender.start()
            self.assertTrue(sender.submit(self.event()))
            self.assertTrue(wait_until(lambda: len(fake.records) == 1))
            sender.close()

            self.assertEqual(fake.records[0]["topic"], "kaisp.ebpf.events")
            self.assertEqual(fake.records[0]["key"], "3")
            self.assertIn('"event_id":"event-1"', fake.records[0]["value"])

    def test_kafka_outage_spools_then_replays(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = FakeProducer({})
            fake.available = False
            spool_path = Path(directory) / "spool.db"
            sender = KafkaEBPFEventSender(
                producer_factory=lambda config: fake,
                spool_backend="sqlite",
                spool_path=str(spool_path),
            )
            sender.start()
            self.assertTrue(sender.submit(self.event()))

            def has_pending():
                connection = sqlite3.connect(spool_path)
                try:
                    try:
                        return connection.execute(
                            "SELECT COUNT(*) FROM pending_events"
                        ).fetchone()[0] == 1
                    except sqlite3.OperationalError:
                        return False
                finally:
                    connection.close()

            self.assertTrue(wait_until(has_pending))
            fake.available = True
            self.assertTrue(wait_until(lambda: len(fake.records) == 1, timeout=6))
            sender.close()

            connection = sqlite3.connect(spool_path)
            try:
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM pending_events").fetchone()[0],
                    0,
                )
            finally:
                connection.close()

    def test_primary_queue_saturation_uses_nonblocking_overflow(self):
        sender = KafkaEBPFEventSender(
            spool_backend="sqlite",
            max_queue_size=1,
            producer_factory=lambda config: FakeProducer(config),
        )
        self.assertTrue(sender.submit(self.event("event-1")))
        self.assertTrue(sender.submit(self.event("event-2")))
        self.assertEqual(sender._events.qsize(), 1)
        self.assertFalse(sender._overflow.empty())

    def test_invalid_event_is_quarantined_once(self):
        with tempfile.TemporaryDirectory() as directory:
            spool_path = Path(directory) / "spool.db"
            sender = KafkaEBPFEventSender(
                producer_factory=lambda config: FakeProducer(config),
                spool_backend="sqlite",
                spool_path=str(spool_path),
            )
            sender.start()
            invalid = self.event()
            invalid["event_details"] = {"not_json": {1, 2}}
            self.assertTrue(sender.submit(invalid))

            def has_dead_letter():
                connection = sqlite3.connect(spool_path)
                try:
                    try:
                        return connection.execute(
                            "SELECT COUNT(*) FROM dead_letter_events"
                        ).fetchone()[0] == 1
                    except sqlite3.OperationalError:
                        return False
                finally:
                    connection.close()

            self.assertTrue(wait_until(has_dead_letter))
            sender.close()

    def test_duplicate_event_id_is_not_republished_after_ack(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = FakeProducer({})
            sender = KafkaEBPFEventSender(
                producer_factory=lambda config: fake,
                spool_backend="sqlite",
                spool_path=str(Path(directory) / "spool.db"),
            )
            sender.start()
            event = self.event()
            self.assertTrue(sender.submit(event))
            self.assertTrue(wait_until(lambda: len(fake.records) == 1))
            self.assertTrue(sender.submit(event))
            time.sleep(0.2)
            sender.close()
            self.assertEqual(len(fake.records), 1)


class FlakyProducer(FakeProducer):
    """Fails exactly one produce() call, counted from 1."""

    def __init__(self, fail_on, error):
        super().__init__({})
        self.fail_on, self.error, self.calls = fail_on, error, 0

    def produce(self, topic, **kwargs):
        self.calls += 1
        if self.calls == self.fail_on:
            raise self.error
        super().produce(topic, **kwargs)


class FakeRedis:
    """The few Redis commands the spool uses, with injectable failures.

    ``failures`` holds one entry per upcoming call (a pipeline is one call):
    None succeeds, "before" fails without running the command, and "after" runs
    it but loses the reply, like a socket timeout.
    """

    def __init__(self):
        self.zsets, self.sets, self.hashes = {}, {}, {}
        self.failures = []
        self.down = False

    def _call(self, operation):
        failure = "before" if self.down else self.failures.pop(0) if self.failures else None
        if failure == "before":
            raise RedisError("connection refused")
        result = operation()
        if failure == "after":
            raise RedisError("timed out reading reply")
        return result

    def pipeline(self):
        return FakePipeline(self)

    def close(self): pass

    def _zadd(self, key, mapping): self.zsets.setdefault(key, {}).update(mapping)
    def _zrem(self, key, *ids): [self.zsets.get(key, {}).pop(i, None) for i in ids]
    def _sadd(self, key, *ids): self.sets.setdefault(key, set()).update(ids)
    def _srem(self, key, *ids): self.sets.get(key, set()).difference_update(ids)
    def _smembers(self, key): return set(self.sets.get(key, ()))
    def _hset(self, key, field, value): self.hashes.setdefault(key, {})[field] = value
    def _hget(self, key, field): return self.hashes.get(key, {}).get(field)
    def _hmget(self, key, fields): return [self._hget(key, field) for field in fields]
    def _hdel(self, key, *fields): [self.hashes.get(key, {}).pop(f, None) for f in fields]
    def _hlen(self, key): return len(self.hashes.get(key, {}))

    def _zrangebyscore(self, key, _low, high, start, num):
        due = sorted((score, i) for i, score in self.zsets.get(key, {}).items() if score <= high)
        return [i for _, i in due][start:start + num]

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        command = getattr(self, f"_{name}")
        return lambda *args, **kwargs: self._call(lambda: command(*args, **kwargs))


class FakePipeline:
    def __init__(self, client):
        self.client, self.commands = client, []

    def __getattr__(self, name):
        command = getattr(self.client, f"_{name}")
        return lambda *args, **kwargs: self.commands.append(lambda: command(*args, **kwargs))

    def execute(self):
        return self.client._call(lambda: [command() for command in self.commands])


class SpoolContract:
    """Behaviour both spools must share."""

    def ids(self, limit=100):
        return [record.event_id for record in self.spool.claim_due(limit)]

    def fill(self, count):
        self.spool.store_many([(f"e{i}", "3", "{}") for i in range(count)])

    def test_release_many_makes_events_due_without_counting_an_attempt(self):
        self.fill(3)
        self.assertEqual(len(self.ids()), 3)
        self.assertEqual(self.ids(), [])
        self.spool.release_many(["e1", "e2"])
        self.assertEqual([(r.event_id, r.attempts) for r in self.spool.claim_due(100)], [("e1", 0), ("e2", 0)])

    def test_release_many_accepts_an_empty_list(self):
        self.spool.release_many([])

    def test_reschedule_counts_the_attempt_and_waits(self):
        self.fill(1)
        self.ids()
        self.assertEqual(self.spool.reschedule("e0", "down", 60), 1)
        self.assertEqual(self.ids(), [])
        self.assertEqual(self.spool.pending_count(), 1)

    def test_acknowledge_removes_the_event(self):
        self.fill(2)
        self.ids()
        self.spool.acknowledge_many(["e0"])
        self.spool.release_many(["e1"])
        self.assertEqual(self.ids(), ["e1"])
        self.assertEqual(self.spool.pending_count(), 1)

    def test_quarantine_moves_the_event(self):
        self.fill(1)
        self.ids()
        self.spool.quarantine("e0", "3", "{}", "bad")
        self.assertEqual((self.spool.pending_count(), self.spool.dead_letter_count()), (0, 1))

    def test_produce_failure_leaves_no_unsent_event_inflight(self):
        for error in (BufferError("queue full"), KafkaException("down")):
            with self.subTest(error=error):
                self.setUp()
                self.fill(10)
                sender = KafkaEBPFEventSender()
                sender._spool, sender._producer = self.spool, FlakyProducer(3, error)
                sender._publish_due()
                sent = set(sender._inflight)
                self.assertEqual(len(sent), 2)
                self.assertEqual(self.inflight_ids(), sent)
                # 7 released and due now; the failed one waits for its retry.
                released = self.spool.claim_due(100)
                self.assertEqual(len(released), 7)
                self.assertEqual({record.attempts for record in released}, {0})

    def test_unexpected_produce_error_releases_every_unsent_event(self):
        self.fill(4)
        sender = KafkaEBPFEventSender()
        sender._spool, sender._producer = self.spool, FlakyProducer(2, TypeError("bad value"))
        with self.assertRaises(TypeError):
            sender._publish_due()
        self.assertEqual(self.inflight_ids(), set(sender._inflight))
        self.assertEqual(len(self.ids()), 3)

    def test_claimed_records_over_the_inflight_limit_are_released(self):
        self.fill(5)
        sender = KafkaEBPFEventSender()
        sender._spool, sender._producer = self.spool, FakeProducer({})
        claim = self.spool.claim_due
        with patch.dict(os.environ, {"KAFKA_MAX_IN_FLIGHT": "2"}), \
                patch.object(self.spool, "claim_due", lambda _limit: claim(5)):
            sender._publish_due()
        self.assertEqual(len(sender._inflight), 2)
        self.assertEqual(self.inflight_ids(), set(sender._inflight))
        self.assertEqual(len(self.ids()), 3)


class SQLiteSpoolTests(SpoolContract, unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.spool = SQLiteEventSpool(str(Path(directory.name) / "spool.db"), 10)
        self.addCleanup(self.spool.close)

    def inflight_ids(self):
        rows = self.spool.connection.execute("SELECT event_id FROM pending_events WHERE inflight = 1")
        return {row[0] for row in rows}


class RedisSpoolTests(SpoolContract, unittest.TestCase):
    def setUp(self):
        self.redis = FakeRedis()
        self.prefix = f"test:{uuid.uuid4()}"
        self.spool = RedisEventSpool(client=self.redis, prefix=self.prefix)

    def inflight_ids(self):
        return self.redis._smembers(f"{self.prefix}:inflight")

    def test_claim_failure_strands_nothing(self):
        # Calls made by the claim: read due ids, then the claiming transaction.
        for failures in (["before"], ["after"], [None, "before"], [None, "after"]):
            with self.subTest(failures=failures):
                self.setUp()
                self.fill(3)
                self.redis.failures = list(failures)
                with self.assertRaises(SpoolUnavailableError):
                    self.spool.claim_due(100)
                self.assertEqual(self.ids(), ["e0", "e1", "e2"])

    def test_recovery_does_not_reclaim_events_kafka_already_has(self):
        self.fill(3)
        self.assertEqual(self.ids(limit=1), ["e0"])
        self.redis.failures = [None, "after"]
        with self.assertRaises(SpoolUnavailableError):
            self.spool.claim_due(100)
        self.assertEqual(self.ids(), ["e1", "e2"])

    def test_restart_revives_inflight_events(self):
        self.fill(2)
        self.ids()
        self.spool = RedisEventSpool(client=self.redis, prefix=self.prefix)
        self.assertEqual(self.ids(), ["e0", "e1"])

    def test_size_limit(self):
        self.spool.max_events = 2
        with self.assertRaises(SpoolFullError):
            self.fill(3)

    def test_failed_release_and_ack_are_repeated_before_the_next_claim(self):
        self.fill(3)
        sender = KafkaEBPFEventSender()
        sender._spool, sender._producer = self.spool, FakeProducer({})
        self.ids()
        sender._acked, sender._unsent = ["e0"], ["e1", "e2"]
        self.redis.failures = ["after"]
        self.assertFalse(sender._flush_spool_updates())
        self.assertEqual(sender._claim_due(100), [])  # backing off
        sender._spool_retry_at = 0
        self.assertEqual([r.event_id for r in sender._claim_due(100)], ["e1", "e2"])
        self.assertEqual(self.spool.pending_count(), 2)


class RedisSenderTests(unittest.TestCase):
    """The worker thread end to end with the Redis spool."""

    event = KafkaEBPFEventSenderTests.event

    def start(self, producer, redis=None):
        self.redis = redis or FakeRedis()
        self.prefix = f"test:{uuid.uuid4()}"
        sender = KafkaEBPFEventSender(
            spool_backend="redis", producer_factory=lambda config: producer, shutdown_timeout_seconds=5,
        )
        real = RedisEventSpool
        patcher = patch("sender.redis_spool.RedisEventSpool", side_effect=lambda: real(self.redis, self.prefix))
        patcher.start()
        self.addCleanup(patcher.stop)
        sender.start()
        self.addCleanup(sender.close)
        return sender

    def stored(self):
        return self.redis._hlen(f"{self.prefix}:data")

    def ids(self, producer):
        return [json.loads(record["value"])["event_id"] for record in producer.records]

    def test_delivery_empties_the_spool(self):
        producer = FakeProducer({})
        sender = self.start(producer)
        sender.submit(self.event())
        self.assertTrue(wait_until(lambda: producer.records and self.stored() == 0))
        self.assertEqual(self.ids(producer), ["event-1"])

    def test_kafka_outage_spools_then_replays(self):
        producer = FakeProducer({})
        producer.available = False
        sender = self.start(producer)
        for i in range(5):
            sender.submit(self.event(f"e{i}"))
        self.assertTrue(wait_until(lambda: self.stored() == 5))
        producer.available = True
        self.assertTrue(wait_until(lambda: self.stored() == 0, timeout=6))
        self.assertEqual(sorted(self.ids(producer)), [f"e{i}" for i in range(5)])

    def test_invalid_event_is_quarantined(self):
        sender = self.start(FakeProducer({}))
        invalid = self.event()
        invalid["event_details"] = {"not_json": {1, 2}}
        sender.submit(invalid)
        self.assertTrue(wait_until(lambda: self.redis._hlen(f"{self.prefix}:dead") == 1))

    def test_worker_survives_a_redis_outage(self):
        producer = FakeProducer({})
        sender = self.start(producer)
        sender.submit(self.event("before"))
        self.assertTrue(wait_until(lambda: producer.records and self.stored() == 0))
        self.redis.down = True
        sender.submit(self.event("during"))
        self.assertTrue(wait_until(lambda: "during" in self.ids(producer)))
        self.redis.down = False
        self.assertTrue(wait_until(lambda: sender._spool_ready() and not sender._acked))
        sender.submit(self.event("after"))
        self.assertTrue(wait_until(lambda: "after" in self.ids(producer) and self.stored() == 0))
        self.assertTrue(sender._thread.is_alive())
        self.assertEqual(self.ids(producer), ["before", "during", "after"])

    def test_submit_does_not_block_while_redis_hangs(self):
        redis = FakeRedis()
        redis._hlen = lambda _key: time.sleep(1) or 0
        sender = self.start(FakeProducer({}), redis)
        started = time.monotonic()
        for i in range(100):
            self.assertTrue(sender.submit(self.event(f"e{i}")))
        self.assertLess(time.monotonic() - started, 0.5)


class BackendSelectionTests(unittest.TestCase):
    def test_backend_selection(self):
        with patch.dict(os.environ):
            os.environ.pop("EBPF_SPOOL_BACKEND", None)
            self.assertEqual(KafkaEBPFEventSender().spool_backend, "redis")
            os.environ["EBPF_SPOOL_BACKEND"] = "sqlite"
            self.assertEqual(KafkaEBPFEventSender().spool_backend, "sqlite")
        with self.assertRaises(ValueError):
            KafkaEBPFEventSender(spool_backend="other")


if __name__ == "__main__":
    unittest.main()
