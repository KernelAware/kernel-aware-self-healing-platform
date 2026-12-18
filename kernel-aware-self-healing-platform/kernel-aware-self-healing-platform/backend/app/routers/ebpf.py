from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query

from schemas.ebpf import EBPFEventBatch
from services.ebpf_events import retrieve_events, store_events

router = APIRouter()
MAX_LIMIT = 1000


@router.post("/ebpf/events")
def ingest_ebpf_events(batch: EBPFEventBatch):
    try:
        accepted, duplicates = store_events(batch.events)
    except Exception as error:
        raise HTTPException(status_code=503, detail="eBPF event storage unavailable") from error
    return {"accepted": accepted, "rejected": len(batch.events) - accepted - duplicates, "duplicates": duplicates}


@router.get("/ebpf/events")
def get_ebpf_events(
    system_id: int = Query(..., gt=0),
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    service_name: str | None = None,
    pid: int | None = Query(default=None, ge=1),
    event_type: str | None = None,
    limit: int = Query(default=500, ge=1, le=MAX_LIMIT),
):  
    now = datetime.now(timezone.utc)
    start = start_time or now - timedelta(minutes=5)
    end = end_time or now
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    if start > end:
        raise HTTPException(status_code=422, detail="start_time must not be after end_time")
    if (end - start).total_seconds() > 7 * 86400:
        raise HTTPException(status_code=422, detail="time range must not exceed 7 days")
    try:
        events = retrieve_events(system_id, start, end, service_name=service_name, pid=pid, event_type=event_type, limit=limit)
    except Exception as error:
        raise HTTPException(status_code=503, detail="eBPF event storage unavailable") from error
    return {"system_id": system_id, "events": events, "count": len(events), "start_time": start, "end_time": end}
