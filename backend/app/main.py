"""PalletLab web server: serves the browser app and the API."""
from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from .config import FRONTEND_DIR, settings
from .db import SessionLocal
from .migrate import upgrade
from .models import User
from .routers import auth, engine, library, projects, users
from .routers.library import seed_library
from .security import check_password, hash_password

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("palletlab")



@asynccontextmanager
async def lifespan(_app):
    upgrade()
    ensure_admin()
    with SessionLocal() as db:
        seed_library(db)
    yield


app = FastAPI(title="PalletLab", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None, lifespan=lifespan)


@app.middleware("http")
async def csrf_and_headers(request: Request, call_next):
    # The API only accepts changes from the PalletLab page itself: browsers will not add this
    # header to a request that another site makes on a logged-in user's behalf.
    if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("x-palletlab") != "1":
            return JSONResponse({"detail": "Missing request header."}, status_code=403)
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if request.url.path.startswith("/api/"):
        resp.headers.setdefault("Cache-Control", "no-store")
    return resp


for r in (auth.router, users.router, engine.router, library.router, projects.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"ok": True}


def ensure_admin():
    """The main admin account always uses ADMIN_PASSWORD. Its password changes only when the secret changes."""
    with SessionLocal() as db:
        email = settings.admin_email
        pw = settings.admin_password
        u = db.scalar(select(User).where(func.lower(User.email) == email))
        if not pw:
            log.error("ADMIN_PASSWORD is not set. The admin account %s can't log in until it is.", email)
            pw = None
        if not u:
            u = User(email=email, name="Administrator", role="admin", password_hash=hash_password(pw or secrets.token_urlsafe(32)))
            db.add(u)
            log.info("Created the admin account %s", email)
        elif pw and not check_password(pw, u.password_hash):
            u.password_hash = hash_password(pw)
            u.session_version += 1  # the secret changed: log the admin out everywhere
            log.info("Admin password updated from ADMIN_PASSWORD")
        u.role, u.active, u.must_change_password = "admin", True, False
        db.commit()




@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="static")
