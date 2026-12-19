import re
import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.connection import get_db
from models.organization_members import OrganizationMember
from models.user_rules.systems import System
from models.user_systems import UserSystem
from models.users import User
from schemas.users import MemberCreate, MemberResponse, RegisteredUser, UserLogin, UserRegistration
from services.passwords import hash_operator_key, verify_operator_key
from system_config import SYSTEM_ID
from integrations.email.email_service import send_email

router = APIRouter()
logger = logging.getLogger(__name__)


def _member_response(
    member: User,
    organization_id: int,
    system_names: list[str],
    access_key: str | None = None,
    email_sent: bool = False,
) -> dict:
    return {
        "member_id": member.user_id,
        "organization_id": organization_id,
        "name": member.operator_name,
        "email": member.email,
        "role": member.operator_role,
        "access_key": access_key,
        "systems": system_names or ["No systems allocated"],
        "email_sent": email_sent,
    }


def _send_member_invitation(
    *,
    member: User,
    organization_id: int,
    access_key: str,
    system_names: list[str],
) -> bool:
    subject = "You have been invited to KernelSentinel AI"
    assigned_systems = ", ".join(system_names) if system_names else "No systems allocated"
    body = (
        f"Hello {member.operator_name},\n\n"
        "An account has been created for you in KernelSentinel AI.\n\n"
        f"Name: {member.operator_name}\n"
        f"Email: {member.email}\n"
        f"Role: {member.operator_role}\n"
        f"Organization ID: {organization_id}\n"
        f"Assigned systems: {assigned_systems}\n"
        f"Access key: {access_key}\n\n"
        "Use your email address and access key to sign in. Keep this access key private.\n"
    )

    try:
        send_email(member.email, subject, body)
        logger.info("Member invitation sent to %s", member.email)
        return True
    except Exception:
        logger.exception("Could not send member invitation to %s", member.email)
        return False


def _generate_member_access_key() -> str:
    return f"ks_live_{secrets.token_hex(16)}"


@router.post(
    "/users",
    response_model=RegisteredUser,
    status_code=status.HTTP_201_CREATED,
)
def register_user(payload: UserRegistration, db: Session = Depends(get_db)):
    operator_name = payload.operator_name.strip()
    if not operator_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Operator name cannot be blank.",
        )

    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Enter a valid email address.",
        )

    user = User(
        operator_name=operator_name,
        operator_role="administrator",
        email=email,
        operator_key_hash=hash_operator_key(payload.operator_key),
        system_id=SYSTEM_ID,
    )
    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists.",
        ) from error

    return {
        "user_id": user.user_id,
        "operator_name": user.operator_name,
        "operator_role": user.operator_role,
        "email": user.email,
        "system_id": user.system_id,
    }


@router.get("/users")
async def get_users():
    pass


@router.get("/users/{user_id}", response_model=RegisteredUser)
def get_user_profile(user_id: int, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User was not found.")

    return {
        "user_id": user.user_id,
        "operator_name": user.operator_name,
        "operator_role": user.operator_role,
        "email": user.email,
        "system_id": user.system_id,
    }


@router.post("/users/login", response_model=RegisteredUser)
def login_user(payload: UserLogin, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_operator_key(payload.operator_key, user.operator_key_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid operator email or access key.",
        )

    return {
        "user_id": user.user_id,
        "operator_name": user.operator_name,
        "operator_role": user.operator_role,
        "email": user.email,
        "system_id": user.system_id,
    }


@router.post(
    "/users/{organization_id}/members",
    response_model=MemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_member(
    organization_id: int,
    payload: MemberCreate,
    db: Session = Depends(get_db),
):
    organization = db.get(User, organization_id)
    if organization is None:
        raise HTTPException(status_code=404, detail="Organization owner was not found.")

    name = payload.name.strip()
    email = payload.email.strip().lower()
    if not name:
        raise HTTPException(status_code=422, detail="Member name cannot be blank.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")

    selected_systems = (
        db.query(System)
        .join(UserSystem, UserSystem.system_id == System.id)
        .filter(
            UserSystem.user_id == organization_id,
            System.hostname.in_(payload.systems),
        )
        .all()
    )
    if len(selected_systems) != len(set(payload.systems)):
        raise HTTPException(
            status_code=422,
            detail="One or more selected systems do not belong to this organization.",
        )

    access_key = payload.access_key
    if not access_key or "•" in access_key:
        access_key = _generate_member_access_key()

    member = User(
        operator_name=name,
        operator_role=payload.role.strip().lower(),
        email=email,
        operator_key_hash=hash_operator_key(access_key),
        system_id=organization.system_id,
    )
    db.add(member)

    try:
        db.flush()
        db.add(OrganizationMember(organization_id=organization_id, member_id=member.user_id))
        for system in selected_systems:
            db.add(UserSystem(user_id=member.user_id, system_id=system.id))
        db.commit()
        db.refresh(member)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists.",
        ) from error

    system_names = [system.hostname for system in selected_systems]
    email_sent = _send_member_invitation(
        member=member,
        organization_id=organization_id,
        access_key=access_key,
        system_names=system_names,
    )
    return _member_response(
        member,
        organization_id,
        system_names,
        access_key,
        email_sent,
    )


@router.get("/users/{organization_id}/members", response_model=list[MemberResponse])
def get_members(organization_id: int, db: Session = Depends(get_db)):
    if db.get(User, organization_id) is None:
        raise HTTPException(status_code=404, detail="Organization owner was not found.")

    rows = (
        db.query(User, OrganizationMember)
        .join(OrganizationMember, OrganizationMember.member_id == User.user_id)
        .filter(OrganizationMember.organization_id == organization_id)
        .order_by(User.user_id)
        .all()
    )
    member_ids = [member.user_id for member, _ in rows]
    systems_by_member = {member_id: [] for member_id in member_ids}
    if member_ids:
        system_rows = (
            db.query(UserSystem.user_id, System.hostname)
            .join(System, System.id == UserSystem.system_id)
            .filter(UserSystem.user_id.in_(member_ids))
            .all()
        )
        for member_id, hostname in system_rows:
            systems_by_member[member_id].append(hostname)

    return [
        _member_response(member, organization_id, systems_by_member[member.user_id])
        for member, _ in rows
    ]
