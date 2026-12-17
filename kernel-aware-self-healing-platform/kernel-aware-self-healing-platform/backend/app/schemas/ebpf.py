from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


EVENT_TYPES = {
    "PROCESS_START", "PROCESS_EXIT", "PROCESS_EXEC", "OOM_KILL",
    "TCP_CONNECT", "TCP_CLOSE", "TCP_RETRANSMIT", "TCP_RESET",
    "SCHED_SWITCH", "PAGE_FAULT", "BLOCK_IO", "SIGNAL_SEND",
    "CPU_UTILIZATION", "CPU_MIGRATION", "RUN_QUEUE_LATENCY",
    "CPU_TIME_PER_PROCESS", "CPU_THROTTLING", "INTERRUPT", "SOFTIRQ",
    "MEMORY_ALLOCATION", "MEMORY_DEALLOCATION", "PAGE_ALLOCATION",
    "PAGE_RECLAIM", "MEMORY_PRESSURE", "SWAP_ACTIVITY", "SLAB_ALLOCATION",
    "MEMORY_MAPPING",
    "DISK_READ", "DISK_WRITE", "IO_LATENCY", "IO_ERROR", "BLOCK_REQUEST",
    "FILE_OPEN", "FILE_CLOSE", "FILE_CREATE", "FILE_DELETE", "FILE_MODIFY",
    "DIRECTORY_OPERATION", "FILE_PERMISSION_CHANGE", "FILE_ACCESS_FAILURE",
    "UDP_TRAFFIC", "PACKET_DROP", "PACKET_ERROR", "NETWORK_LATENCY",
    "BANDWIDTH", "DNS_ACTIVITY", "SOCKET_EVENT", "NETWORK_INTERFACE",
    "KERNEL_FUNCTION_CALL", "KERNEL_ERROR", "KERNEL_WARNING", "KERNEL_PANIC",
    "KERNEL_MODULE", "SYSTEM_CALL", "LOCK_CONTENTION", "KERNEL_SCHEDULING",
    "KERNEL_INTERRUPT", "KERNEL_MEMORY_ALLOCATION",
    "UNAUTHORIZED_EXECUTION", "PRIVILEGE_ESCALATION", "ROOT_ACCESS",
    "SENSITIVE_FILE_ACCESS", "PERMISSION_CHANGE", "CREDENTIAL_ACCESS",
    "SUSPICIOUS_SYSCALL", "CONTAINER_ESCAPE", "NETWORK_ANOMALY",
    "PROCESS_INJECTION",
    "CONTAINER_PROCESS", "CONTAINER_CREATE", "CONTAINER_TERMINATE",
    "CONTAINER_CPU", "CONTAINER_MEMORY", "CONTAINER_NETWORK",
    "CONTAINER_FILESYSTEM", "CGROUP_EVENT", "NAMESPACE_INFO",
    "RESOURCE_THROTTLING",
    "APPLICATION_LATENCY", "DATABASE_QUERY", "HTTP_REQUEST", "TLS_HANDSHAKE",
    "DNS_REQUEST", "SCHEDULER_LATENCY", "LOCK_WAIT", "HARDWARE_EVENT",
    "POWER_STATE", "DRIVER_OPERATION",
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
