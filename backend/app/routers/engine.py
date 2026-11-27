"""The thin client's back end: every calculation and edit runs here."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..engine import Engine
from ..engine.actions import ActionError
from ..engine.derive import derive, meta
from ..engine.model import default_project
from ..models import LibraryItem, User
from ..security import ready_user

router = APIRouter(prefix="/api", tags=["engine"])
INCLUDE = {"sim", "msim", "code"}
LIMITS = {"patterns": 60, "boxes": 600, "layers": 200, "zones": 8, "cups": 150}


def check_limits(P: dict):
    if not isinstance(P, dict) or not isinstance(P.get("patterns"), list) or not isinstance(P.get("layers"), list):
        raise HTTPException(400, "That is not a PalletLab project.")
    for k in ("box", "pallet", "pad", "gripper", "cell"):
        if not isinstance(P.get(k), dict):
            raise HTTPException(400, f"The project has no {k} settings.")
    if len(P["patterns"]) > LIMITS["patterns"] or len(P["layers"]) > LIMITS["layers"]:
        raise HTTPException(400, "The project has too many patterns or layers.")
    if any(len(p.get("boxes") or []) > LIMITS["boxes"] for p in P["patterns"]):
        raise HTTPException(400, "A pattern has too many cases.")
    zs = P["gripper"].get("zones") or []
    if len(zs) > LIMITS["zones"] or any(len(z.get("cups") or []) > LIMITS["cups"] for z in zs if isinstance(z, dict)):
        raise HTTPException(400, "The gripper has too many zones or cups.")
    B, PL = P["box"], P["pallet"]
    try:
        small = min(float(B["L"]), float(B["W"]))
        big = max(float(PL["L"]), float(PL["W"])) + 2 * max(0.0, float(PL.get("oh") or 0))
        if small <= 0 or big / small > 40:
            raise HTTPException(400, "The case is too small for this pallet (more than 40 to a row).")
    except (TypeError, ValueError, KeyError):
        raise HTTPException(400, "Case and pallet sizes must be numbers.")


class NewIn(BaseModel):
    ui: dict = Field(default_factory=dict)
    include: list[str] = Field(default_factory=list)


class EvalIn(NewIn):
    project: dict


class ActionIn(EvalIn):
    action: str
    args: dict[str, Any] = Field(default_factory=dict)


def _respond(e: Engine, include):
    inc = set(include) & INCLUDE
    return {"project": e.P, "ui": e.ui, "messages": e.messages, "derived": derive(e, inc)}


@router.get("/meta")
def get_meta(_: User = Depends(ready_user)):
    return meta()


@router.post("/engine/new")
def new_project(body: NewIn, _: User = Depends(ready_user)):
    e = Engine(default_project(), body.ui)
    e.act("new_project")
    e.messages.clear()
    return _respond(e, body.include)


@router.post("/engine/evaluate")
def evaluate(body: EvalIn, _: User = Depends(ready_user)):
    check_limits(body.project)
    try:
        e = Engine(body.project, body.ui)
        return _respond(e, body.include)
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError) as ex:
        raise HTTPException(400, f"The project could not be worked out: {ex}")


@router.post("/engine/action")
def action(body: ActionIn, _: User = Depends(ready_user), db: Session = Depends(get_db)):
    check_limits(body.project)
    args = dict(body.args)
    if body.action == "lib_apply":
        it = db.get(LibraryItem, str(args.get("id", "")))
        if not it or it.kind != args.get("kind"):
            raise HTTPException(404, "That saved item no longer exists.")
        args = {"kind": it.kind, "item": {"id": it.id, "name": it.name, **it.data}}
    try:
        e = Engine(body.project, body.ui)
        e.act(body.action, args)
        check_limits(e.P)
        return _respond(e, body.include)
    except ActionError as ex:
        raise HTTPException(400, str(ex))
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError) as ex:
        raise HTTPException(400, f"That change could not be made: {ex}")
