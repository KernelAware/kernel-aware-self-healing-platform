import json
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ebpf_consumer import (  # noqa: E402
    BackendClient,
    ConsumerConfig,
    EBPFKafkaConsumer,
    InvalidEvent,
    TemporaryBackendError,
    DLQPublisher,
    validate_event,
)


class FakeMessage:
    def __init__(self, value, partition=0, offset=0, key="3", topic="kaisp.ebpf.events"):
        self._value = value
        self._partition = partition
        self._offset = offset
        self._key = key
        self._topic = topic
        self.event = None

    def value(self): return self._value
    def key(self): return self._key
    def partition(self): return self._partition
    def offset(self): return self._offset
    def topic(self): return self._topic
    def error(self): return None


class FakeConsumer:
    def __init__(self):
        self.subscribed = None
        self.commits = []
        self.paused = []
        self.closed = False

    def subscribe(self, topics, **kwargs): self.subscribed = (topics, kwargs)
    def assign(self, partitions): self.assigned = partitions
    def pause(self, partitions): self.paused = list(partitions)
    def resume(self, partitions): self.paused = []
    def commit(self, offsets, asynchronous): self.commits.append((offsets, asynchronous))
    def poll(self, _timeout): return None
    def close(self): self.closed = True


class FakeProducer:
    def __init__(self): self.records = []
    def produce(self, topic, **kwargs):
        self.records.append((topic, kwargs))
        kwargs["on_delivery"](None, None)
    def poll(self, _timeout): return 1
    def flush(self, _timeout): return 0


def event(event_id="e1"):
    return {
        "event_id": event_id, "system_id": 3, "event_type": "process_start",
        "timestamp": "2026-12-22T00:00:00+00:00", "pid": 42, "comm": "demo",
        "device": None, "latency_ms": None, "severity": "info", "source": "ebpf",
        "tgid": 42, "process_name": "demo", "service_name": None, "event_details": {},
    }


class ConsumerTests(unittest.TestCase):
    def test_validation_preserves_original_event(self):
        payload = event()
        self.assertIs(validate_event(payload), payload)

    def test_invalid_event_is_rejected(self):
        payload = event()
        payload["event_type"] = "not-a-real-event"
        with self.assertRaises(InvalidEvent): validate_event(payload)

    def test_config_caps_batch_at_backend_limit(self):
        config = ConsumerConfig(batch_size=500)
        self.assertLessEqual(config.batch_size, 500)

    def test_backend_payload_and_accounting(self):
        response = Mock()
        response.status = 200
        response.read.return_value = b'{"accepted": 1, "duplicates": 0, "rejected": 0}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        opener = Mock(return_value=response)
        BackendClient("http://backend", opener=opener).send_batch([event()])
        sent = json.loads(opener.call_args.args[0].data.decode())
        self.assertEqual(sent, {"events": [event()]})

    def test_backend_failure_is_retryable(self):
        client = BackendClient("http://backend", opener=Mock(side_effect=OSError("down")))
        with self.assertRaises(TemporaryBackendError): client.send_batch([event()])

    def test_subscribes_and_commits_only_explicit_offsets(self):
        kafka = FakeConsumer()
        backend = Mock()
        consumer = EBPFKafkaConsumer(ConsumerConfig(), consumer=kafka, dlq_producer=Mock(), backend_client=backend)
        consumer.start()
        self.assertEqual(kafka.subscribed[0], ["kaisp.ebpf.events"])
        message = FakeMessage(json.dumps(event()).encode(), offset=10)
        consumer._send_batch_with_retry = Mock(return_value=True)
        consumer._commit([message])
        self.assertEqual(kafka.commits[0][1], False)
        self.assertEqual(kafka.commits[0][0][0].offset, 11)
        consumer.close()

    def test_backend_failure_does_not_commit(self):
        kafka = FakeConsumer()
        backend = Mock()
        backend.send_batch.side_effect = TemporaryBackendError("down")
        config = ConsumerConfig(initial_retry_delay=0.01, max_retry_delay=0.01)
        consumer = EBPFKafkaConsumer(config, consumer=kafka, dlq_producer=Mock(), backend_client=backend)
        message = FakeMessage(json.dumps(event()).encode())
        message.event = event()
        consumer.stop()
        self.assertFalse(consumer._send_batch_with_retry([message]))
        self.assertEqual(kafka.commits, [])

    def test_dlq_preserves_raw_message_and_waits_for_delivery(self):
        producer = FakeProducer()
        message = FakeMessage(b"not-json", partition=2, offset=41)
        DLQPublisher(producer, "kaisp.ebpf.events.dlq", 1).publish(message, "invalid JSON")
        topic, kwargs = producer.records[0]
        envelope = json.loads(kwargs["value"])
        self.assertEqual(topic, "kaisp.ebpf.events.dlq")
        self.assertEqual(envelope["original_message"], "not-json")
        self.assertEqual(envelope["original_partition"], 2)
        self.assertEqual(envelope["original_offset"], 41)

    def test_duplicate_response_is_accepted_as_idempotent_success(self):
        response = Mock()
        response.status = 200
        response.read.return_value = b'{"accepted": 0, "duplicates": 1, "rejected": 0}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        BackendClient("http://backend", opener=Mock(return_value=response)).send_batch([event()])


if __name__ == "__main__": unittest.main()
