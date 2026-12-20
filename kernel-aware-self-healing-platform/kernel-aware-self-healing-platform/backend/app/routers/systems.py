from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.connection import get_db
from models.user_rules.systems import System
from models.user_systems import UserSystem
from models.users import User
from schemas.systems import SystemCreate, SystemResponse, SystemUpdate
from services.authentication import get_current_user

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


@router.patch("/{system_id}", response_model=SystemResponse)
def update_system(
    system_id: int,
    payload: SystemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.operator_role.strip().lower().replace(" ", "_") != "administrator":
        raise HTTPException(status_code=403, detail="Only administrators can edit systems.")
    row = (
        db.query(System, UserSystem.user_id)
        .join(UserSystem, UserSystem.system_id == System.id)
        .filter(System.id == system_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="System was not found.")

    system, user_id = row
    system.hostname = payload.hostname.strip()
    system.ip_address = payload.ip_address
    system.os_name = payload.os_name
    system.os_version = payload.os_version
    system.architecture = payload.architecture
    system.environment = payload.environment
    system.status = payload.status.lower()
    try:
        db.commit()
        db.refresh(system)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update this system.") from error

    return _system_response(system, user_id)


@router.delete("/{system_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_system(
    system_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.operator_role.strip().lower().replace(" ", "_") != "administrator":
        raise HTTPException(status_code=403, detail="Only administrators can remove systems.")
    system = db.get(System, system_id)
    if system is None:
        raise HTTPException(status_code=404, detail="System was not found.")
    db.query(UserSystem).filter(UserSystem.system_id == system_id).delete(synchronize_session=False)
    db.delete(system)
    db.commit()
