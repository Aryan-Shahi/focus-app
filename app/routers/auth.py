import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, text

from app.auth import COOKIE, MAX_AGE, hash_password, make_token, require_user, verify_password
from app.config import settings
from app.database import get_session
from app.models import User

router = APIRouter(prefix="/api/auth", tags=["auth"])

failures: dict[str, list[float]] = {}  # recent failed logins, in memory


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=200)

    @field_validator("email")
    @classmethod
    def valid_email(cls, v):
        v = v.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("enter a valid email address")
        return v


def start_login(response: Response, user: User):
    response.set_cookie(
        COOKIE, make_token(user.id), max_age=MAX_AGE, httponly=True, samesite="lax", secure=settings.cookie_secure
    )


@router.post("/register", status_code=201)
def register(data: Credentials, response: Response, session: Session = Depends(get_session)):
    if not settings.allow_registration:
        raise HTTPException(status_code=403, detail="Registration is closed")
    if session.exec(select(User).where(User.email == data.email)).first():
        raise HTTPException(status_code=409, detail="That email is already registered")
    first_user = session.exec(select(User)).first() is None
    user = User(email=data.email, password_hash=hash_password(data.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError:  # two sign-ups with one email at the same moment
        session.rollback()
        raise HTTPException(status_code=409, detail="That email is already registered")
    session.refresh(user)
    if first_user:  # the first account adopts everything created before accounts existed
        for table in ("nodes", "habits", "timer_sessions"):
            session.execute(text(f"UPDATE {table} SET user_id = :u WHERE user_id IS NULL"), {"u": user.id})
        session.commit()
    start_login(response, user)
    return {"email": user.email, "adopted_existing_data": first_user}


@router.post("/login")
def login(data: Credentials, response: Response, session: Session = Depends(get_session)):
    recent = [t for t in failures.get(data.email, []) if time.time() - t < 300]
    if recent:
        failures[data.email] = recent
    else:
        failures.pop(data.email, None)  # don't keep empty or expired entries
    if len(recent) >= 5:
        raise HTTPException(status_code=429, detail="Too many failed attempts. Wait a few minutes.")
    user = session.exec(select(User).where(User.email == data.email)).first()
    if user is None or not verify_password(data.password, user.password_hash):
        failures.setdefault(data.email, []).append(time.time())
        raise HTTPException(status_code=401, detail="Wrong email or password")
    failures.pop(data.email, None)
    start_login(response, user)
    return {"email": user.email}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(require_user)):
    return {"email": user.email}
