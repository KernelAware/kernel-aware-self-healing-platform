import heapq
import json
import logging
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import islice
from typing import Iterable, Iterator

from database.redis_connection import redis_client
from schemas.ebpf import EVENT_TYPES, EBPFEvent

try:
    from prometheus_client import Counter, Histogram
except ImportError:  # pragma: no cover
    Counter = Histogram = None

logger = logging.getLogger(__name__)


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
# Fixed order: the Lua script refers to event types by position.
TYPE_NAMES = tuple(sorted(EVENT_TYPES))
TYPE_POSITIONS = {name: position for position, name in enumerate(TYPE_NAMES, start=1)}


def _type_limits() -> dict[str, int]:
    """Per-type limits: a default plus "type=limit,type=limit" overrides."""
    default = max(1, int(os.getenv("EBPF_MAX_EVENTS_PER_TYPE", "20000")))
    limits = dict.fromkeys(TYPE_NAMES, default)
    for item in os.getenv("EBPF_MAX_EVENTS_PER_TYPE_OVERRIDES", "").split(","):
        if not item.strip():
            continue
        name, _, value = item.partition("=")
        name = name.strip().lower()
        if name not in limits or not value.strip().isdigit():
            logger.warning("Ignoring invalid EBPF_MAX_EVENTS_PER_TYPE_OVERRIDES entry: %r", item)
            continue
        limits[name] = max(1, int(value))
    if os.getenv("EBPF_MAX_EVENTS_PER_SYSTEM"):
        logger.warning("EBPF_MAX_EVENTS_PER_SYSTEM is no longer used; set EBPF_MAX_EVENTS_PER_TYPE")
    return limits


MAX_EVENTS_BY_TYPE = _type_limits()
# Upper bound on the events one query may examine, and on each Redis read.
QUERY_MAX_SCAN = max(1, int(os.getenv("EBPF_QUERY_MAX_SCAN", "50000")))
QUERY_CHUNK = 500
# Keep the current names by default; deployments can set kaisp:ebpf.
KEY_PREFIX = os.getenv("EBPF_REDIS_KEY_PREFIX", "ebpf").strip(":") or "ebpf"


# Duplicate detection, writes, eviction, expiry, and TTL updates happen
# atomically in Redis. The first event_id wins, preserving the original
# payload/timestamp.
#
# KEYS: global index, payload hash, ID set, then one index per event type.
# ARGV: TTL, expiry cutoff, one limit per event type, then for each event its
#       id, score, type position, and payload.
_STORE_EVENTS_SCRIPT = """
local types = #KEYS - 3

local function forget(type_key, event_ids)
    for _, event_id in ipairs(event_ids) do
        redis.call('ZREM', KEYS[1], event_id)
        redis.call('HDEL', KEYS[2], event_id)
        redis.call('SREM', KEYS[3], event_id)
        if type_key then
            redis.call('ZREM', type_key, event_id)
        end
    end
end

local accepted = 0
for i = 3 + types, #ARGV, 4 do
    local event_id = ARGV[i]
    local score = ARGV[i + 1]
    if redis.call('SADD', KEYS[3], event_id) == 1 then
        redis.call('ZADD', KEYS[1], score, event_id)
        redis.call('ZADD', KEYS[3 + tonumber(ARGV[i + 2])], score, event_id)
        redis.call('HSET', KEYS[2], event_id, ARGV[i + 3])
        accepted = accepted + 1
    end
end

local ttl = tonumber(ARGV[1])
local cutoff = ARGV[2]
for t = 1, types do
    local type_key = KEYS[3 + t]
    forget(type_key, redis.call('ZRANGEBYSCORE', type_key, '-inf', cutoff))
    local excess = redis.call('ZCARD', type_key) - tonumber(ARGV[2 + t])
    if excess > 0 then
        forget(type_key, redis.call('ZRANGE', type_key, 0, excess - 1))
    end
    redis.call('EXPIRE', type_key, ttl)
end
-- Events stored before the type indexes existed are only in the global index.
forget(nil, redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', cutoff))

for k = 1, 3 do
    redis.call('EXPIRE', KEYS[k], ttl)
end
return accepted
"""


def _score(event: EBPFEvent) -> float:
    return event.timestamp.timestamp()


def _keys(system_id: int) -> tuple[str, str, str]:
    """The global index, payload hash, and ID set of one system."""
    return (
        f"{KEY_PREFIX}:events:{system_id}",
        f"{KEY_PREFIX}:event_payloads:{system_id}",
        f"{KEY_PREFIX}:event_ids:{system_id}",
    )


def _type_key(system_id: int, event_type: str) -> str:
    return f"{KEY_PREFIX}:events:{system_id}:{event_type}"


