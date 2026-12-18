import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.connection import get_db
from models.users import User
from schemas.users import RegisteredUser, UserLogin, UserRegistration
from services.passwords import hash_operator_key, verify_operator_key
from system_config import SYSTEM_ID

router = APIRouter()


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
