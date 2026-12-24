"""Redis replacement for SQLiteEventSpool, with the same methods.

Assumes ONE monitoring agent per system_id/prefix.

A command that times out may still have run on the server. Every write is
therefore safe to repeat, and ``claim_due`` compares the Redis in-flight set
with the ids it actually returned, so a claim whose reply was lost becomes due
again without restarting the agent.
"""

import json
import os
import time
from contextlib import contextmanager

try:
    import redis
    from redis.backoff import NoBackoff
    from redis.exceptions import RedisError
    from redis.retry import Retry
except ImportError:  # pragma: no cover - allows tests with a fake client.
    redis = None

    class RedisError(Exception):
        pass

from .kafka_ebpf_sender import SpoolFullError, SpoolRecord, SpoolUnavailableError

RECONCILE_SECONDS = 30


@contextmanager
def _redis_errors():
    try:
        yield
    except RedisError as error:
        raise SpoolUnavailableError(f"Redis spool: {error}") from error


class RedisEventSpool:
    def __init__(self, client=None, prefix=None, max_events=None):
        if client is None and redis is None:
            raise RuntimeError("redis is required for the Redis spool; install monitoring-agent/requirements.txt")
        self.client = client if client is not None else redis.Redis.from_url(
            os.getenv("EBPF_SPOOL_REDIS_URL", "redis://localhost:6379/0"),
            decode_responses=True,
            socket_timeout=5,
            socket_connect_timeout=3,
            # One immediate retry replaces a stale connection; the sender does
            # the real back-off.
            retry=Retry(NoBackoff(), 1),
        )
        prefix = prefix or os.getenv(
            "EBPF_SPOOL_REDIS_PREFIX",
            f"ebpf:spool:{os.getenv('KAISP_SYSTEM_ID', '3')}",
        )
        self.pending = f"{prefix}:pending"    # sorted set: id -> time it is due
        self.inflight = f"{prefix}:inflight"  # set: ids handed to Kafka
        self.data = f"{prefix}:data"          # hash: id -> record
        self.dead = f"{prefix}:dead"          # hash: id -> bad record
        self.max_events = max_events or int(os.getenv("EBPF_SPOOL_MAX_EVENTS", "200000"))
        self._claimed = set()  # ids handed to the sender and not settled yet
        self._reconcile_at = 0.0
        with _redis_errors():
            # Nothing is claimed yet, so this revives a previous run's events.
            self._reconcile()

    def _reconcile(self):
        """Make in-flight events that the sender does not hold due again."""
        lost = set(self.client.smembers(self.inflight)) - self._claimed
        if lost:
            self._make_due(lost)
        self._reconcile_at = time.monotonic() + RECONCILE_SECONDS

    def _make_due(self, ids):
        pipe = self.client.pipeline()
        pipe.zadd(self.pending, {i: 0 for i in ids})  # 0: ahead of newer events
        pipe.srem(self.inflight, *ids)
        pipe.execute()

    @_redis_errors()
    def store_many(self, records):
        if not records:
            return 0
        if self.client.hlen(self.data) + len(records) > self.max_events:
            raise SpoolFullError(f"Redis spool reached {self.max_events} events")
        now = time.time()
        pipe = self.client.pipeline()
        for event_id, system_id, payload in records:
            pipe.hset(self.data, event_id, json.dumps([system_id, payload, 0]))
            pipe.zadd(self.pending, {event_id: now})
        pipe.execute()
        return len(records)

    @_redis_errors()
    def claim_due(self, limit):
        if limit <= 0:
            return []
        if time.monotonic() >= self._reconcile_at:
            self._reconcile()
        ids = self.client.zrangebyscore(self.pending, "-inf", time.time(), start=0, num=limit)
        if not ids:
            return []
        pipe = self.client.pipeline()  # MULTI/EXEC: all or nothing on the server
        pipe.zrem(self.pending, *ids)
        pipe.sadd(self.inflight, *ids)
        pipe.hmget(self.data, ids)
        self._reconcile_at = 0.0  # stays 0 if anything below fails
        rows = pipe.execute()[-1]
        records = [SpoolRecord(i, *json.loads(raw)) for i, raw in zip(ids, rows) if raw]
        orphans = [i for i, raw in zip(ids, rows) if not raw]
        if orphans:
            self.client.srem(self.inflight, *orphans)
        # Only now is the claim certain to reach the caller.
        self._claimed.update(record.event_id for record in records)
        self._reconcile_at = time.monotonic() + RECONCILE_SECONDS
        return records

    @_redis_errors()
    def release_many(self, event_ids):
        """Make claimed events that never reached Kafka due again.

        Not a failed attempt, so the stored attempts are left alone.
        """
        if not event_ids:
            return
        self._make_due(event_ids)
        self._claimed.difference_update(event_ids)

    def acknowledge(self, event_id):
        self.acknowledge_many([event_id])

    @_redis_errors()
    def acknowledge_many(self, event_ids):
        if not event_ids:
            return
        pipe = self.client.pipeline()
        pipe.hdel(self.data, *event_ids)
        pipe.srem(self.inflight, *event_ids)
        pipe.zrem(self.pending, *event_ids)
        pipe.execute()
        self._claimed.difference_update(event_ids)

    @_redis_errors()
    def reschedule(self, event_id, error, delay):
        raw = self.client.hget(self.data, event_id)
        if not raw:
            return 0
        system_id, payload, attempts = json.loads(raw)
        pipe = self.client.pipeline()
        pipe.hset(self.data, event_id, json.dumps([system_id, payload, attempts + 1]))
        pipe.srem(self.inflight, event_id)
        pipe.zadd(self.pending, {event_id: time.time() + delay})
        pipe.execute()
        self._claimed.discard(event_id)
        return attempts + 1

    @_redis_errors()
    def quarantine(self, event_id, system_id, payload, reason):
        pipe = self.client.pipeline()
        pipe.hset(self.dead, event_id, json.dumps([system_id, payload, reason[:2000]]))
        pipe.hdel(self.data, event_id)
        pipe.srem(self.inflight, event_id)
        pipe.zrem(self.pending, event_id)
        pipe.execute()
        self._claimed.discard(event_id)

    @_redis_errors()
    def pending_count(self):
        return self.client.hlen(self.data)

    @_redis_errors()
    def dead_letter_count(self):
        return self.client.hlen(self.dead)

    @_redis_errors()
    def close(self):
        self.client.close()
