import json
import os
import time
from datetime import datetime, timezone
from typing import Iterable

from database.redis_connection import redis_client
from schemas.ebpf import EBPFEvent

try:
    from prometheus_client import Counter, Histogram
except ImportError:  # pragma: no cover
    Counter = Histogram = None


def _metric(factory, name: str, description: str):
    if factory is None:
        class Noop:
            def inc(self, _amount=1): return None
            def observe(self, _amount): return None
        return Noop()
    try:
        return factory(name, description)
    except ValueError:
        return _metric(None, name, description)


EVENTS_PERSISTED = _metric(Counter, "ebpf_events_persisted_total", "eBPF events newly persisted in Redis.")
EVENTS_DUPLICATES = _metric(Counter, "ebpf_events_duplicates_total", "eBPF event replays ignored by event_id.")
REDIS_WRITE_LATENCY = _metric(Histogram, "ebpf_redis_write_seconds", "Redis eBPF batch persistence latency.")


def _retention_seconds() -> int:
    legacy = os.getenv("EBPF_RETENTION_SECONDS")
    if legacy is not None:
        return max(60, int(legacy))
    return max(1, int(os.getenv("EBPF_EVENT_RETENTION_DAYS", "7"))) * 86400


RETENTION_SECONDS = _retention_seconds()
MAX_EVENTS_PER_SYSTEM = max(1, int(os.getenv("EBPF_MAX_EVENTS_PER_SYSTEM", "100000")))
# Keep the current names by default; deployments can set kaisp:ebpf.
KEY_PREFIX = os.getenv("EBPF_REDIS_KEY_PREFIX", "ebpf").strip(":") or "ebpf"
EVENTS_KEY = f"{KEY_PREFIX}:events:{{system_id}}"
PAYLOADS_KEY = f"{KEY_PREFIX}:event_payloads:{{system_id}}"
SEEN_KEY = f"{KEY_PREFIX}:event_ids:{{system_id}}"


# Duplicate detection, writes, pruning, and TTL updates happen atomically in
# Redis. The first event_id wins, preserving the original payload/timestamp.
_STORE_EVENTS_SCRIPT = """
local accepted = 0
for i = 4, #ARGV, 3 do
    local event_id = ARGV[i]
    local score = ARGV[i + 1]
    local payload = ARGV[i + 2]
    if redis.call('SADD', KEYS[3], event_id) == 1 then
        redis.call('ZADD', KEYS[1], score, event_id)
        redis.call('HSET', KEYS[2], event_id, payload)
        accepted = accepted + 1
    end
end

local cutoff = tonumber(ARGV[3])
local expired = redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', cutoff)
for _, event_id in ipairs(expired) do
    redis.call('HDEL', KEYS[2], event_id)
    redis.call('SREM', KEYS[3], event_id)
end
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', cutoff)

local maximum = tonumber(ARGV[2])
local count = redis.call('ZCARD', KEYS[1])
if count > maximum then
    local old = redis.call('ZRANGE', KEYS[1], 0, count - maximum - 1)
    for _, event_id in ipairs(old) do
        redis.call('HDEL', KEYS[2], event_id)
        redis.call('SREM', KEYS[3], event_id)
    end
    redis.call('ZREMRANGEBYRANK', KEYS[1], 0, count - maximum - 1)
end

local ttl = tonumber(ARGV[1])
redis.call('EXPIRE', KEYS[1], ttl)
redis.call('EXPIRE', KEYS[2], ttl)
redis.call('EXPIRE', KEYS[3], ttl)
return {accepted, #ARGV / 3 - 1}
"""


def _score(event: EBPFEvent) -> float:
    return event.timestamp.timestamp()


def _keys(system_id: int) -> tuple[str, str, str]:
    return (
        EVENTS_KEY.format(system_id=system_id),
        PAYLOADS_KEY.format(system_id=system_id),
        SEEN_KEY.format(system_id=system_id),
    )


def store_events(events: Iterable[EBPFEvent]) -> tuple[int, int]:
    accepted = duplicate = 0
    grouped: dict[int, list[EBPFEvent]] = {}
    for event in events:
        grouped.setdefault(event.system_id, []).append(event)

    for system_id, system_events in grouped.items():
        zset_key, payload_key, seen_key = _keys(system_id)
        argv: list[str] = [
            str(RETENTION_SECONDS),
            str(MAX_EVENTS_PER_SYSTEM),
            str(time.time() - RETENTION_SECONDS),
        ]
        for event in system_events:
            payload = event.model_dump(mode="json")
            argv.extend((str(event.event_id), str(_score(event)), json.dumps(payload, separators=(",", ":"))))

        started = time.monotonic()
        result = redis_client.eval(_STORE_EVENTS_SCRIPT, 3, zset_key, payload_key, seen_key, *argv)
        REDIS_WRITE_LATENCY.observe(time.monotonic() - started)
        accepted_for_system = int(result[0])
        accepted += accepted_for_system
        duplicate_for_system = len(system_events) - accepted_for_system
        duplicate += duplicate_for_system
        EVENTS_PERSISTED.inc(accepted_for_system)
        EVENTS_DUPLICATES.inc(duplicate_for_system)
    return accepted, duplicate


def retrieve_events(
    system_id: int,
    start_time: datetime,
    end_time: datetime,
    *,
    service_name: str | None = None,
    pid: int | None = None,
    event_type: str | None = None,
    limit: int = 500,
) -> list[dict]:
    zset_key, payload_key, _ = _keys(system_id)
    ids = redis_client.zrangebyscore(
        zset_key,
        start_time.timestamp(),
        end_time.timestamp(),
        start=0,
        num=max(limit * 4, limit),
    )
    if not ids:
        return []
    payloads = redis_client.hmget(payload_key, ids)
    results = []
    for raw in payloads:
        if not raw:
            continue
        event = json.loads(raw)
        if service_name and event.get("service_name") != service_name:
            continue
        if pid is not None and event.get("pid") != pid and event.get("tgid") != pid:
            continue
        if event_type and event.get("event_type") != event_type.lower():
            continue
        results.append(event)
        if len(results) >= limit:
            break
    return results


def retrieve_event(system_id: int, event_id: str) -> dict | None:
    _, payload_key, _ = _keys(system_id)
    raw = redis_client.hget(payload_key, event_id)
    return json.loads(raw) if raw else None


def parse_time(value: datetime | None, default: datetime) -> datetime:
    value = value or default
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
