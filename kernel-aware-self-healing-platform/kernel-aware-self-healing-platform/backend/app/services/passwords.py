import base64
import hashlib
import secrets


_PBKDF2_ITERATIONS = 600_000


def hash_operator_key(operator_key: str) -> str:
    salt = secrets.token_bytes(16)
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        operator_key.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
    )
    salt_text = base64.urlsafe_b64encode(salt).decode("ascii")
    key_text = base64.urlsafe_b64encode(derived_key).decode("ascii")
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt_text}${key_text}"
