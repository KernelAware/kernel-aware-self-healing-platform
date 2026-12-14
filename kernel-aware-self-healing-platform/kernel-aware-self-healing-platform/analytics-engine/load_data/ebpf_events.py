import logging
import os
from datetime import datetime, timedelta, timezone

import requests

logger = logging.getLogger(__name__)
BACKEND_URL = os.environ.get("KAISP_BACKEND_URL", "http://localhost:8000").rstrip("/")
BEFORE_SECONDS = int(os.environ.get("EBPF_INCIDENT_WINDOW_BEFORE_SECONDS", "300"))
AFTER_SECONDS = int(os.environ.get("EBPF_INCIDENT_WINDOW_AFTER_SECONDS", "60"))


def _as_utc(value) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def retrieve_relevant_events(incident: dict, *, timeout=3) -> list[dict]:
    detected = incident.get("detected_at") or incident.get("created_at") or incident.get("updated_at")
    if not detected or not incident.get("system_id"):
        return []
    detection_time = _as_utc(detected)
    start = detection_time - timedelta(seconds=BEFORE_SECONDS)
    end = detection_time + timedelta(seconds=AFTER_SECONDS)
    params = {"system_id": int(incident["system_id"]), "start_time": start.isoformat(), "end_time": end.isoformat(), "limit": 1000}
    service = incident.get("service_name") or incident.get("service")
    pid = incident.get("pid")
    if service:
        params["service_name"] = service
    if pid:
        params["pid"] = int(pid)
    try:
        response = requests.get(f"{BACKEND_URL}/ebpf/events", params=params, timeout=timeout)
        response.raise_for_status()
        return response.json().get("events", [])
    except (requests.RequestException, ValueError, TypeError) as error:
        logger.warning("Unable to retrieve eBPF context for incident %s: %s", incident.get("incident_id"), error)
        return []
