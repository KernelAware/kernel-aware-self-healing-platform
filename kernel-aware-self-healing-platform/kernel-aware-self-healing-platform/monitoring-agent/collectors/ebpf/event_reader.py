
import time
import uuid

from datetime import datetime, timezone


EVENT_TYPE_NAMES = {
    "PROCESS_START": "process_start",
    "PROCESS_EXIT": "process_exit",
    "OOM_KILL": "oom_kill",
    "TCP_CONNECT": "tcp_connect",
    "BLOCK_IO": "block_io_latency",
}


def event_from_bcc(data, system_id):

    raw_event_type = str(
        data.get("event_type", "")
    ).upper()

    event_type = EVENT_TYPE_NAMES.get(
        raw_event_type
    )

    if event_type is None:
        raise ValueError(
            f"Unsupported eBPF event: {raw_event_type}"
        )

    timestamp_ns = int(
        data.get("timestamp_ns") or 0
    )

    if timestamp_ns:

        # Convert kernel monotonic time into UTC wall-clock time.
        now_mono = time.monotonic_ns()
        now_wall = time.time_ns()

        wall_timestamp_ns = (
            now_wall - (now_mono - timestamp_ns)
        )

        timestamp = datetime.fromtimestamp(
            wall_timestamp_ns / 1_000_000_000,
            tz=timezone.utc
        ).isoformat()

    else:

        timestamp = datetime.now(
            timezone.utc
        ).isoformat()

    details = data.get("event_details") or {}

    severity = "info"

    if event_type == "oom_kill":
        severity = "critical"

    elif event_type == "block_io_latency":
        severity = "warning"

    return {
        "event_id": str(uuid.uuid4()),
        "system_id": system_id,
        "event_type": event_type,
        "timestamp": timestamp,

        "pid": data.get("pid"),
        "tgid": data.get("tgid"),

        "comm": data.get("process_name"),
        "process_name": data.get("process_name"),
        "service_name": data.get("service_name"),

        "device": None,
        "latency_ms": details.get("latency_ms"),

        "severity": severity,
        "source": "ebpf",

        "event_details": details
    }
