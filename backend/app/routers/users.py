"""User administration (admin only)."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import User
from ..security import ROLES, admin, hash_password, is_main_admin, password_problem
from .auth import user_out

router = APIRouter(prefix="/api/users", tags=["users"])
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@router.get("")
def list_users(_: User = Depends(admin), db: Session = Depends(get_db)):
    return [user_out(u) for u in db.scalars(select(User).order_by(User.email))]


class UserIn(BaseModel):
    email: str
    name: str = ""
    role: str = "engineer"
    password: str


@router.post("", status_code=201)
def create_user(body: UserIn, _: User = Depends(admin), db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if not EMAIL.match(email):
        raise HTTPException(400, "Enter a valid email address.")
    if body.role not in ROLES:
        raise HTTPException(400, "Unknown role.")
    prob = password_problem(body.password)
    if prob:
        raise HTTPException(400, prob)
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(409, "There is already an account with that email.")
    u = User(email=email, name=body.name.strip(), role=body.role, password_hash=hash_password(body.password), must_change_password=True)
    db.add(u)
    db.commit()
    return user_out(u)


class UserPatch(BaseModel):
    name: str | None = None
    role: str | None = None
    active: bool | None = None


def _protect_admin(u: User, me: User, db: Session, role=None, active=None):
    """Keep at least one active admin, and never lock out the configured admin account."""
    losing = (role is not None and role != "admin") or active is False
    if u.role == "admin" and losing:
        if u.email == settings.admin_email:
            raise HTTPException(400, "The main admin account can't be demoted or disabled.")
        others = db.scalar(select(func.count()).select_from(User).where(User.role == "admin", User.active.is_(True), User.id != u.id))
        if not others:
            raise HTTPException(400, "Keep at least one active admin.")


@router.patch("/{uid}")
def update_user(uid: int, body: UserPatch, me: User = Depends(admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "No such user.")
    if body.role is not None and body.role not in ROLES:
        raise HTTPException(400, "Unknown role.")
    _protect_admin(u, me, db, body.role, body.active)
    if body.name is not None:
        u.name = body.name.strip()
    if body.role is not None:
        u.role = body.role
    if body.active is not None:
        if u.active and not body.active:
            u.session_version += 1
        u.active = body.active
    db.commit()
    return user_out(u)


class ResetIn(BaseModel):
    password: str


@router.post("/{uid}/password")
def reset_password(uid: int, body: ResetIn, _: User = Depends(admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "No such user.")
    if is_main_admin(u):
        raise HTTPException(400, "The main admin password is set by the ADMIN_PASSWORD secret, not here.")
    prob = password_problem(body.password)
    if prob:
        raise HTTPException(400, prob)
    u.password_hash = hash_password(body.password)
    u.must_change_password = True
    u.session_version += 1
    db.commit()
    return user_out(u)
