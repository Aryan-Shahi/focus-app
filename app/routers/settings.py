import openai
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, SecretStr
from sqlmodel import Session
from typing import Literal, Optional

from app import credentials
from app.ai import client as ai_client
from app.ai.models import GEMINI_MODELS, MODELS
from app.config import settings
from app.database import get_session
from app.models import ApiCredential

router = APIRouter(prefix="/api/settings", tags=["settings"])
Provider = Literal["nvidia", "gemini"]


class CredentialIn(BaseModel):
    api_key: Optional[SecretStr] = None  # omitted = keep the saved key
    model: Optional[str] = None
    is_default: Optional[bool] = None


def describe(provider: str, row: Optional[ApiCredential]) -> dict:
    """Safe to send to the browser: never contains a full key."""
    key = credentials.decrypt(row.encrypted_key) if row and row.encrypted_key else None
    if row and row.encrypted_key:
        source, masked = ("saved", "••••" + key[-4:]) if key else ("unreadable", "")
    elif credentials.env_key(provider):
        source, masked = "env", "set on the server"
    else:
        source, masked = "none", ""
    catalog = MODELS if provider == "nvidia" else GEMINI_MODELS
    return {
        "provider": provider, "source": source, "masked": masked,
        "model": row.model if row else "", "is_default": bool(row and row.is_default),
        "models": [m["id"] for m in catalog],
    }


@router.get("")
def read_settings(session: Session = Depends(get_session)):
    rows = credentials.saved(session)
    return [describe(p, rows.get(p)) for p in credentials.PROVIDERS]


@router.put("/{provider}")
def save(provider: Provider, data: CredentialIn, session: Session = Depends(get_session)):
    rows = credentials.saved(session)
    row = rows.get(provider) or ApiCredential(user_id=session.info["user_id"], provider=provider)
    if data.api_key is not None:
        key = data.api_key.get_secret_value().strip()
        # checked here so a rejected key is never echoed back in an error
        if not (8 <= len(key) <= 500) or not key.isascii() or any(c.isspace() for c in key):
            raise HTTPException(status_code=400, detail="That does not look like an API key")
        row.encrypted_key = credentials.encrypt(key)
    if data.model is not None:
        model = data.model.strip()
        if len(model) > 200 or (model and ai_client.is_gemini(model) != (provider == "gemini")):
            raise HTTPException(status_code=400, detail="That model does not belong to this provider")
        row.model = model
    if data.is_default is not None:
        if data.is_default:
            for other in rows.values():
                other.is_default = False
                session.add(other)
        row.is_default = data.is_default
    session.add(row)
    session.commit()
    return describe(provider, row)


@router.delete("/{provider}")
def remove_key(provider: Provider, session: Session = Depends(get_session)):
    """Removes the saved key only; the model preference and any .env key remain."""
    row = credentials.saved(session).get(provider)
    if row:
        row.encrypted_key = None
        session.add(row)
        session.commit()
    return describe(provider, row)


@router.post("/{provider}/test")
def test_connection(provider: Provider, session: Session = Depends(get_session)):
    """Sends a one-token request, which uses a tiny amount of your quota."""
    row = credentials.saved(session).get(provider)
    model = (row.model if row else "") or (
        settings.default_ai_model if provider == "nvidia" else GEMINI_MODELS[0]["id"])
    try:
        key = credentials.user_key(session, provider)
        get = ai_client.get_client if provider == "nvidia" else ai_client.get_gemini_client
        client = get(key) if key else get()
        client.chat.completions.create(model=model, messages=[{"role": "user", "content": "Hi"}], max_tokens=1)
    except ai_client.AIError as exc:
        return {"ok": False, "message": exc.message}
    except openai.RateLimitError:
        return {"ok": False, "message": "Rate limit or quota reached."}
    except openai.OpenAIError as exc:
        status = getattr(exc, "status_code", None)
        return {"ok": False, "message": f"Failed{f' (HTTP {status})' if status else ''}. Check the key and model."}
    return {"ok": True, "message": f"Connected using {model}."}
