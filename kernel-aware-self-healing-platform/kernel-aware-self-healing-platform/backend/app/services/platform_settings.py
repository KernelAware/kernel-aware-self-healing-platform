"""Stored platform settings and the rules that apply them."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from models.platform_settings import AuditLog, PlatformSetting
from models.users import User
from schemas.platform_settings import SECTIONS, HealingSettings, NotificationSettings

_SCRIPT_ACTIONS = {"run-command", "run-automation", "run-script", "send-notification"}
_SEVERITY_RANK = {"info": 0, "low": 0, "medium": 1, "warning": 1, "high": 2, "critical": 3}


def load_section(db: Session, section: str):
    row = db.get(PlatformSetting, section)
    return SECTIONS[section].model_validate(row.data if row else {})


def save_section(db: Session, section: str, value, user: User):
    """Store a section and record who changed what. Saving no change records nothing."""
    before = load_section(db, section).model_dump(mode="json")
    after = value.model_dump(mode="json")
    if before == after:
        return value

    row = db.get(PlatformSetting, section)
    if row is None:
        db.add(PlatformSetting(section=section, data=after))
    else:
        row.data = after
    changes = {key: {"from": before[key], "to": after[key]} for key in after if before[key] != after[key]}
    db.add(AuditLog(
        user_id=user.user_id,
        user_name=user.operator_name,
        action="settings_updated",
        subject=section,
        detail=changes,
    ))
    db.commit()
    return value


def effective_healing_action(action: str, category: str) -> str:
    """The action the Healing Engine will really perform.

    This mirrors execute_action() in healing-engine/engine/healing_engine.py:
    for a process incident, everything except scripts and notifications runs
    the kill-process playbook, whatever the action is called.
    """
    name = str(action).lower()
    if name in _SCRIPT_ACTIONS:
        return name
    if category == "process":
        return "kill-process"
    return name.strip().replace("_", "-")


def healing_block_reason(settings: HealingSettings, action: str) -> str | None:
    if not settings.enabled:
        return "Self-healing is turned off in System Settings."
    if action not in settings.allowed_actions:
        return f"The action '{action}' is not allowed in System Settings."
    return None


def healing_subject(action_payload: dict, action: str) -> str:
    return f"system {action_payload['system_id']} / {action_payload['target']} / {action}"[:400]


def cooldown_remaining(db: Session, settings: HealingSettings, subject: str, now: datetime | None = None) -> int:
    """Seconds until this action may run again on this target."""
    if settings.cooldown_minutes == 0:
        return 0
    last = (
        db.query(AuditLog.created_at)
        .filter(AuditLog.action == "healing_requested", AuditLog.subject == subject)
        .order_by(AuditLog.created_at.desc())
        .limit(1)
        .scalar()
    )
    if last is None:
        return 0
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    ready_at = last + timedelta(minutes=settings.cooldown_minutes)
    return max(0, int((ready_at - (now or datetime.now(timezone.utc))).total_seconds()))


def record_healing_request(db: Session, subject: str, incident_id: str) -> None:
    db.add(AuditLog(action="healing_requested", subject=subject, detail={"incident_id": incident_id}))
    db.commit()


def notification_block_reason(
    settings: NotificationSettings,
    severity: str | None,
    now: datetime | None = None,
) -> str | None:
    """Why an external notification must not be sent now, or None to send it."""
    now = now or datetime.now(timezone.utc)
    if not settings.enabled:
        return "notifications are turned off"

    # An unknown severity counts as critical, so it is never silently dropped.
    rank = _SEVERITY_RANK.get(str(severity or "").strip().lower(), 3)
    if settings.min_severity != "all" and rank < _SEVERITY_RANK[settings.min_severity]:
        return f"severity is below {settings.min_severity}"

    for window in settings.maintenance_windows:
        if window.starts_at <= now < window.ends_at:
            return f"maintenance window '{window.name}' is active"

    quiet = settings.quiet_hours
    if quiet.enabled and not (quiet.allow_critical and rank == 3):
        local = now.astimezone(ZoneInfo(quiet.timezone)).time()
        if quiet.start < quiet.end:
            active = quiet.start <= local < quiet.end
        else:  # Runs past midnight.
            active = local >= quiet.start or local < quiet.end
        if active:
            return "quiet hours are active"
    return None
