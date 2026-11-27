"""Passwords, login cookies and role checks."""
from __future__ import annotations

import time

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import User

COOKIE = "palletlab_session"
ROLES = ("admin", "engineer", "viewer")
MIN_PASSWORD = 10
_ser = URLSafeTimedSerializer(settings.session_secret, salt="palletlab-session")


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8")[:72], bcrypt.gensalt(rounds=12)).decode()


def check_password(pw: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode("utf-8")[:72], h.encode())
    except ValueError:
        return False


def password_problem(pw: str) -> str | None:
    if len(pw or "") < MIN_PASSWORD:
        return f"Use at least {MIN_PASSWORD} characters."
    return None


def make_token(user: User) -> str:
    return _ser.dumps({"u": user.id, "v": user.session_version})


def set_login_cookie(resp, user: User):
    resp.set_cookie(COOKIE, make_token(user), max_age=int(settings.session_hours * 3600), httponly=True,
                    secure=settings.cookie_secure, samesite="lax", path="/")


def clear_login_cookie(resp):
    resp.delete_cookie(COOKIE, path="/")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    tok = request.cookies.get(COOKIE)
    if not tok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in.")
    try:
        data = _ser.loads(tok, max_age=int(settings.session_hours * 3600))
    except (BadSignature, SignatureExpired):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session has ended. Please log in again.")
    user = db.get(User, data.get("u"))
    if not user or not user.active or user.session_version != data.get("v"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in.")
    return user


def ready_user(user: User = Depends(current_user)) -> User:
    """A logged-in user who has set their own password."""
    if user.must_change_password:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Change your password first.")
    return user


def editor(user: User = Depends(ready_user)) -> User:
    if user.role not in ("admin", "engineer"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your account can view projects but not change them.")
    return user


def admin(user: User = Depends(ready_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only an administrator can do that.")
    return user


class LoginThrottle:
    """Slows down password guessing: after 5 failures for an email or address, wait a minute."""

    def __init__(self, limit=5, window=60):
        self.limit, self.window, self.fails = limit, window, {}

    def _recent(self, key):
        t = time.monotonic()
        self.fails[key] = [x for x in self.fails.get(key, []) if t - x < self.window]
        return self.fails[key]

    def blocked(self, *keys) -> bool:
        return any(len(self._recent(k)) >= self.limit for k in keys)

    def fail(self, *keys):
        for k in keys:
            self._recent(k).append(time.monotonic())

    def clear(self, *keys):
        for k in keys:
            self.fails.pop(k, None)


throttle = LoginThrottle()


def is_main_admin(u: User) -> bool:
    """The admin account whose password comes from the ADMIN_PASSWORD secret."""
    return u.email.lower() == settings.admin_email
