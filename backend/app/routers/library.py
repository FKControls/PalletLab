"""Saved cases, pallets, layer pads, grippers and machine configs."""
from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..engine.model import DEF_LIB, LIB_KINDS, LIBF, pick
from ..models import LibraryItem, User, now
from ..security import editor, ready_user

router = APIRouter(prefix="/api/library", tags=["library"])


def item_out(it: LibraryItem) -> dict:
    return {"id": it.id, "kind": it.kind, **it.data, "name": it.name}


def seed_library(db: Session):
    if db.scalar(select(LibraryItem).limit(1)):
        return
    for kind, items in DEF_LIB.items():
        for it in items:
            data = pick(it, LIBF[kind])
            db.add(LibraryItem(id=it["id"], kind=kind, name=it["name"], data=data))
    db.commit()


@router.get("")
def list_library(_: User = Depends(ready_user), db: Session = Depends(get_db)):
    out = {k: [] for k in LIB_KINDS}
    for it in db.scalars(select(LibraryItem).order_by(LibraryItem.kind, LibraryItem.created_at, LibraryItem.name)):
        out.setdefault(it.kind, []).append(item_out(it))
    return out


class ItemIn(BaseModel):
    kind: str
    item: dict


def _clean(kind: str, item: dict) -> tuple[str, dict]:
    if kind not in LIBF:
        raise HTTPException(400, "Unknown library kind.")
    data = pick(item, LIBF[kind])
    name = str(data.pop("name", "") or "").strip()[:200]
    if not name:
        raise HTTPException(400, "Give the saved item a name.")
    return name, data


@router.post("", status_code=201)
def create_item(body: ItemIn, user: User = Depends(editor), db: Session = Depends(get_db)):
    name, data = _clean(body.kind, body.item)
    taken = {n for (n,) in db.execute(select(LibraryItem.name).where(LibraryItem.kind == body.kind))}
    if name in taken:
        name += " (copy)"
    it = LibraryItem(id=body.kind[0] + secrets.token_hex(6), kind=body.kind, name=name, data=data, created_by_id=user.id, updated_by_id=user.id)
    db.add(it)
    db.commit()
    return item_out(it)


@router.put("/{item_id}")
def update_item(item_id: str, body: ItemIn, user: User = Depends(editor), db: Session = Depends(get_db)):
    it = db.get(LibraryItem, item_id)
    if not it or it.kind != body.kind:
        raise HTTPException(404, "That saved item no longer exists.")
    it.name, it.data = _clean(body.kind, body.item)
    it.updated_by_id, it.updated_at = user.id, now()
    db.commit()
    return item_out(it)


@router.delete("/{item_id}")
def delete_item(item_id: str, _: User = Depends(editor), db: Session = Depends(get_db)):
    it = db.get(LibraryItem, item_id)
    if not it:
        raise HTTPException(404, "That saved item no longer exists.")
    db.delete(it)
    db.commit()
    return {"ok": True}
