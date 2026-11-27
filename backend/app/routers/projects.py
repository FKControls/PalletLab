"""Projects (recipes), their saved versions, import / export and generated machine files."""
from __future__ import annotations

import hashlib
import json
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..engine import Engine
from ..engine.codegen import GEN_META, safe_name
from ..engine.model import NotAProject, normalise_project
from ..models import GeneratedFile, Project, ProjectVersion, User, now
from ..security import editor, ready_user
from .engine import check_limits

router = APIRouter(prefix="/api", tags=["projects"])


def _who(u):
    return (u.name or u.email) if u else None


def summary(p: Project) -> dict:
    return {"id": p.id, "name": p.name, "recipeNo": p.recipe_no, "productCode": p.product_code, "customer": p.customer, "equip": p.equip,
            "version": p.version, "archived": p.archived, "updatedAt": p.updated_at.isoformat(), "updatedBy": _who(p.updated_by),
            "createdAt": p.created_at.isoformat(), "createdBy": _who(p.created_by)}


def detail(p: Project) -> dict:
    return {**summary(p), "project": p.data}


def _apply_meta(p: Project, data: dict):
    rec = data.get("recipe") or {}
    p.name = str(data.get("name") or "Untitled pallet")[:200]
    try:
        p.recipe_no = int(float(rec.get("no") or 1))
    except (TypeError, ValueError):
        p.recipe_no = 1
    p.product_code = str(rec.get("code") or "")[:100]
    p.customer = str(rec.get("customer") or "")[:200]
    p.equip = str(data.get("equip") or "robotN")[:20]


def _prepare(data: dict) -> dict:
    try:
        data = normalise_project(data)
    except NotAProject as ex:
        raise HTTPException(400, str(ex))
    check_limits(data)
    return data


def _get(db: Session, pid: int) -> Project:
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404, "That project doesn't exist.")
    return p


def _new_project(db: Session, data: dict, user: User, note: str) -> Project:
    p = Project(data=data, version=1, created_by_id=user.id, updated_by_id=user.id)
    _apply_meta(p, data)
    db.add(p)
    db.flush()
    db.add(ProjectVersion(project_id=p.id, version=1, data=data, note=note, created_by_id=user.id))
    db.commit()
    db.refresh(p)
    return p


@router.get("/projects")
def list_projects(q: str = "", archived: bool = False, _: User = Depends(ready_user), db: Session = Depends(get_db)):
    st = select(Project).where(Project.archived.is_(archived))
    if q.strip():
        like = f"%{q.strip().lower()}%"
        st = st.where(or_(func.lower(Project.name).like(like), func.lower(Project.product_code).like(like), func.lower(Project.customer).like(like)))
    return [summary(p) for p in db.scalars(st.order_by(Project.recipe_no, Project.name)).unique()]


class SaveIn(BaseModel):
    project: dict
    note: str = ""
    baseVersion: int | None = None


@router.post("/projects", status_code=201)
def create_project(body: SaveIn, user: User = Depends(editor), db: Session = Depends(get_db)):
    return detail(_new_project(db, _prepare(body.project), user, body.note[:500]))


@router.get("/projects/{pid}")
def get_project(pid: int, _: User = Depends(ready_user), db: Session = Depends(get_db)):
    return detail(_get(db, pid))


@router.put("/projects/{pid}")
def save_project(pid: int, body: SaveIn, user: User = Depends(editor), db: Session = Depends(get_db)):
    p = db.scalar(select(Project).where(Project.id == pid).with_for_update(of=Project))
    if not p:
        raise HTTPException(404, "That project doesn't exist.")
    if body.baseVersion is not None and body.baseVersion != p.version:
        who = _who(p.updated_by) or "someone"
        raise HTTPException(409, f"{who} saved version {p.version} of this project while you were editing version {body.baseVersion}. "
                                 "Save yours as a copy, or open the latest version.")
    data = _prepare(body.project)
    p.version += 1
    p.data = data
    _apply_meta(p, data)
    p.updated_by_id, p.updated_at = user.id, now()
    db.add(ProjectVersion(project_id=p.id, version=p.version, data=data, note=body.note[:500], created_by_id=user.id))
    db.commit()
    db.refresh(p)
    return detail(p)


@router.post("/projects/{pid}/archive")
def archive_project(pid: int, archived: bool = True, user: User = Depends(editor), db: Session = Depends(get_db)):
    p = _get(db, pid)
    p.archived = archived
    db.commit()
    return summary(p)


