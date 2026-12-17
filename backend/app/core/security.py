"""JWT authentication and password hashing."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import ExpiredSignatureError, JWTError, jwt

from .config import get_settings


def _pw_bytes(password: str) -> bytes:
    """Encode password to UTF-8 and enforce bcrypt's 72-byte input limit safely."""
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(_pw_bytes(password), salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    if not plain or not hashed:
        return False
    try:
        return bcrypt.checkpw(_pw_bytes(plain), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(subject: str, expires_minutes: Optional[int] = None) -> str:
    s = get_settings()
    ttl = expires_minutes if expires_minutes is not None else s.jwt_access_ttl_minutes
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "exp": now + timedelta(minutes=ttl),
        "iat": now,
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_token_status(token: str) -> tuple[Optional[str], Optional[str]]:
    """Decode a JWT and return (username, error_reason)."""
    s = get_settings()
    try:
        payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
        sub = payload.get("sub")
        if not sub:
            return None, "Invalid token"
        return str(sub), None
    except ExpiredSignatureError:
        return None, "Token expired"
    except JWTError:
        return None, "Invalid token"


def decode_token(token: str) -> Optional[str]:
    username, _ = decode_token_status(token)
    return username
