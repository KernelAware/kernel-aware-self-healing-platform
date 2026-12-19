import re
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
APP_DIR = BACKEND_ROOT / "app"
for path in (BACKEND_ROOT.parent, APP_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from database.connection import Base
from models.password_reset import PasswordResetChallenge
from models.users import User
from routers import users
from schemas.users import (
    PasswordResetComplete,
    PasswordResetRequest,
    PasswordResetVerify,
    UserRegistration,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def _create_user(db_session):
    return users.register_user(
        UserRegistration(
            operator_name="Alex Morgan",
            email="operator@example.com",
            operator_key="original-password",
        ),
        db_session,
    )


def test_password_reset_emails_code_and_persists_hashed_password(
    db_session, monkeypatch
):
    registered_user = _create_user(db_session)
    sent_emails = []
    monkeypatch.setattr(
        users,
        "send_email",
        lambda recipient, subject, body: sent_emails.append(
            (recipient, subject, body)
        ),
    )

    users.request_password_reset(
        PasswordResetRequest(email="OPERATOR@example.com"),
        db_session,
    )

    recipient, subject, body = sent_emails[0]
    code = re.search(r"code is (\d{6})", body).group(1)
    challenge = db_session.get(PasswordResetChallenge, registered_user["user_id"])
    assert recipient == "operator@example.com"
    assert "password reset" in subject.lower()
    assert challenge.code_hash != code

    verification = users.verify_password_reset_code(
        PasswordResetVerify(email="operator@example.com", code=code),
        db_session,
    )
    users.complete_password_reset(
        PasswordResetComplete(
            email="operator@example.com",
            reset_token=verification["reset_token"],
            new_password="new-password-123",
        ),
        db_session,
    )

    db_session.expire_all()
    user = db_session.get(User, registered_user["user_id"])
    assert user.operator_key_hash != "new-password-123"
    assert users.verify_operator_key("new-password-123", user.operator_key_hash)
    assert not users.verify_operator_key("original-password", user.operator_key_hash)
    assert db_session.get(PasswordResetChallenge, registered_user["user_id"]) is None


def test_password_reset_rejects_reused_code_and_reset_token(db_session, monkeypatch):
    _create_user(db_session)
    sent_emails = []
    monkeypatch.setattr(
        users,
        "send_email",
        lambda recipient, subject, body: sent_emails.append(body),
    )
    users.request_password_reset(
        PasswordResetRequest(email="operator@example.com"),
        db_session,
    )
    code = re.search(r"code is (\d{6})", sent_emails[0]).group(1)
    verification = users.verify_password_reset_code(
        PasswordResetVerify(email="operator@example.com", code=code),
        db_session,
    )

    with pytest.raises(HTTPException) as reused_code:
        users.verify_password_reset_code(
            PasswordResetVerify(email="operator@example.com", code=code),
            db_session,
        )
    assert reused_code.value.status_code == 400

    users.complete_password_reset(
        PasswordResetComplete(
            email="operator@example.com",
            reset_token=verification["reset_token"],
            new_password="new-password-123",
        ),
        db_session,
    )
    with pytest.raises(HTTPException) as reused_token:
        users.complete_password_reset(
            PasswordResetComplete(
                email="operator@example.com",
                reset_token=verification["reset_token"],
                new_password="another-password-123",
            ),
            db_session,
        )
    assert reused_token.value.status_code == 400


def test_password_reset_locks_challenge_after_five_invalid_codes(
    db_session, monkeypatch
):
    registered_user = _create_user(db_session)
    sent_emails = []
    monkeypatch.setattr(
        users,
        "send_email",
        lambda recipient, subject, body: sent_emails.append(body),
    )
    users.request_password_reset(
        PasswordResetRequest(email="operator@example.com"),
        db_session,
    )
    valid_code = re.search(r"code is (\d{6})", sent_emails[0]).group(1)
    bad_code = "000000" if valid_code != "000000" else "000001"

    for _ in range(5):
        with pytest.raises(HTTPException) as invalid_code_error:
            users.verify_password_reset_code(
                PasswordResetVerify(email="operator@example.com", code=bad_code),
                db_session,
            )
        assert invalid_code_error.value.status_code == 400

    challenge = db_session.get(PasswordResetChallenge, registered_user["user_id"])
    assert challenge.code_hash is None
