import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from sender.kafka_ebpf_sender import KafkaEBPFEventSender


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


if __name__ == "__main__":
    unittest.main()
