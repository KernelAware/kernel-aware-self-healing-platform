"""Tests for GET /incidents/{id}/ebpf-events.

Everything runs in memory: a fake Redis holds the events and get_incident is
replaced, so neither live Redis data nor PostgreSQL is used.
"""

import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.append(str(Path(__file__).resolve().parents[2]))  # system_config

# The shared client pings Redis on import; point it at a closed port.
with patch.dict(os.environ, {"REDIS_HOST": "127.0.0.1", "REDIS_PORT": "1"}):
    from routers import incidents
    from schemas.ebpf import EVENT_TYPES
    from services import ebpf_events, incident_ebpf

OPENED = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=1)

EXPECTED_TYPES = {
    "cpu": {"sched_switch", "sched_wakeup", "sched_migrate_task"},
    "memory": {"oom_kill", "mm_vmscan_direct_reclaim_begin", "page_fault", "mm_page_alloc", "mm_page_free"},
    "disk": {"block_io_latency", "block_rq_issue", "block_rq_complete", "block_rq_requeue"},
    "network": {"tcp_connect", "tcp_close", "tcp_retransmit", "tcp_reset", "inet_sock_set_state", "packet_drop"},
    "hardware": {
        "thermal_temperature", "thermal_zone_trip", "cooling_device_update", "nvme_async_event", "fan_speed_reading",
    },
    "process": {
        "process_start", "process_exec", "process_exit", "signal_send", "page_fault",
        "sched_switch", "sched_wakeup", "sched_migrate_task",
    },
    "service": {"process_start", "process_exec", "process_exit", "signal_send", "oom_kill"},
    "services": {"process_start", "process_exec", "process_exit", "signal_send", "oom_kill"},
}


class FakeRedis:
    """The read commands that the event search uses."""

    def __init__(self):
        self.indexes, self.payloads = {}, {}

    def add(self, event_id, seconds, event_type, **fields):
        time = OPENED + timedelta(seconds=seconds)
        event = {
            "event_id": event_id, "event_type": event_type, "timestamp": time.isoformat(),
            "pid": 1, "tgid": 1, "service_name": "other.service", "device": None, **fields,
        }
        index, _, _ = ebpf_events._keys(3)
        for key in (index, ebpf_events._type_key(3, event_type)):
            self.indexes.setdefault(key, {})[event_id] = time.timestamp()
        self.payloads[event_id] = json.dumps(event)

    def _range(self, key, low, high, start, num, reverse):
        def bound(value):
            exclusive = str(value).startswith("(")
            return float(str(value).lstrip("(")), exclusive

        (low, low_open), (high, high_open) = bound(low), bound(high)
        rows = sorted(((score, i) for i, score in self.indexes.get(key, {}).items()), reverse=reverse)
        return [
            (i, score) for score, i in rows
            if (score > low if low_open else score >= low) and (score < high if high_open else score <= high)
        ][start:start + num]

    def zrangebyscore(self, key, low, high, start, num, withscores):
        return self._range(key, low, high, start, num, False)

    def zrevrangebyscore(self, key, high, low, start, num, withscores):
        return self._range(key, low, high, start, num, True)

    def zrevrange(self, key, start, end, withscores):
        return self._range(key, "-inf", "inf", 0, 10**9, True)[start:end + 1]

    def hmget(self, _key, ids):
        return [self.payloads.get(i) for i in ids]


