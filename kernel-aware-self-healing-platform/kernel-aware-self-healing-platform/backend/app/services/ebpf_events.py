import json
import os
from datetime import datetime, timezone
from typing import Iterable

from database.redis_connection import redis_client
from schemas.ebpf import EBPFEvent

RETENTION_SECONDS = int(os.getenv("EBPF_RETENTION_SECONDS", "86400"))
EVENTS_KEY = "ebpf:events:{system_id}"
PAYLOADS_KEY = "ebpf:event_payloads:{system_id}"
SEEN_KEY = "ebpf:event_ids:{system_id}"


def _score(event: EBPFEvent) -> float:
    return event.timestamp.timestamp()


def _keys(system_id: int) -> tuple[str, str, str]:
    return EVENTS_KEY.format(system_id=system_id), PAYLOADS_KEY.format(system_id=system_id), SEEN_KEY.format(system_id=system_id)


def store_events(events: Iterable[EBPFEvent]) -> tuple[int, int]:
    accepted = duplicate = 0
    grouped: dict[int, list[EBPFEvent]] = {}
    for event in events:
        grouped.setdefault(event.system_id, []).append(event)

    for system_id, system_events in grouped.items():
        zset_key, payload_key, seen_key = _keys(system_id)
        pipe = redis_client.pipeline(transaction=True)
        new_events = []
        batch_ids = set()
        for event in system_events:
            event_id = str(event.event_id)
            if event_id in batch_ids or redis_client.sismember(seen_key, event_id):
                duplicate += 1
                continue
            batch_ids.add(event_id)
            payload = event.model_dump(mode="json")
            pipe.zadd(zset_key, {event_id: _score(event)})
            pipe.hset(payload_key, event_id, json.dumps(payload, separators=(",", ":")))
            pipe.sadd(seen_key, event_id)
            new_events.append(event)
        if new_events:
            pipe.expire(zset_key, RETENTION_SECONDS)
            pipe.expire(payload_key, RETENTION_SECONDS)
            pipe.expire(seen_key, RETENTION_SECONDS)
            pipe.execute()
            accepted += len(new_events)
    return accepted, duplicate


def retrieve_events(system_id: int, start_time: datetime, end_time: datetime, *, service_name: str | None = None, pid: int | None = None, event_type: str | None = None, limit: int = 500) -> list[dict]:
    zset_key, payload_key, _ = _keys(system_id)
    ids = redis_client.zrangebyscore(zset_key, start_time.timestamp(), end_time.timestamp(), start=0, num=limit * 4)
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


def parse_time(value: datetime | None, default: datetime) -> datetime:
    value = value or default
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
