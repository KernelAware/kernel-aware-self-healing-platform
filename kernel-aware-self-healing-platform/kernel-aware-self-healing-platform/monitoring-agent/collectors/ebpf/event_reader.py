
import time
import uuid

from datetime import datetime, timezone


EVENT_TYPE_NAMES = {
    "PROCESS_START": "process_start",
    "PROCESS_EXIT": "process_exit",
    "PROCESS_EXEC": "process_exec",
    "OOM_KILL": "oom_kill",
    "TCP_CONNECT": "tcp_connect",
    "BLOCK_IO": "block_io_latency",
    "SCHED_SWITCH": "sched_switch",
    "PAGE_FAULT": "page_fault",
    "SIGNAL_SEND": "signal_send",
    "SCHED_WAKEUP": "sched_wakeup",
    "SCHED_MIGRATE_TASK": "sched_migrate_task",
    "MM_PAGE_ALLOC": "mm_page_alloc",
    "MM_PAGE_FREE": "mm_page_free",
    "MM_DIRECT_RECLAIM_BEGIN": "mm_vmscan_direct_reclaim_begin",
    "BLOCK_RQ_REQUEUE": "block_rq_requeue",
    "TCP_RETRANSMIT_SKB": "tcp_retransmit",
    "INET_SOCK_SET_STATE": "inet_sock_set_state",
    "KFREE_SKB": "packet_drop",
    "WORKQUEUE_EXECUTE_START": "workqueue_execute_start",
    "WORKQUEUE_EXECUTE_END": "workqueue_execute_end",
    "BLOCK_RQ_ISSUE": "block_rq_issue",
    "BLOCK_RQ_COMPLETE": "block_rq_complete",
    "THERMAL_TEMPERATURE": "thermal_temperature",
    "THERMAL_ZONE_TRIP": "thermal_zone_trip",
    "COOLING_DEVICE_UPDATE": "cooling_device_update",
    "NVME_ASYNC_EVENT": "nvme_async_event",
    "FAN_SPEED_READING": "fan_speed_reading",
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

    severity = data.get("severity") or "info"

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

        "device": data.get("device"),
        "latency_ms": details.get("latency_ms"),

        "severity": severity,
        "source": "ebpf",

        "event_details": details
    }