class IncidentEventTests(unittest.TestCase):
    def setUp(self):
        self.redis = FakeRedis()
        patcher = patch.object(ebpf_events, "redis_client", self.redis)
        patcher.start()
        self.addCleanup(patcher.stop)

    def call(self, category, *, target="host", pid=None, duration=0, limit=500, **fields):
        incident = {
            "system_id": 3, "category": category, "target": target,
            "opened_at": OPENED.isoformat(),
            "detail": {"pid": pid, "trigger": {"durationSeconds": duration}}, **fields,
        }
        with patch.object(incidents, "get_incident", return_value=incident):
            return incidents.get_incident_ebpf_events("INC-1", limit=limit)

    def ids(self, *args, **kwargs):
        return [event["event_id"] for event in self.call(*args, **kwargs)["events"]]

    def add_every_type(self, **fields):
        for event_type in EVENT_TYPES:
            self.redis.add(event_type, 0, event_type, **fields)

    def test_mapping_matches_the_specification(self):
        self.assertEqual({k: set(v[1]) for k, v in incident_ebpf.CATEGORY_EVENTS.items()}, EXPECTED_TYPES)
        self.assertLessEqual(set().union(*EXPECTED_TYPES.values()), EVENT_TYPES)

    def test_system_categories_return_only_their_types_from_the_whole_system(self):
        self.add_every_type()
        for category in ("cpu", "memory", "disk", "network", "hardware"):
            with self.subTest(category=category):
                body = self.call(category)
                self.assertEqual({e["event_type"] for e in body["events"]}, EXPECTED_TYPES[category])
                self.assertEqual((body["applicable"], body["match_scope"]), (True, "system"))
                self.assertIsNone(body["reason"])
                self.assertEqual(body["count"], len(body["events"]))

    def test_process_matches_pid_or_tgid(self):
        self.add_every_type(pid=42)
        body = self.call("process", pid="42")  # stored as a string
        self.assertEqual({e["event_type"] for e in body["events"]}, EXPECTED_TYPES["process"])
        self.assertEqual(body["match_scope"], "pid")

        self.redis.add("thread", 1, "sched_switch", pid=43, tgid=42)
        self.redis.add("unrelated", 1, "sched_switch", pid=99, tgid=99)
        found = self.ids("process", pid=42)
        self.assertIn("thread", found)
        self.assertNotIn("unrelated", found)

    def test_process_pid_can_come_from_the_target(self):
        self.redis.add("e", 0, "sched_switch", pid=3616)
        self.assertEqual(self.ids("process", target="chrome@service=user@1000.service@pid=3616"), ["e"])

    def test_service_matches_the_target_with_or_without_the_suffix(self):
        self.add_every_type(service_name="nginx.service")
        self.redis.add("unrelated", 0, "process_exit")
        self.redis.add("unnamed", 0, "process_exit", service_name=None)
        for category in ("service", "services"):
            for target in ("nginx", "nginx.service", "nginx.service.service"):
                with self.subTest(category=category, target=target):
                    body = self.call(category, target=target)
                    self.assertEqual({e["event_id"] for e in body["events"]}, EXPECTED_TYPES[category])
                    self.assertEqual(body["match_scope"], "service")

    def test_categories_without_kernel_events(self):
        self.add_every_type()
        for category in ("health", "logs", "HEALTH", "something-new", None):
            with self.subTest(category=category):
                body = self.call(category)
                self.assertEqual((body["applicable"], body["match_scope"]), (False, None))
                self.assertEqual(body["reason"], "category_not_applicable")
                self.assertEqual((body["events"], body["caught_up"]), ([], None))

    def test_missing_identity_is_reported_instead_of_returning_unrelated_events(self):
        self.add_every_type()
        cases = [("process", {"pid": pid}, "missing_pid") for pid in (None, "", "abc", 0, -5)]
        cases += [("service", {"target": t}, "missing_service_name") for t in ("", None, "unknown", ".service", "Whole System")]
        for category, fields, reason in cases:
            with self.subTest(category=category, fields=fields):
                body = self.call(category, **fields)
                self.assertEqual((body["applicable"], body["reason"], body["events"]), (True, reason, []))
                self.assertIn("no usable", body["message"])

    def test_window_is_two_minutes_either_side_of_the_alert(self):
        for name, seconds in (("too-early", -121), ("first", -120), ("last", 120), ("too-late", 121)):
            self.redis.add(name, seconds, "sched_switch")
        body = self.call("cpu", duration=300)  # the rule duration does not matter
        self.assertEqual([e["event_id"] for e in body["events"]], ["first", "last"])
        self.assertEqual(body["start_time"], OPENED - timedelta(minutes=2))
        self.assertEqual(body["end_time"], OPENED + timedelta(minutes=2))

    def test_resolution_time_does_not_change_the_window(self):
        body = self.call("cpu", resolved_at=(OPENED + timedelta(seconds=5)).isoformat())
        self.assertEqual(body["end_time"], OPENED + timedelta(minutes=2))

    def test_filters_apply_before_the_limit_and_the_closest_events_win(self):
        for i in range(700):
            self.redis.add(f"noise{i}", i / 1000, "sched_switch")
        for seconds in (-110, -100, -3, 4, 50):
            self.redis.add(f"p{seconds}", seconds, "sched_switch", pid=42)
        self.assertEqual(self.ids("process", pid=42, limit=2), ["p-3", "p4"])

    def test_caught_up_follows_the_newest_event_of_any_type(self):
        body = self.call("cpu")
        self.assertEqual((body["newest_event_time"], body["caught_up"]), (None, False))

        self.redis.add("e1", 119, "sched_switch")
        body = self.call("cpu")
        self.assertEqual((body["count"], body["caught_up"]), (1, False))
        self.assertEqual(body["newest_event_time"], OPENED + timedelta(seconds=119))
        self.assertTrue(body["window_complete"])  # time has passed, events have not arrived

        self.redis.add("e2", 120, "tcp_connect")
        self.assertTrue(self.call("cpu")["caught_up"])

    def test_window_still_open(self):
        body = self.call("cpu", opened_at=datetime.now(timezone.utc).isoformat())
        self.assertEqual((body["window_complete"], body["caught_up"]), (False, False))

    def test_unknown_incident_and_storage_failure(self):
        with patch.object(incidents, "get_incident", return_value=None), self.assertRaises(HTTPException) as caught:
            incidents.get_incident_ebpf_events("missing", limit=10)
        self.assertEqual(caught.exception.status_code, 404)
        with patch.object(self.redis, "zrevrange", side_effect=ConnectionError), self.assertRaises(HTTPException) as caught:
            self.call("cpu")
        self.assertEqual(caught.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
