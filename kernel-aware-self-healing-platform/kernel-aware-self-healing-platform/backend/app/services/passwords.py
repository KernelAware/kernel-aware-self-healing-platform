import base64
import hashlib
import secrets
import hmac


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


def verify_operator_key(operator_key: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations_text, salt_text, key_text = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        derived_key = hashlib.pbkdf2_hmac(
            "sha256",
            operator_key.encode("utf-8"),
            base64.urlsafe_b64decode(salt_text.encode("ascii")),
            int(iterations_text),
        )
        expected_key = base64.urlsafe_b64decode(key_text.encode("ascii"))
        return hmac.compare_digest(derived_key, expected_key)
    except (TypeError, ValueError, IndexError):
        return False