def store_events(events: Iterable[EBPFEvent]) -> tuple[int, int]:
    accepted = duplicate = 0
    grouped: dict[int, list[EBPFEvent]] = {}
    for event in events:
        grouped.setdefault(event.system_id, []).append(event)

    for system_id, system_events in grouped.items():
        keys = [*_keys(system_id), *(_type_key(system_id, name) for name in TYPE_NAMES)]
        argv: list[str] = [str(RETENTION_SECONDS), str(time.time() - RETENTION_SECONDS)]
        argv.extend(str(MAX_EVENTS_BY_TYPE[name]) for name in TYPE_NAMES)
        for event in system_events:
            payload = event.model_dump(mode="json")
            argv.extend((
                str(event.event_id),
                str(_score(event)),
                str(TYPE_POSITIONS[event.event_type]),
                json.dumps(payload, separators=(",", ":")),
            ))

        started = time.monotonic()
        accepted_for_system = int(redis_client.eval(_STORE_EVENTS_SCRIPT, len(keys), *keys, *argv))
        REDIS_WRITE_LATENCY.observe(time.monotonic() - started)
        accepted += accepted_for_system
        duplicate_for_system = len(system_events) - accepted_for_system
        duplicate += duplicate_for_system
        EVENTS_PERSISTED.inc(accepted_for_system)
        EVENTS_DUPLICATES.inc(duplicate_for_system)
    return accepted, duplicate


@dataclass(frozen=True)
class EventSearch:
    events: list[dict]
    scanned: int
    # True when the search stopped at QUERY_MAX_SCAN with candidates left, so
    # matching events further from the anchor may be missing.
    scan_capped: bool


def _walk(key: str, anchor: float, limit: float, *, forward: bool) -> Iterator[tuple[float, str]]:
    """Yield (distance from anchor, event_id) moving away from the anchor.

    Pages continue from the last score, not from a rank, so events stored or
    evicted during the search do not shift the remaining pages.
    """
    # Only the backward walk includes events exactly at the anchor.
    position: float | str = f"({anchor!r}" if forward else anchor
    size, same_score = 50, 0
    while True:
        read = redis_client.zrangebyscore if forward else redis_client.zrevrangebyscore
        page = read(key, position, limit, start=same_score, num=size, withscores=True)
        for event_id, score in page:
            yield abs(score - anchor), event_id
        if len(page) < size:
            return
        last = page[-1][1]
        tail = sum(1 for _, score in page if score == last)
        same_score = same_score + tail if position == last else tail
        position = last
        size = min(QUERY_CHUNK, size * 2)


def find_events_near(
    system_id: int,
    event_types: Iterable[str] | None,
    start_time: datetime,
    end_time: datetime,
    anchor_time: datetime,
    *,
    pid: int | None = None,
    service_name: str | None = None,
    device: str | None = None,
    limit: int = 500,
) -> EventSearch:
    """Return the matching events closest to ``anchor_time``, sorted by time.

    Type and identity filters apply before ``limit``. ``event_types=None``
    searches every type, including events stored before the type indexes.
    """
    start, end, anchor = (
        parse_time(value, value).timestamp() for value in (start_time, end_time, anchor_time)
    )
    if start > end or limit <= 0:
        return EventSearch([], 0, False)
    anchor = min(max(anchor, start), end)  # the same order for any outside anchor

    index_key, payload_key, _ = _keys(system_id)
    if event_types is None:
        index_keys = [index_key]
    else:
        index_keys = [_type_key(system_id, name) for name in sorted({t.lower().strip() for t in event_types})]
    candidates = heapq.merge(*(
        _walk(key, anchor, end if forward else start, forward=forward)
        for key in index_keys
        for forward in (False, True)
    ))

    filtered = bool(service_name or device or pid is not None)
    matched: list[dict] = []
    seen: set[str] = set()
    while len(matched) < limit and len(seen) < QUERY_MAX_SCAN:
        size = min(QUERY_CHUNK, QUERY_MAX_SCAN - len(seen))
        if not filtered:
            size = min(size, limit - len(matched))
        chunk = list(islice(candidates, size))
        if not chunk:
            break
        ids = [event_id for _, event_id in chunk if event_id not in seen]
        seen.update(ids)
        for raw in redis_client.hmget(payload_key, ids) if ids else ():
            if not raw:  # evicted since the index was read
                continue
            event = json.loads(raw)
            if service_name and event.get("service_name") != service_name:
                continue
            if device and event.get("device") != device:
                continue
            if pid is not None and event.get("pid") != pid and event.get("tgid") != pid:
                continue
            matched.append(event)
            if len(matched) >= limit:
                break

    capped = len(matched) < limit and len(seen) >= QUERY_MAX_SCAN and next(candidates, None) is not None
    if capped:
        logger.warning("eBPF search for system %s stopped after scanning %d events", system_id, len(seen))
    matched.sort(key=lambda event: datetime.fromisoformat(event["timestamp"]))
    return EventSearch(matched, len(seen), capped)


def latest_event_time(system_id: int) -> datetime | None:
    """Return the time of the newest stored event, or None if there is none."""
    newest = redis_client.zrevrange(_keys(system_id)[0], 0, 0, withscores=True)
    return datetime.fromtimestamp(newest[0][1], timezone.utc) if newest else None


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
    """Return the newest matching events in the window, sorted by time."""
    return find_events_near(
        system_id,
        [event_type] if event_type else None,
        start_time,
        end_time,
        end_time,
        service_name=service_name,
        pid=pid,
        limit=limit,
    ).events


def retrieve_event(system_id: int, event_id: str) -> dict | None:
    _, payload_key, _ = _keys(system_id)
    raw = redis_client.hget(payload_key, event_id)
    return json.loads(raw) if raw else None


def parse_time(value: datetime | None, default: datetime) -> datetime:
    value = value or default
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
