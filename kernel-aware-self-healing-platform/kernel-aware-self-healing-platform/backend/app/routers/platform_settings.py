import logging
import os
from typing import Any

import redis
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from database.connection import get_db
from database.redis_connection import redis_client
from integrations.email.email_service import send_email
from models.platform_settings import AuditLog
from models.users import User
from schemas.platform_settings import SECTIONS
from services.authentication import get_current_user
from services.ebpf_events import MAX_EVENTS_BY_TYPE, RETENTION_SECONDS
from services.platform_health import check_platform
from services.platform_settings import load_section, save_section

router = APIRouter(prefix="/settings", tags=["settings"])
logger = logging.getLogger(__name__)


def _role(user: User) -> str:
    return user.operator_role.strip().lower().replace(" ", "_")


def require_administrator(user: User = Depends(get_current_user)) -> User:
    if _role(user) != "administrator":
        raise HTTPException(status_code=403, detail="Only administrators can change settings.")
    return user


def require_operator(user: User = Depends(get_current_user)) -> User:
    if _role(user) not in {"administrator", "operator"}:
        raise HTTPException(status_code=403, detail="This role cannot view the audit log.")
    return user


@router.get("")
def get_settings(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {section: load_section(db, section) for section in SECTIONS}


@router.put("/{section}")
def update_settings(
    section: str,
    payload: dict[str, Any] = Body(...),
    user: User = Depends(require_administrator),
    db: Session = Depends(get_db),
):
    model = SECTIONS.get(section)
    if model is None:
        raise HTTPException(status_code=404, detail="Unknown settings section.")
    try:
        value = model.model_validate(payload)
    except ValidationError as error:
        raise RequestValidationError(jsonable_encoder(error.errors(include_context=False, include_url=False))) from error
    return save_section(db, section, value, user)


@router.get("/health")
def platform_health(_: User = Depends(get_current_user)):
    return check_platform()


@router.get("/storage")
def storage(_: User = Depends(get_current_user)):
    """Retention is set by environment variables, so it is reported but not editable."""
    try:
        used = redis_client.info("memory")["used_memory"]
    except redis.RedisError:
        used = None
    return {
        "retention_days": round(RETENTION_SECONDS / 86400, 2),
        "min_events_per_type": min(MAX_EVENTS_BY_TYPE.values()),
        "max_events_per_type": max(MAX_EVENTS_BY_TYPE.values()),
        "redis_used_bytes": used,
    }


@router.get("/email")
def email_status(_: User = Depends(require_administrator)):
    sender = os.getenv("SMTP_FROM") or os.getenv("SMTP_USERNAME")
    configured = all(os.getenv(name) for name in ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD"))
    return {"configured": configured, "host": os.getenv("SMTP_HOST"), "sender": sender}


@router.post("/email/test")
def send_test_email(user: User = Depends(require_administrator)):
    """Only to the caller's own address, so this cannot be used to mail others."""
    try:
        send_email(
            user.email,
            "KernelSentinel test email",
            "Email notifications from KernelSentinel are working.",
        )
    except Exception as error:
        logger.exception("Test email failed")
        raise HTTPException(
            status_code=502,
            detail="The test email could not be sent. Check the SMTP settings and the backend log.",
        ) from error
    return {"sent_to": user.email}


@router.get("/audit")
def audit_log(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_operator),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    return [
        {
            "id": row.id,
            "created_at": row.created_at,
            "user_name": row.user_name,
            "action": row.action,
            "subject": row.subject,
            "detail": row.detail,
        }
        for row in rows
    ]
