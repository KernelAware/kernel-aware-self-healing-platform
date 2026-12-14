import json
import logging
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def event_from_bcc(data, system_id: int) -> dict:
    """Convert a BCC event struct without adding fields not in the struct."""
    raw = data if isinstance(data, dict) else {name: getattr(data, name) for name in dir(data) if not name.startswith("_")}
    event = {
        "event_id": str(uuid.uuid4()),
        "system_id": system_id,
        "event_type": str(raw["event_type"]),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": str(raw.get("severity", "INFO")),
        "event_details": {},
    }
    for field in ("pid", "tgid", "process_name", "service_name"):
        if raw.get(field) not in (None, "", 0):
            event[field] = raw[field]
    for key, value in raw.items():
        if key not in event and key not in {"event_type", "severity"}:
            event["event_details"][key] = value
    return event
