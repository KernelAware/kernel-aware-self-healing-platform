import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
APP_DIR = BACKEND_ROOT / "app"
for path in (PROJECT_ROOT, APP_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from database.connection import Base
from models.users import User
from routers.users import register_user
from schemas.users import UserRegistration


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_registration_persists_user_without_exposing_operator_key(db_session):
    response = register_user(
        UserRegistration(
            operator_name="  Alex Morgan  ",
            email="  OPERATOR@example.com  ",
            operator_key="secure-key-123",
        ),
        db_session,
    )

    user = db_session.query(User).one()
    assert user.user_id == response["user_id"]
    assert user.operator_name == "Alex Morgan"
    assert user.operator_role == "administrator"
    assert user.email == "operator@example.com"
    assert "system_id" not in User.__table__.columns
    assert user.operator_key_hash.startswith("pbkdf2_sha256$")
    assert "system_id" not in response
    assert "operator_key_hash" not in response
    assert "operator_key" not in response


def test_registration_rejects_duplicate_email(db_session):
    payload = UserRegistration(
        operator_name="Alex Morgan",
        email="operator@example.com",
        operator_key="secure-key-123",
    )
    register_user(payload, db_session)

    with pytest.raises(HTTPException) as error:
        register_user(payload, db_session)

    assert error.value.status_code == 409
