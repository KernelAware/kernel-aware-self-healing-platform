from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


EVENT_TYPES = {
    "process_start", "process_exit", "process_exec", "oom_kill",
    "tcp_connect", "tcp_close", "tcp_retransmit", "tcp_reset",
    "sched_switch", "page_fault", "block_io_latency", "signal_send",
    "sched_wakeup", "sched_migrate_task", "mm_page_alloc", "mm_page_free",
    "mm_vmscan_direct_reclaim_begin", "block_rq_requeue", "tcp_retransmit",
    "inet_sock_set_state", "packet_drop", "workqueue_execute_start",
    "workqueue_execute_end",
    "block_rq_issue", "block_rq_complete",
    "thermal_temperature", "thermal_zone_trip",
    "cooling_device_update", "nvme_async_event", "fan_speed_reading",
}
SEVERITIES = {"info", "warning", "error", "critical"}


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class EBPFEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=128)
    system_id: int = Field(gt=0)
    event_type: str
    timestamp: datetime
    pid: int | None = Field(default=None, ge=1)
    comm: str | None = Field(default=None, max_length=256)
    device: str | None = Field(default=None, max_length=256)
    latency_ms: float | None = Field(default=None, ge=0)
    source: str = "ebpf"
    tgid: int | None = Field(default=None, ge=1)
    process_name: str | None = Field(default=None, max_length=256)
    service_name: str | None = Field(default=None, max_length=256)
    severity: str = "INFO"
    event_details: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_type")
    @classmethod
    def valid_type(cls, value: str) -> str:
        value = value.lower().strip()
        if value not in EVENT_TYPES:
            raise ValueError("unsupported eBPF event type")
        return value

    @field_validator("severity")
    @classmethod
    def valid_severity(cls, value: str) -> str:
        value = value.lower().strip()
        if value not in SEVERITIES:
            raise ValueError("unsupported severity")
        return value

    @field_validator("timestamp")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        return _utc(value)

class EBPFEventBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[EBPFEvent] = Field(
        min_length=1,
        max_length=500
    )
