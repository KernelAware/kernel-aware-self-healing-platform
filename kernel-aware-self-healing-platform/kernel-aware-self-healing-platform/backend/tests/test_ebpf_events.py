import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from schemas.ebpf import EBPFEvent  # noqa: E402
from services import ebpf_events  # noqa: E402


def make_event(event_id: str, system_id: int = 3, event_type: str = "process_start") -> EBPFEvent:
    return EBPFEvent(
        event_id=event_id,
        system_id=system_id,
        event_type=event_type,
        timestamp=datetime(2026, 12, 22, tzinfo=timezone.utc),
        pid=42,
        tgid=42,
        comm="demo",
        process_name="demo",
        service_name="demo.service",
        device=None,
        latency_ms=None,
        severity="info",
        source="ebpf",
        event_details={"description": "test"},
    )


class EBPFRedisServiceTests(unittest.TestCase):
    def test_store_uses_atomic_eval_and_keeps_system_keys_isolated(self):
        fake_redis = unittest.mock.Mock()
        fake_redis.eval.side_effect = [[1, 2], [1, 1]]
        events = [make_event("same", 3), make_event("same", 3), make_event("other", 4)]

        with patch.object(ebpf_events, "redis_client", fake_redis):
            accepted, duplicates = ebpf_events.store_events(events)

        self.assertEqual((accepted, duplicates), (2, 1))
        self.assertEqual(fake_redis.eval.call_count, 2)
        first_keys = fake_redis.eval.call_args_list[0].args[2:5]
        second_keys = fake_redis.eval.call_args_list[1].args[2:5]
        self.assertNotEqual(first_keys, second_keys)
        self.assertIn('"event_id":"same"', fake_redis.eval.call_args_list[0].args[-1])

    def test_retrieval_filters_and_preserves_complete_payload(self):
        event = make_event("e1").model_dump(mode="json")
        fake_redis = unittest.mock.Mock()
        fake_redis.zrangebyscore.return_value = ["e1"]
        fake_redis.hmget.return_value = [json.dumps(event)]

        with patch.object(ebpf_events, "redis_client", fake_redis):
            result = ebpf_events.retrieve_events(
                3,
                datetime(2026, 12, 21, tzinfo=timezone.utc),
                datetime(2026, 12, 23, tzinfo=timezone.utc),
                event_type="PROCESS_START",
                limit=10,
            )

        self.assertEqual(result[0]["event_id"], "e1")
        self.assertEqual(result[0]["system_id"], 3)
        self.assertEqual(result[0]["event_details"], {"description": "test"})


if __name__ == "__main__":
    unittest.main()
