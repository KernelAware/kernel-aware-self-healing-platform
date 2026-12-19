from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.connection import get_db
from models.user_rules.systems import System
from models.user_systems import UserSystem
from models.users import User
from schemas.systems import SystemCreate, SystemResponse

router = APIRouter(prefix="/systems", tags=["systems"])


def _system_response(system: System, user_id: int) -> dict:
    return {
        "id": system.id,
        "user_id": user_id,
        "hostname": system.hostname,
        "ip_address": system.ip_address,
        "os_name": system.os_name,
        "os_version": system.os_version,
        "architecture": system.architecture,
        "environment": system.environment,
        "status": system.status,
    }


@router.post("", response_model=SystemResponse, status_code=status.HTTP_201_CREATED)
def create_system(payload: SystemCreate, db: Session = Depends(get_db)):
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User was not found.")

    system = System(
        hostname=payload.hostname.strip(),
        ip_address=payload.ip_address,
        os_name=payload.os_name,
        os_version=payload.os_version,
        architecture=payload.architecture,
        environment=payload.environment,
        status=payload.status.lower(),
    )
    db.add(system)

    try:
        db.flush()
        db.add(UserSystem(user_id=payload.user_id, system_id=system.id))
        db.commit()
        db.refresh(system)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This system is already assigned to the user.",
        ) from error

    return _system_response(system, payload.user_id)


@router.get("/by-user/{user_id}", response_model=list[SystemResponse])
def get_user_systems(user_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(System, UserSystem.user_id)
        .join(UserSystem, UserSystem.system_id == System.id)
        .filter(UserSystem.user_id == user_id)
        .order_by(System.id)
        .all()
    )
    return [_system_response(system, linked_user_id) for system, linked_user_id in rows]
