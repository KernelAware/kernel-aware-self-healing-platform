import uuid
from datetime import datetime, timezone


EVENT_TYPE_NAMES = {
    "BLOCK_IO": "block_io_latency",
}


def event_from_bcc(data, system_id: int) -> dict:
    """Convert a BCC event into the common eBPF event envelope."""
    raw = data if isinstance(data, dict) else {name: getattr(data, name) for name in dir(data) if not name.startswith("_")}

    raw_event_type = str(raw.get("event_type", "unknown")).upper()
    details = raw.get("event_details") or {}
    event_type = EVENT_TYPE_NAMES.get(raw_event_type, raw_event_type.lower())
    comm = raw.get("comm") or raw.get("process_name")
    latency_ms = raw.get("latency_ms", details.get("latency_ms"))

    # Keep event_id/system_id for backend deduplication and tenant routing. The
    # fields below are the stable, consumer-facing event contract.
    default_severity = "warning" if event_type == "block_io_latency" else "info"
    event = {
        "event_id": str(uuid.uuid4()),
        "system_id": system_id,
        "event_type": event_type,
        "timestamp": int(datetime.now(timezone.utc).timestamp()),
        "pid": raw.get("pid") or None,
        "comm": comm or None,
        "device": raw.get("device") or details.get("device"),
        "latency_ms": latency_ms,
        "severity": str(raw.get("severity", default_severity)).lower(),
        "source": "ebpf",
    }

    # Preserve fields currently used by the backend and dashboard while the
    # normalized fields above become the public contract.
    event["tgid"] = raw.get("tgid") or None
    event["process_name"] = comm or None
    event["service_name"] = raw.get("service_name") or None
    event["event_details"] = details
    return event
