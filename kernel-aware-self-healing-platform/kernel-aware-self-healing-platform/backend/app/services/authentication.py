import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from database.connection import get_db
from models.users import User


_SECRET = os.getenv("KAISP_AUTH_SECRET", "change-this-kaisp-auth-secret")


def create_access_token(user: User) -> str:
    payload = {
        "user_id": user.user_id,
        "role": user.operator_role,
        "exp": int(time.time()) + 60 * 60 * 12,
    }
    encoded = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(_SECRET.encode(), encoded.encode(), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    token = authorization.split(" ", 1)[1].strip()
    try:
        encoded, signature = token.split(".", 1)
        expected = hmac.new(_SECRET.encode(), encoded.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        padded = encoded + "=" * (-len(encoded) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode())
        if int(payload["exp"]) < int(time.time()):
            raise ValueError
        user = db.get(User, int(payload["user_id"]))
    except (ValueError, KeyError, TypeError, json.JSONDecodeError, UnicodeDecodeError):
        user = None

    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired authentication token.")
    return user


def require_rule_manager(user: User = Depends(get_current_user)) -> User:
    if user.operator_role.strip().lower().replace(" ", "_") not in {"administrator", "operator"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This role can only view rules.")
    return user
