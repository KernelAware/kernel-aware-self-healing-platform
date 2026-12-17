"""Optional application, hardware, power, and driver event vocabulary."""

ADVANCED_EVENT_TYPES = frozenset({
    "APPLICATION_LATENCY",
    "DATABASE_QUERY",
    "HTTP_REQUEST",
    "TLS_HANDSHAKE",
    "DNS_REQUEST",
    "SCHEDULER_LATENCY",
    "LOCK_WAIT",
    "HARDWARE_EVENT",
    "POWER_STATE",
    "DRIVER_OPERATION",
})
