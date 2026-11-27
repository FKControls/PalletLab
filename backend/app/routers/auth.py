from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, now
from ..config import settings
from ..security import (check_password, is_main_admin, clear_login_cookie, current_user, hash_password, password_problem, set_login_cookie,
                        throttle)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def user_out(u: User) -> dict:
    return {"id": u.id, "mainAdmin": is_main_admin(u), "email": u.email, "name": u.name, "role": u.role, "active": u.active, "mustChangePassword": u.must_change_password,
            "createdAt": u.created_at.isoformat() if u.created_at else None, "lastLoginAt": u.last_login_at.isoformat() if u.last_login_at else None}


class LoginIn(BaseModel):
    email: str
    password: str


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    ip = request.client.host if request.client else "?"
    if throttle.blocked("e:" + email, "i:" + ip):
        raise HTTPException(429, "Too many attempts. Wait a minute and try again.")
    u = db.scalar(select(User).where(func.lower(User.email) == email))
    if u and is_main_admin(u):
        # The main admin logs in with the ADMIN_PASSWORD secret only.
        ok = bool(settings.admin_password) and secrets.compare_digest(body.password.encode(), settings.admin_password.encode())
    else:
        ok = bool(u) and u.active and check_password(body.password, u.password_hash)
    if not ok:
        throttle.fail("e:" + email, "i:" + ip)
        raise HTTPException(401, "That email and password don't match an active account.")
    throttle.clear("e:" + email)
    u.last_login_at = now()
    db.commit()
    set_login_cookie(response, u)
    return user_out(u)


@router.post("/logout")
def logout(response: Response):
    clear_login_cookie(response)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


class PasswordIn(BaseModel):
    current: str
    new: str


@router.post("/password")
def change_password(body: PasswordIn, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if is_main_admin(user):
        raise HTTPException(400, "The main admin password is set by the ADMIN_PASSWORD secret. Change the secret and restart to change it.")
    if not check_password(body.current, user.password_hash):
        raise HTTPException(400, "Your current password is wrong.")
    prob = password_problem(body.new)
    if prob:
        raise HTTPException(400, prob)
    if body.new == body.current:
        raise HTTPException(400, "Choose a password you haven't used here.")
    user.password_hash = hash_password(body.new)
    user.must_change_password = False
    user.session_version += 1  # logs out other sessions
    db.commit()
    set_login_cookie(response, user)
    return user_out(user)
