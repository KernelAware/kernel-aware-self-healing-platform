
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from services.user_rule_service import (
    get_user_rules,
    user_rules_service,
    update_user_rule,
    delete_user_rule,
)
from services.authentication import require_rule_manager
from models.users import User


router = APIRouter()
logger = logging.getLogger(__name__)


def _get_rules_or_503(
    *,
    system_id: int | None = None,
    rule_id: int | None = None,
):
    try:
        return get_user_rules(
            system_id=system_id,
            rule_id=rule_id,
        )

    except SQLAlchemyError as error:
        endpoint = (
            "/get_user_rule"
            if rule_id is not None
            else "/get_user_rules"
        )

        logger.error(
            "Database error serving %s (system_id=%s, rule_id=%s): %s",
            endpoint,
            system_id,
            rule_id,
            error,
        )

        raise HTTPException(
            status_code=503,
            detail="database unavailable",
        ) from error


@router.get("/system_metrics")
def get_metrics():
    return {"incidents": "[]"}


@router.post("/user_rules")
def put_incidents(data: dict[str, Any], _: User = Depends(require_rule_manager)):
    return user_rules_service(data)


@router.get("/get_user_rules")
def get_user_rules_api(system_id: int):
    return _get_rules_or_503(system_id=system_id)


@router.get("/get_user_rule")
def get_rule_by_id_api(rule_id: int):
    return _get_rules_or_503(rule_id=rule_id)


@router.patch("/user_rules/{rule_id}")
def update_rule_api(rule_id: int, data: dict[str, Any], _: User = Depends(require_rule_manager)):
    result = update_user_rule(rule_id, data)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Rule not found",
        )

    return result


@router.delete("/user_rules/{rule_id}")
def delete_rule_api(rule_id: int, _: User = Depends(require_rule_manager)):
    result = delete_user_rule(rule_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Rule not found",
        )

    return result
