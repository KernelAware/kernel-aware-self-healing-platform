from datetime import time
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

HealingAction = Literal[
    "restart-service",
    "start-service",
    "stop-service",
    "kill-process",
    "run-script",
    "run-command",
    "run-automation",
    "send-notification",
]
HEALING_ACTIONS: tuple[str, ...] = HealingAction.__args__


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


# The defaults keep the platform behaving as it did before settings existed.
class HealingSettings(_Section):
    enabled: bool = True
    allowed_actions: list[HealingAction] = Field(default_factory=lambda: list(HEALING_ACTIONS))
    cooldown_minutes: int = Field(default=0, ge=0, le=1440)


class QuietHours(_Section):
    enabled: bool = False
    start: time = time(22, 0)
    end: time = time(7, 0)
    timezone: str = "UTC"
    allow_critical: bool = True

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except Exception as error:
            raise ValueError("Unknown timezone") from error
        return value

    @model_validator(mode="after")
    def different_times(self):
        if self.enabled and self.start == self.end:
            raise ValueError("Quiet hours must start and end at different times")
        return self


class MaintenanceWindow(_Section):
    name: str = Field(min_length=1, max_length=100)
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def ends_after_start(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("A maintenance window must end after it starts")
        return self


class NotificationSettings(_Section):
    enabled: bool = True
    min_severity: Literal["all", "warning", "high", "critical"] = "all"
    quiet_hours: QuietHours = Field(default_factory=QuietHours)
    maintenance_windows: list[MaintenanceWindow] = Field(default_factory=list, max_length=20)


class UsageLimit(_Section):
    warning: int = Field(ge=1, le=99)
    critical: int = Field(ge=2, le=100)

    @model_validator(mode="after")
    def ordered(self):
        if self.warning >= self.critical:
            raise ValueError("The warning level must be below the critical level")
        return self


class DisplaySettings(_Section):
    cpu: UsageLimit = Field(default_factory=lambda: UsageLimit(warning=70, critical=85))
    memory: UsageLimit = Field(default_factory=lambda: UsageLimit(warning=85, critical=92))
    disk: UsageLimit = Field(default_factory=lambda: UsageLimit(warning=80, critical=95))


SECTIONS: dict[str, type[_Section]] = {
    "healing": HealingSettings,
    "notifications": NotificationSettings,
    "display": DisplaySettings,
}