@router.get("/projects/{pid}/versions")
def list_versions(pid: int, _: User = Depends(ready_user), db: Session = Depends(get_db)):
    _get(db, pid)
    vs = db.scalars(select(ProjectVersion).where(ProjectVersion.project_id == pid).order_by(ProjectVersion.version.desc()))
    return [{"version": v.version, "note": v.note, "createdAt": v.created_at.isoformat(), "createdBy": _who(v.created_by)} for v in vs]


@router.get("/projects/{pid}/versions/{version}")
def get_version(pid: int, version: int, _: User = Depends(ready_user), db: Session = Depends(get_db)):
    v = db.scalar(select(ProjectVersion).where(ProjectVersion.project_id == pid, ProjectVersion.version == version))
    if not v:
        raise HTTPException(404, "That version doesn't exist.")
    return {"version": v.version, "project": v.data}


def _attachment(text: str, filename: str, media: str) -> Response:
    return Response(content=text.encode("utf-8"), media_type=media,
                    headers={"Content-Disposition": f"attachment; filename=\"{filename}\"; filename*=UTF-8''{quote(filename)}"})


@router.get("/projects/{pid}/export")
def export_project(pid: int, _: User = Depends(ready_user), db: Session = Depends(get_db)):
    p = _get(db, pid)
    return _attachment(json.dumps(p.data, indent=1, ensure_ascii=False), safe_name(p.name, 40) + ".palletlab.json", "application/json")


class ImportIn(BaseModel):
    text: str
    note: str = ""


@router.post("/projects/import", status_code=201)
def import_project(body: ImportIn, user: User = Depends(editor), db: Session = Depends(get_db)):
    if len(body.text) > 5_000_000:
        raise HTTPException(400, "That file is too big to be a PalletLab project.")
    try:
        data = json.loads(body.text)
    except ValueError:
        raise HTTPException(400, "That is not a PalletLab project file.")
    return detail(_new_project(db, _prepare(data), user, body.note[:500] or "Imported"))


# ---------------------------------------------------------------- generated machine files
def file_out(f: GeneratedFile) -> dict:
    return {"id": f.id, "projectId": f.project_id, "version": f.project_version, "target": f.target, "targetName": GEN_META.get(f.target, {}).get("name", f.target),
            "filename": f.filename, "sha256": f.sha256, "size": f.size, "blockingIssues": f.blocking_issues,
            "createdAt": f.created_at.isoformat(), "createdBy": _who(f.created_by)}


class FileIn(BaseModel):
    target: str
    version: int | None = None


@router.post("/projects/{pid}/files", status_code=201)
def generate_file(pid: int, body: FileIn, user: User = Depends(editor), db: Session = Depends(get_db)):
    """Make the machine file from a SAVED version, so the stored file always matches a stored project."""
    p = _get(db, pid)
    ver = body.version or p.version
    pv = db.scalar(select(ProjectVersion).where(ProjectVersion.project_id == pid, ProjectVersion.version == ver))
    if not pv:
        raise HTTPException(404, "That version doesn't exist.")
    e = Engine(json.loads(json.dumps(pv.data)))
    if body.target not in e.targets_for():
        raise HTTPException(400, "That file type doesn't suit this machine.")
    e.compute_candidates()
    blocking = sum(1 for i in e.analyse()["list"] if i["sev"] == "bad")
    code = e.cur_code(body.target)
    if code["error"]:
        raise HTTPException(400, code["error"])
    text = code["text"]
    f = GeneratedFile(project_id=pid, project_version_id=pv.id, project_version=ver, target=body.target, filename=code["file"], content=text,
                      sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(), size=len(text.encode("utf-8")), blocking_issues=blocking, created_by_id=user.id)
    db.add(f)
    db.commit()
    db.refresh(f)
    return file_out(f)


@router.get("/projects/{pid}/files")
def list_files(pid: int, _: User = Depends(ready_user), db: Session = Depends(get_db)):
    _get(db, pid)
    fs = db.scalars(select(GeneratedFile).where(GeneratedFile.project_id == pid).order_by(GeneratedFile.created_at.desc()))
    return [file_out(f) for f in fs]


@router.get("/files/{fid}/download")
def download_file(fid: int, _: User = Depends(ready_user), db: Session = Depends(get_db)):
    f = db.get(GeneratedFile, fid)
    if not f:
        raise HTTPException(404, "That file doesn't exist.")
    return _attachment(f.content, f.filename, "text/plain; charset=utf-8")
