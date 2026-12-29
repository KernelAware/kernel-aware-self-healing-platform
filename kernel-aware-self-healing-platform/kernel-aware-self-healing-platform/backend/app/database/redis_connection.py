import os

import redis


# The backend has one shared Redis client.  Connection details are configurable
# for host and Docker deployments without introducing a second Redis service.
redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    db=int(os.getenv("REDIS_DB", "0")),
    password=os.getenv("REDIS_PASSWORD") or None,
    socket_connect_timeout=float(os.getenv("REDIS_CONNECT_TIMEOUT_SECONDS", "3")),
    socket_timeout=float(os.getenv("REDIS_TIMEOUT_SECONDS", "5")),
    health_check_interval=30,
    decode_responses=True,
)

# Redis can be recovering while the API process starts.  Let request handling
# return 503 so the Kafka consumer retries without committing its offset.
try:  # pragma: no cover - depends on external Redis availability.
    redis_client.ping()
except redis.RedisError:
    pass
