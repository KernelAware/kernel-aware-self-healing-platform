"""Tests for eBPF event storage.

The Lua script runs on a real Redis (EBPF_TEST_REDIS_URL, by default the local
server). Every key uses a unique "test:ebpf:" prefix, and only those keys are
deleted afterwards.
"""

import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import redis

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.append(str(Path(__file__).resolve().parents[2]))  # system_config

from schemas.ebpf import EBPFEvent  # noqa: E402
from services import ebpf_events  # noqa: E402

NOW = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=1)


def at(seconds: float) -> datetime:
    return NOW + timedelta(seconds=seconds)


def make_event(event_id, seconds=0.0, event_type="process_start", system_id=3, **fields) -> EBPFEvent:
    values = {
        "pid": 42, "tgid": 42, "comm": "demo", "process_name": "demo",
        "service_name": "demo.service", "event_details": {"description": "test"},
    }
    return EBPFEvent(
        event_id=event_id, system_id=system_id, event_type=event_type,
        timestamp=at(seconds), **{**values, **fields},
    )


def ids(events) -> list[str]:
    return [event["event_id"] for event in events]


class EBPFStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.redis = redis.Redis.from_url(
            os.getenv("EBPF_TEST_REDIS_URL", "redis://localhost:6379/0"),
            decode_responses=True, socket_connect_timeout=2, socket_timeout=5,
        )
        try:
            cls.redis.ping()
        except redis.RedisError as error:
            raise unittest.SkipTest(f"real Redis is required: {error}")

    def setUp(self):
        self.prefix = f"test:ebpf:{uuid.uuid4().hex}"
        self.addCleanup(self.delete_test_keys)
        for name, value in (("KEY_PREFIX", self.prefix), ("redis_client", self.redis)):
            patcher = patch.object(ebpf_events, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def delete_test_keys(self):
        keys = list(self.redis.scan_iter(match=f"{self.prefix}:*", count=1000))
        if keys:
            self.redis.delete(*keys)

    def limits(self, default, **overrides):
        limits = {**dict.fromkeys(ebpf_events.TYPE_NAMES, default), **overrides}
        patcher = patch.object(ebpf_events, "MAX_EVENTS_BY_TYPE", limits)
        patcher.start()
        self.addCleanup(patcher.stop)

    def near(self, types, anchor, *, start=-1000, end=1000, **kwargs):
        return ebpf_events.find_events_near(3, types, at(start), at(end), at(anchor), **kwargs)

    def stored(self, event_id, event_type="process_start") -> tuple:
        """Presence in the global index, type index, payload hash, and ID set."""
        index, payloads, seen = ebpf_events._keys(3)
        return (
            self.redis.zscore(index, event_id) is not None,
            self.redis.zscore(ebpf_events._type_key(3, event_type), event_id) is not None,
            bool(self.redis.hexists(payloads, event_id)),
            bool(self.redis.sismember(seen, event_id)),
        )

    # Storage

    def test_event_is_written_everywhere_with_a_ttl(self):
        self.assertEqual(ebpf_events.store_events([make_event("e1")]), (1, 0))
        self.assertEqual(self.stored("e1"), (True,) * 4)
        keys = list(self.redis.scan_iter(match=f"{self.prefix}:*"))
        self.assertEqual(len(keys), 4)
        for key in keys:
            self.assertGreater(self.redis.ttl(key), 0)

    def test_duplicates_are_ignored_and_the_first_payload_wins(self):
        self.assertEqual(ebpf_events.store_events([make_event("e1"), make_event("e1")]), (1, 1))
        changed = make_event("e1", 50, "oom_kill", comm="changed")
        self.assertEqual(ebpf_events.store_events([changed]), (0, 1))
        self.assertEqual(ebpf_events.retrieve_event(3, "e1")["comm"], "demo")
        self.assertEqual(self.stored("e1", "oom_kill"), (True, False, True, True))

    def test_systems_are_isolated(self):
        events = [make_event("same", system_id=3), make_event("same", system_id=4)]
        self.assertEqual(ebpf_events.store_events(events), (2, 0))

    def test_rare_types_survive_noisy_types(self):
        self.limits(10)
        ebpf_events.store_events([make_event("oom", -500, "oom_kill")])
        for batch in range(3):
            ebpf_events.store_events(
                [make_event(f"s{batch}-{i}", batch * 20 + i, "sched_switch") for i in range(20)]
            )
        self.assertEqual(self.stored("oom", "oom_kill"), (True,) * 4)
        self.assertEqual(self.redis.zcard(ebpf_events._type_key(3, "sched_switch")), 10)

    def test_eviction_removes_the_oldest_events_everywhere(self):
        self.limits(2, oom_kill=3)
        ebpf_events.store_events([make_event(f"e{i}", i) for i in range(4)])
        ebpf_events.store_events([make_event(f"o{i}", i, "oom_kill") for i in range(4)])
        self.assertEqual([self.stored(f"e{i}")[0] for i in range(4)], [False, False, True, True])
        self.assertEqual([self.stored(f"o{i}", "oom_kill")[0] for i in range(4)], [False, True, True, True])
        for i in range(2):
            self.assertEqual(self.stored(f"e{i}"), (False,) * 4)
        index, payloads, seen = ebpf_events._keys(3)
        self.assertEqual([self.redis.zcard(index), self.redis.hlen(payloads), self.redis.scard(seen)], [5, 5, 5])

    def test_expired_events_are_removed_everywhere(self):
        expired = make_event("old", -8 * 86400, "oom_kill")
        with patch.object(ebpf_events, "RETENTION_SECONDS", 30 * 86400):
            ebpf_events.store_events([expired])
        self.assertEqual(self.stored("old", "oom_kill"), (True,) * 4)
        ebpf_events.store_events([make_event("new")])  # a different type
        self.assertEqual(self.stored("old", "oom_kill"), (False,) * 4)

    def store_legacy(self, event_id, seconds):
        """Store an event as the previous version did: no type index."""
        event = make_event(event_id, seconds)
        index, payloads, seen = ebpf_events._keys(3)
        self.redis.zadd(index, {event_id: event.timestamp.timestamp()})
        self.redis.hset(payloads, event_id, event.model_dump_json())
        self.redis.sadd(seen, event_id)

    def test_events_from_before_the_type_indexes_stay_readable_then_expire(self):
        self.store_legacy("legacy", 0)
        self.store_legacy("legacy-expired", -8 * 86400)
        self.assertEqual(ebpf_events.store_events([make_event("new", 1), make_event("legacy")]), (1, 1))
        self.assertEqual(ids(self.near(None, 0).events), ["legacy", "new"])
        self.assertEqual(self.stored("legacy-expired"), (False,) * 4)

    # Queries

    def test_filters_apply_before_the_limit(self):
        noise = [make_event(f"n{i}", i / 100, "sched_switch", pid=1, tgid=1) for i in range(1500)]
        wanted = [
            make_event("oom", 400, "oom_kill", pid=1, tgid=1),
            make_event("pid", 401, "sched_switch", pid=7, tgid=1),
            make_event("tgid", 402, "sched_switch", pid=1, tgid=7),
            make_event("service", 403, "sched_switch", pid=1, tgid=1, service_name="nginx.service"),
            make_event("device", 404, "sched_switch", pid=1, tgid=1, device="sda"),
        ]
        for i in range(0, 1500, 500):
            ebpf_events.store_events(noise[i:i + 500])
        ebpf_events.store_events(wanted)
        self.assertEqual(ids(self.near(["oom_kill"], 0, limit=1).events), ["oom"])
        self.assertEqual(ids(self.near(["sched_switch"], 0, pid=7, limit=2).events), ["pid", "tgid"])
        self.assertEqual(ids(self.near(["sched_switch"], 0, service_name="nginx.service", limit=1).events), ["service"])
        self.assertEqual(ids(self.near(None, 0, device="sda", limit=1).events), ["device"])

    def test_returns_the_events_closest_to_the_anchor_sorted_by_time(self):
        ebpf_events.store_events(
            [make_event(f"a{i}", i, "tcp_connect") for i in range(0, 100, 2)]
            + [make_event(f"b{i}", i, "tcp_close") for i in range(1, 100, 2)]
        )
        both = ["tcp_connect", "tcp_close"]
        self.assertEqual(ids(self.near(both, 50.2, limit=5).events), ["a48", "b49", "a50", "b51", "a52"])
        self.assertEqual(ids(self.near(["tcp_close"], 50.2, limit=2).events), ["b49", "b51"])
        # The window still applies, and the anchor may lie outside it.
        self.assertEqual(ids(self.near(both, 50.2, start=50, end=52, limit=9).events), ["a50", "b51", "a52"])
        self.assertEqual(ids(self.near(both, 900, end=60, limit=2).events), ["b59", "a60"])
        self.assertEqual(ids(self.near(both, -900, start=10, limit=2).events), ["a10", "b11"])

    def test_paging_handles_many_events_with_the_same_timestamp(self):
        events = [make_event(f"same{i}", 5) for i in range(1200)]
        events += [make_event(f"later{i}", 6 + i) for i in range(100)]
        for i in range(0, len(events), 500):
            ebpf_events.store_events(events[i:i + 500])
        for anchor in (0, 5, 500):
            found = ids(self.near(["process_start"], anchor, limit=5000).events)
            self.assertEqual(len(found), 1300)
            self.assertEqual(len(set(found)), 1300)

    def test_scan_cap_is_reported(self):
        ebpf_events.store_events([make_event(f"e{i}", i) for i in range(30)])
        with patch.object(ebpf_events, "QUERY_MAX_SCAN", 10), self.assertLogs(ebpf_events.logger, "WARNING"):
            result = self.near(None, 0, pid=7)
        self.assertEqual((result.events, result.scanned, result.scan_capped), ([], 10, True))
        with patch.object(ebpf_events, "QUERY_MAX_SCAN", 30):
            self.assertFalse(self.near(None, 0, pid=7).scan_capped)  # everything was read
            self.assertFalse(self.near(None, 0, limit=5).scan_capped)

    def test_retrieve_events_returns_the_newest_in_time_order(self):
        ebpf_events.store_events([make_event(f"e{i}", i) for i in range(20)])
        found = ebpf_events.retrieve_events(3, at(0), at(15), event_type="PROCESS_START", pid=42, limit=3)
        self.assertEqual(ids(found), ["e13", "e14", "e15"])
        self.assertEqual(found[0]["event_details"], {"description": "test"})

    def test_latest_event_time(self):
        self.assertIsNone(ebpf_events.latest_event_time(3))
        ebpf_events.store_events([make_event("e1", 5), make_event("e2", 2, "oom_kill")])
        self.assertEqual(ebpf_events.latest_event_time(3), at(5))


class LimitSettingsTests(unittest.TestCase):
    def test_default_and_overrides(self):
        with patch.dict(os.environ):
            for name in ("EBPF_MAX_EVENTS_PER_TYPE", "EBPF_MAX_EVENTS_PER_TYPE_OVERRIDES", "EBPF_MAX_EVENTS_PER_SYSTEM"):
                os.environ.pop(name, None)
            self.assertEqual(set(ebpf_events._type_limits().values()), {20000})
            os.environ["EBPF_MAX_EVENTS_PER_TYPE"] = "100"
            os.environ["EBPF_MAX_EVENTS_PER_TYPE_OVERRIDES"] = "oom_kill=500, sched_switch=50,typo=1,page_fault=x"
            with self.assertLogs(ebpf_events.logger, "WARNING") as logs:
                limits = ebpf_events._type_limits()
        self.assertEqual(len(logs.output), 2)
        self.assertEqual([limits[t] for t in ("oom_kill", "sched_switch", "page_fault")], [500, 50, 100])


class IncidentRouteTests(unittest.TestCase):
    def call(self, incident, events):
        from routers import incidents

        search = Mock(return_value=ebpf_events.EventSearch(events, len(events), False))
        base = {"system_id": 3, "opened_at": at(0), "resolved_at": at(60)}
        with patch.object(incidents, "get_incident", return_value={**base, **incident}), \
                patch.object(incidents, "find_events_near", search):
            return incidents.get_incident_ebpf_events("i1", limit=10), search.call_args

    def test_category_types_and_anchor_are_passed_to_the_search(self):
        body, call = self.call({"category": "memory"}, [make_event("e1").model_dump(mode="json")])
        self.assertIn("oom_kill", call.args[1])
        self.assertEqual(call.args[2:], (at(0), at(60), at(0)))
        self.assertEqual((body["count"], body["scan_capped"]), (1, False))
        self.assertEqual(body["events"][0]["event_details"]["incident_id"], "i1")

    def test_service_incident_with_pid_keeps_events_without_a_service(self):
        events = [
            make_event("none", service_name=None).model_dump(mode="json"),
            make_event("other", service_name="x.service").model_dump(mode="json"),
        ]
        body, call = self.call({"category": "service", "target": "nginx.service", "pid": 42}, events)
        self.assertIsNone(call.kwargs["service_name"])
        self.assertEqual(ids(body["events"]), ["none"])
        _, call = self.call({"category": "service", "target": "nginx.service"}, [])
        self.assertEqual(call.kwargs["service_name"], "nginx.service")


if __name__ == "__main__":
    unittest.main()
