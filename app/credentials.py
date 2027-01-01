"""Per-account AI keys, encrypted at rest. The encryption key never goes into the database."""
import base64
import hashlib
import secrets
from pathlib import Path
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlmodel import Session, select

from app.ai import client as ai_client
from app.config import settings
from app.models import ApiCredential

PROVIDERS = ("nvidia", "gemini")
KEY_FILE = Path(__file__).resolve().parent.parent / ".encryption_key"


def _fernet() -> Fernet:
    secret = settings.encryption_key
    if not secret:
        if not KEY_FILE.exists():
            KEY_FILE.write_text(secrets.token_hex(32))
        secret = KEY_FILE.read_text().strip()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> Optional[str]:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        return None


def saved(session: Session) -> dict:
    """The logged-in user's rows, by provider."""
    query = select(ApiCredential).where(ApiCredential.user_id == session.info["user_id"])
    return {row.provider: row for row in session.exec(query)}


def env_key(provider: str) -> str:
    return settings.nvidia_api_key if provider == "nvidia" else settings.gemini_api_key


def user_key(session: Session, provider: str) -> Optional[str]:
    """The user's own saved key, or None to use the .env key."""
    row = saved(session).get(provider)
    if row is None or not row.encrypted_key:
        return None
    key = decrypt(row.encrypted_key)
    if key is None:
        raise ai_client.AIError(503, "Your saved key cannot be decrypted. Enter it again in Settings.")
    return key
