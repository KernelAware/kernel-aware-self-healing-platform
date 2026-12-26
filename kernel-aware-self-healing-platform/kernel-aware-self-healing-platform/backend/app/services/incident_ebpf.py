"""Select the kernel events that are relevant to one incident."""

import re
from datetime import datetime, timedelta, timezone

from services.ebpf_events import find_events_near, latest_event_time

# Events are collected from this long before the alert to this long after it.
WINDOW_BEFORE = timedelta(minutes=2)
WINDOW_AFTER = timedelta(minutes=2)

_LIFECYCLE = ("process_start", "process_exec", "process_exit", "signal_send")
_SCHEDULER = ("sched_switch", "sched_wakeup", "sched_migrate_task")
_SERVICE = ("service", (*_LIFECYCLE, "oom_kill"))

# category -> (match scope, event types)
CATEGORY_EVENTS = {
    "cpu": ("system", _SCHEDULER),
    "memory": ("system", (
        "oom_kill", "mm_vmscan_direct_reclaim_begin", "page_fault",
        "mm_page_alloc", "mm_page_free",
    )),
    # Whole system for now: disk events do not carry a device yet.
    "disk": ("system", (
        "block_io_latency", "block_rq_issue", "block_rq_complete", "block_rq_requeue",
    )),
    "network": ("system", (
        "tcp_connect", "tcp_close", "tcp_retransmit", "tcp_reset",
        "inet_sock_set_state", "packet_drop",
    )),
    "hardware": ("system", (
        "thermal_temperature", "thermal_zone_trip",
        "cooling_device_update", "nvme_async_event", "fan_speed_reading",
    )),
    "process": ("pid", (*_LIFECYCLE, "page_fault", *_SCHEDULER)),
    "service": _SERVICE,
    "services": _SERVICE,
}

MESSAGES = {
    "category_not_applicable": "Kernel events do not apply to {category} alerts.",
    "missing_pid": "This process alert has no usable PID, so its kernel events cannot be identified.",
    "missing_service_name": "This service alert has no usable service name, so its kernel events cannot be identified.",
}


def _opened_at(incident: dict) -> datetime:
    value = incident.get("opened_at") or incident.get("created_at")
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


def _trigger(incident: dict) -> dict:
    return (incident.get("detail") or {}).get("trigger") or {}


def _pid(incident: dict) -> int | None:
    # Process targets look like "name@service=unit@pid=123".
    in_target = re.search(r"@pid=(\d+)$", str(incident.get("target") or ""))
    for value in (
        incident.get("pid"),
        (incident.get("detail") or {}).get("pid"),
        _trigger(incident).get("pid"),
        in_target and in_target.group(1),
    ):
        try:
            if value is not None and int(value) > 0:
                return int(value)
        except (TypeError, ValueError):
            continue
    return None


def _service_name(incident: dict) -> str | None:
    """The target as a unit name, whether or not it has the .service suffix."""
    name = str(incident.get("target") or "").split("@pid=")[0].strip()
    # The detector always appends ".service", even to a target that has it.
    while name.endswith(".service"):
        name = name.removesuffix(".service")
    if not name or re.search(r"\s", name) or name.lower() in {"unknown", "host", "none"}:
        return None
    return f"{name}.service"


def events_for_incident(incident: dict, limit: int) -> dict:
    """Return the relevant events closest to the moment the incident opened.

    ``window_complete``: the window has fully passed. ``caught_up``: the newest
    stored event has reached the window end, so none of the window is still in
    the pipeline. Without a search, ``caught_up`` and ``newest_event_time`` are
    None.
    """
    system_id = int(incident["system_id"])
    category = str(incident.get("category") or "").strip().lower()
    opened_at = _opened_at(incident)
    start = opened_at - WINDOW_BEFORE
    end = opened_at + WINDOW_AFTER
    scope, event_types = CATEGORY_EVENTS.get(category, (None, ()))

    reason = None
    identity = {}
    if scope is None:
        reason = "category_not_applicable"
    elif scope == "pid":
        identity["pid"] = _pid(incident)
        if identity["pid"] is None:
            reason = "missing_pid"
    elif scope == "service":
        identity["service_name"] = _service_name(incident)
        if identity["service_name"] is None:
            reason = "missing_service_name"

    newest = search = None
    if reason is None:
        # Read before searching: if this has reached the window end, the
        # search below cannot have run too early.
        newest = latest_event_time(system_id)
        search = find_events_near(
            system_id, event_types, start, end, opened_at, limit=limit, **identity,
        )

    return {
        "system_id": system_id,
        "applicable": scope is not None,
        "match_scope": scope,
        "reason": reason,
        "message": MESSAGES[reason].format(category=category or "uncategorized") if reason else None,
        "start_time": start,
        "end_time": end,
        "newest_event_time": newest,
        "window_complete": datetime.now(timezone.utc) >= end,
        "caught_up": (newest is not None and newest >= end) if search else None,
        "scan_capped": search.scan_capped if search else False,
        "count": len(search.events) if search else 0,
        "events": search.events if search else [],
    }
