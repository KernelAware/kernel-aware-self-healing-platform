import json
import os
import re
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ebpf_consumer import (  # noqa: E402
    BackendClient,
    ConsumedEvent,
    ConsumerConfig,
    EBPFKafkaConsumer,
    InvalidEvent,
    PermanentBackendError,
    RejectedBatchError,
    TemporaryBackendError,
    DLQPublisher,
    _fallback_validate,
    validate_event,
)


def _backend_event_types():
    schema = Path(__file__).resolve().parents[4] / "backend/app/schemas/ebpf.py"
    block = re.search(r"EVENT_TYPES = \{([^}]*)\}", schema.read_text()).group(1)
    return set(re.findall(r'"([a-z_]+)"', block))


class FallbackValidationTests(unittest.TestCase):
    def test_every_backend_event_type_is_accepted(self):
        # The container has no backend code, so it uses its own list of types.
        for event_type in _backend_event_types():
            with self.subTest(event_type=event_type):
                _fallback_validate({
                    "event_id": "e", "system_id": 3, "event_type": event_type,
                    "timestamp": "2026-01-01T00:00:00+00:00",
                })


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


class RecordingConsumer(FakeConsumer):
    """Records call order and returns scripted poll results."""

    def __init__(self, polls=()):
        super().__init__()
        self.calls = []
        self.polls = list(polls)
        self.poll_timeouts = []

    def pause(self, partitions): self.calls.append("pause")
    def resume(self, partitions): self.calls.append("resume")

    def commit(self, offsets, asynchronous):
        self.calls.append("commit")
        super().commit(offsets, asynchronous)

    def poll(self, timeout):
        self.calls.append("poll")
        self.poll_timeouts.append(timeout)
        result = self.polls.pop(0) if self.polls else None
        return result() if callable(result) else result

    def committed(self):
        return [(o.partition, o.offset) for offsets, _ in self.commits for o in offsets]


class FakeBackend:
    """Rejects any batch holding a bad event; raises scripted errors first."""

    url = "http://backend/ebpf/events"

    def __init__(self, bad=(), errors=()):
        self.bad, self.errors, self.batches = set(bad), list(errors), []

    def send_batch(self, events):
        ids = [item["event_id"] for item in events]
        if self.errors:
            raise self.errors.pop(0)
        if self.bad.intersection(ids):
            raise RejectedBatchError("backend HTTP 422")
        self.batches.append(ids)
        return {"accepted": len(ids)}


def message(offset, partition=0, value=None):
    return FakeMessage(value or json.dumps(event(f"e{offset}")).encode(), partition=partition, offset=offset)


def consumed(offset, partition=0):
    return ConsumedEvent(message(offset, partition), event(f"e{offset}"))


