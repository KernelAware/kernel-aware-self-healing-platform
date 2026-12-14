from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


EVENT_TYPES = {
    "PROCESS_START", "PROCESS_EXIT", "PROCESS_EXEC", "OOM_KILL",
    "TCP_CONNECT", "TCP_CLOSE", "TCP_RETRANSMIT", "TCP_RESET",
    "SCHED_SWITCH", "PAGE_FAULT", "BLOCK_IO", "SIGNAL_SEND",
}
SEVERITIES = {"INFO", "WARNING", "ERROR", "CRITICAL"}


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
    tgid: int | None = Field(default=None, ge=1)
    process_name: str | None = Field(default=None, max_length=256)
    service_name: str | None = Field(default=None, max_length=256)
    severity: str = "INFO"
    event_details: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_type")
    @classmethod
    def valid_type(cls, value: str) -> str:
        value = value.upper().strip()
        if value not in EVENT_TYPES:
            raise ValueError("unsupported eBPF event type")
        return value

    @field_validator("severity")
    @classmethod
    def valid_severity(cls, value: str) -> str:
        value = value.upper().strip()
        if value not in SEVERITIES:
            raise ValueError("unsupported severity")
        return value

    @field_validator("timestamp")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        return _utc(value)


class EBPFEventBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    events: list[EBPFEvent] = Field(min_length=1, max_length=500)
