"""Регистрация и вход (FR-1)"""

import hashlib
import hmac
import os
import re
import secrets

from fastapi import APIRouter, Cookie, Depends, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import events
from .db import get_db
from .errors import ApiError
from .models import User, UserSession

router = APIRouter(tags=["auth"])

COOKIE_NAME = "km_session"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0") == "1"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    _, salt_hex, digest_hex = stored.split("$")
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
    return hmac.compare_digest(digest.hex(), digest_hex)


def current_user(km_session: str | None = Cookie(default=None), db: Session = Depends(get_db)) -> User:
    if km_session:
        session = db.get(UserSession, km_session)
        if session:
            user = db.get(User, session.user_id)
            if user:
                return user
    raise ApiError(401, "UNAUTHORIZED", "Войдите в систему")


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise ApiError(403, "FORBIDDEN", "Нет доступа к этим данным")
    return user


class Credentials(BaseModel):
    email: str
    password: str


def _start_session(db: Session, user: User, response: Response) -> None:
    token = secrets.token_hex(32)
    db.add(UserSession(token=token, user_id=user.id))
    response.set_cookie(
        COOKIE_NAME, token, httponly=True, samesite="lax", secure=COOKIE_SECURE, max_age=60 * 60 * 24 * 30
    )


def _user_out(user: User) -> dict:
    return {"id": user.id, "email": user.email, "role": user.role}


@router.post("/auth/register", status_code=201)
def register(body: Credentials, response: Response, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise ApiError(400, "VALIDATION_ERROR", "Введите корректный email", [{"field": "email", "issue": "format"}])
    if len(body.password) < 6:
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Пароль должен быть не короче 6 символов",
            [{"field": "password", "issue": "minLength 6"}],
        )
    if db.scalar(select(User).where(User.email == email)):
        raise ApiError(409, "EMAIL_TAKEN", "Пользователь с таким email уже зарегистрирован")
    user = User(email=email, password_hash=hash_password(body.password), role="student")
    db.add(user)
    db.flush()
    events.log(db, user.id, "registered")
    _start_session(db, user, response)
    db.commit()
    return _user_out(user)


@router.post("/auth/login")
def login(body: Credentials, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise ApiError(401, "INVALID_CREDENTIALS", "Неверный email или пароль")
    _start_session(db, user, response)
    db.commit()
    return _user_out(user)


@router.post("/auth/logout", status_code=204)
def logout(response: Response, km_session: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    if km_session:
        session = db.get(UserSession, km_session)
        if session:
            db.delete(session)
            db.commit()
    response.delete_cookie(COOKIE_NAME)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return _user_out(user)