class DeliveryTests(unittest.TestCase):
    def build(self, backend, polls=(), producer=None, **config):
        kafka = RecordingConsumer(polls)
        self.producer = producer or FakeProducer()
        consumer = EBPFKafkaConsumer(
            ConsumerConfig(initial_retry_delay=0.01, max_retry_delay=0.01, **config),
            consumer=kafka, dlq_producer=self.producer, backend_client=backend,
        )
        consumer.on_assign(kafka, ["p0"])
        return consumer, kafka

    def dlq_offsets(self):
        return [json.loads(kwargs["value"])["original_offset"] for _, kwargs in self.producer.records]

    def test_success_never_pauses(self):
        consumer, kafka = self.build(FakeBackend())
        self.assertTrue(consumer._send_batch_with_retry([consumed(1), consumed(2)]))
        self.assertEqual(kafka.calls, ["commit"])
        self.assertEqual(kafka.committed(), [(0, 3)])

    def test_failure_pauses_polls_then_commits_and_resumes(self):
        errors = [TemporaryBackendError("down"), TemporaryBackendError("down")]
        consumer, kafka = self.build(FakeBackend(errors=errors))
        self.assertTrue(consumer._send_batch_with_retry([consumed(1)]))
        self.assertEqual(kafka.calls[0], "pause")
        self.assertEqual(kafka.calls[-2:], ["commit", "resume"])
        self.assertGreaterEqual(kafka.calls.count("poll"), 2)
        self.assertEqual(kafka.calls.count("pause"), 1)
        self.assertEqual(kafka.calls.count("resume"), 1)

    def test_bad_event_is_isolated_and_sent_to_dlq(self):
        backend = FakeBackend(bad={"e5"})
        consumer, kafka = self.build(backend)
        self.assertTrue(consumer._send_batch_with_retry([consumed(i) for i in range(8)]))
        self.assertEqual(self.dlq_offsets(), [5])
        self.assertEqual([i for ids in backend.batches for i in ids], [f"e{i}" for i in range(8) if i != 5])
        self.assertEqual(kafka.committed(), [(0, 8)])
        self.assertIn("poll", kafka.calls)
        self.assertEqual(kafka.calls[-1], "resume")

    def test_unconfirmed_dlq_delivery_is_not_committed(self):
        producer = Mock()
        producer.produce.side_effect = lambda *_a, on_delivery, **_k: on_delivery("dlq down", None)
        consumer, kafka = self.build(FakeBackend(bad={"e2"}), producer=producer)
        kafka.polls = [None, None, lambda: consumer.stop()]
        self.assertFalse(consumer._send_batch_with_retry([consumed(1), consumed(2)]))
        # e1 was accepted before the DLQ failure; e2 (offset 2) must remain.
        self.assertEqual(kafka.committed(), [(0, 2)])

    def test_config_error_keeps_batch_and_does_not_commit(self):
        for status in (401, 403, 404):
            backend = FakeBackend(errors=[PermanentBackendError(f"HTTP {status}")] * 100)
            consumer, kafka = self.build(backend)
            kafka.polls = [None, lambda: consumer.stop()]
            self.assertFalse(consumer._send_batch_with_retry([consumed(1), consumed(2)]))
            self.assertEqual(kafka.commits, [])
            self.assertEqual(self.producer.records, [])
            self.assertEqual(kafka.calls[-1], "resume")

    def test_http_status_classification(self):
        def error_for(status):
            opener = Mock(side_effect=HTTPError("http://backend", status, "x", None, None))
            with self.assertRaises(Exception) as caught:
                BackendClient("http://backend", opener=opener).send_batch([event()])
            return type(caught.exception)

        for status in (400, 413, 422): self.assertIs(error_for(status), RejectedBatchError)
        for status in (401, 403, 404): self.assertIs(error_for(status), PermanentBackendError)
        for status in (408, 425, 429, 500, 503): self.assertIs(error_for(status), TemporaryBackendError)

    def test_rebalance_during_retry_abandons_batch_and_keeps_polled_message(self):
        polled = message(7, partition=1)
        consumer, kafka = self.build(FakeBackend(errors=[TemporaryBackendError("down")]))

        def rebalance():
            consumer.on_revoke(kafka, ["p0"])
            consumer.on_assign(kafka, ["p1"])
            return polled

        kafka.polls = [rebalance]
        self.assertFalse(consumer._send_batch_with_retry([consumed(1)]))
        self.assertEqual(kafka.commits, [])
        self.assertEqual(kafka.calls, ["pause", "poll", "pause", "resume"])
        self.assertIs(consumer._next_message(0), polled)

    def test_run_delivers_message_polled_during_retry(self):
        backend = FakeBackend(errors=[TemporaryBackendError("down")])
        consumer, kafka = self.build(backend, batch_size=1)
        kafka.polls = [message(1), message(2), lambda: consumer.stop()]
        consumer._retry_delay = lambda _attempt: 0
        consumer.run()
        self.assertEqual(backend.batches, [["e1"], ["e2"]])
        self.assertEqual(kafka.committed(), [(0, 2), (0, 3)])

    def test_poll_timeout_is_never_negative(self):
        # confluent-kafka blocks forever on a negative timeout.
        consumer, kafka = self.build(FakeBackend())
        with patch("ebpf_consumer.time.monotonic", side_effect=[0.0, 0.8, 0.999, 1.001, 1.002]):
            consumer._poll_while_paused(1.0, consumer._assignment_epoch)
        self.assertEqual(len(kafka.poll_timeouts), 2)
        self.assertEqual(kafka.poll_timeouts[-1], 0.0)

    def test_invalid_message_does_not_commit_past_undelivered_events(self):
        backend = FakeBackend(errors=[TemporaryBackendError("down")] * 100)
        consumer, kafka = self.build(backend)
        kafka.polls = [message(1), message(2, value=b"not-json"), lambda: consumer.stop()]
        consumer.run()
        self.assertEqual(kafka.commits, [])
        self.assertEqual(self.producer.records, [])

    def test_default_batch_size(self):
        with patch.dict(os.environ):
            os.environ.pop("EBPF_CONSUMER_BATCH_SIZE", None)
            self.assertEqual(ConsumerConfig.from_env().batch_size, 500)
        self.assertEqual(ConsumerConfig().batch_size, 500)


if __name__ == "__main__": unittest.main()
