"""Passwords, login cookies and the `require_user` dependency (standard library only)."""
import hashlib
import hmac
import os
import secrets
import time
from pathlib import Path
from typing import Optional

from fastapi import Depends, HTTPException, Request
from sqlmodel import Session

from app.config import settings
from app.database import get_session
from app.models import User

COOKIE = "session"
MAX_AGE = 30 * 24 * 3600  # stay logged in for 30 days


def _secret() -> bytes:
    if settings.secret_key:
        return settings.secret_key.encode()
    path = Path(__file__).resolve().parent.parent / ".secret_key"  # created once, not committed
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip().encode()


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
        check = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(check.hex(), digest)
    except Exception:
        return False


def make_token(user_id: int) -> str:
    payload = f"{user_id}.{int(time.time()) + MAX_AGE}"
    return payload + "." + hmac.new(_secret(), payload.encode(), "sha256").hexdigest()


def read_token(token: str) -> Optional[int]:
    payload, _, signature = token.rpartition(".")
    expected = hmac.new(_secret(), payload.encode(), "sha256").hexdigest()
    if not payload or not hmac.compare_digest(signature, expected):
        return None
    user_id, _, expires = payload.partition(".")
    if not user_id.isdigit() or not expires.isdigit() or int(expires) < time.time():
        return None
    return int(user_id)


def require_user(request: Request, session: Session = Depends(get_session)) -> User:
    """Used on every data route. Also tells the session whose data to show."""
    user_id = read_token(request.cookies.get(COOKIE, ""))
    user = session.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(status_code=401, detail="Not logged in")
    session.info["user_id"] = user.id
    return user
