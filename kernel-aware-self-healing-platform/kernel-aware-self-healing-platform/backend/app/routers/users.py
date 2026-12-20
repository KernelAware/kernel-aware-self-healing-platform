import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.connection import get_db
from models.organization_members import OrganizationMember
from models.password_reset import PasswordResetChallenge
from models.user_rules.systems import System
from models.user_systems import UserSystem
from models.users import User
from schemas.users import (
    MemberCreate,
    MemberResponse,
    MemberUpdate,
    PasswordResetComplete,
    PasswordResetRequest,
    PasswordResetVerify,
    RegisteredUser,
    UserLogin,
    UserProfileUpdate,
    UserRegistration,
)
from services.passwords import hash_operator_key, verify_operator_key
from services.authentication import create_access_token, get_current_user
from integrations.email.email_service import send_email

router = APIRouter()
logger = logging.getLogger(__name__)

_RESET_CODE_LIFETIME = timedelta(minutes=10)
_RESET_REQUEST_COOLDOWN = timedelta(seconds=60)
_RESET_TOKEN_LIFETIME = timedelta(minutes=10)
_MAX_RESET_CODE_ATTEMPTS = 5


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _invalid_reset_code() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="The verification code is invalid or has expired.",
    )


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
        "access_token": create_access_token(user),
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
    }


@router.patch("/users/{user_id}", response_model=RegisteredUser)
def update_user_profile(
    user_id: int,
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only update your own profile.")

    operator_name = payload.operator_name.strip()
    email = payload.email.strip().lower()
    if not operator_name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Name cannot be blank.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Enter a valid email address.")

    duplicate = db.query(User).filter(User.email == email, User.user_id != user_id).first()
    if duplicate is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A user with this email address already exists.")

    current_user.operator_name = operator_name
    current_user.email = email
    try:
        db.commit()
        db.refresh(current_user)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A user with this email address already exists.") from error

    return {
        "user_id": current_user.user_id,
        "operator_name": current_user.operator_name,
        "operator_role": current_user.operator_role,
        "email": current_user.email,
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
        "access_token": create_access_token(user),
    }


@router.post("/users/password-reset/request")
def request_password_reset(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    response = {
        "message": "If an account exists for that email, a verification code has been sent."
    }
    if user is None:
        return response

    now = _utc_now()
    challenge = db.get(PasswordResetChallenge, user.user_id)
    if (
        challenge is not None
        and now - _as_utc(challenge.requested_at) < _RESET_REQUEST_COOLDOWN
    ):
        return response

    code = f"{secrets.randbelow(1_000_000):06d}"
    if challenge is None:
        challenge = PasswordResetChallenge(
            user_id=user.user_id,
            code_hash=hash_operator_key(code),
            reset_token_hash=None,
            expires_at=now + _RESET_CODE_LIFETIME,
            requested_at=now,
            attempts=0,
        )
        db.add(challenge)
    else:
        challenge.code_hash = hash_operator_key(code)
        challenge.reset_token_hash = None
        challenge.expires_at = now + _RESET_CODE_LIFETIME
        challenge.requested_at = now
        challenge.attempts = 0
    db.commit()

    subject = "Your KernelSentinel password reset code"
    body = (
        f"Your password reset verification code is {code}.\n\n"
        "This code expires in 10 minutes and can only be used once. "
        "If you did not request a password reset, you can ignore this email."
    )
    try:
        send_email(user.email, subject, body)
    except Exception as error:
        logger.exception("Could not send password reset code to %s", user.email)
        db.delete(challenge)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="We could not send the verification email. Please try again later.",
        ) from error

    return response


@router.post("/users/password-reset/verify")
def verify_password_reset_code(
    payload: PasswordResetVerify,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    challenge = (
        db.get(PasswordResetChallenge, user.user_id) if user is not None else None
    )
    now = _utc_now()
    if (
        challenge is None
        or challenge.code_hash is None
        or _as_utc(challenge.expires_at) <= now
    ):
        raise _invalid_reset_code()

    if not verify_operator_key(payload.code, challenge.code_hash):
        challenge.attempts += 1
        if challenge.attempts >= _MAX_RESET_CODE_ATTEMPTS:
            challenge.code_hash = None
            challenge.reset_token_hash = None
            challenge.expires_at = now
        db.commit()
        raise _invalid_reset_code()

    reset_token = secrets.token_urlsafe(32)
    challenge.code_hash = None
    challenge.reset_token_hash = hashlib.sha256(reset_token.encode("utf-8")).hexdigest()
    challenge.expires_at = now + _RESET_TOKEN_LIFETIME
    db.commit()
    return {"reset_token": reset_token}


@router.post("/users/password-reset/complete")
def complete_password_reset(
    payload: PasswordResetComplete,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    challenge = (
        db.get(PasswordResetChallenge, user.user_id) if user is not None else None
    )
    token_hash = hashlib.sha256(payload.reset_token.encode("utf-8")).hexdigest()
    if (
        user is None
        or challenge is None
        or challenge.reset_token_hash is None
        or _as_utc(challenge.expires_at) <= _utc_now()
        or not hmac.compare_digest(challenge.reset_token_hash, token_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The password reset session is invalid or has expired.",
        )

    user.operator_key_hash = hash_operator_key(payload.new_password)
    db.delete(challenge)
    db.commit()
    return {"message": "Your password has been updated."}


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


@router.patch(
    "/users/{organization_id}/members/{member_id}",
    response_model=MemberResponse,
)
def update_member(
    organization_id: int,
    member_id: int,
    payload: MemberUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.user_id != organization_id or current_user.operator_role.strip().lower().replace(" ", "_") != "administrator":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the administrator can update members.")
    if db.get(User, organization_id) is None:
        raise HTTPException(status_code=404, detail="Organization owner was not found.")

    member_link = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.member_id == member_id,
        )
        .first()
    )
    member = db.get(User, member_id)
    if member_link is None or member is None:
        raise HTTPException(status_code=404, detail="Member was not found.")

    name = payload.name.strip()
    email = payload.email.strip().lower()
    if not name:
        raise HTTPException(status_code=422, detail="Member name cannot be blank.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")

    duplicate = db.query(User).filter(User.email == email, User.user_id != member_id).first()
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="A user with this email address already exists.")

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
        raise HTTPException(status_code=422, detail="One or more selected systems do not belong to this organization.")

    member.operator_name = name
    member.email = email
    member.operator_role = payload.role.strip().lower()
    if payload.access_key and "•" not in payload.access_key and not payload.access_key.startswith("Access key stored"):
        member.operator_key_hash = hash_operator_key(payload.access_key)

    db.query(UserSystem).filter(UserSystem.user_id == member_id).delete(synchronize_session=False)
    for system in selected_systems:
        db.add(UserSystem(user_id=member_id, system_id=system.id))

    try:
        db.commit()
        db.refresh(member)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update this member.") from error

    return _member_response(member, organization_id, [system.hostname for system in selected_systems])
