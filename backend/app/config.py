"""Settings, read from environment variables (Replit Secrets in dev, the service environment in production)."""
from __future__ import annotations

import logging
import os
import secrets
from pathlib import Path

log = logging.getLogger("palletlab")

BASE_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = BASE_DIR / "frontend"


def _db_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        path = BASE_DIR / "palletlab-dev.sqlite3"
        log.warning("DATABASE_URL is not set: using a local SQLite file (%s). Set DATABASE_URL to use PostgreSQL.", path.name)
        return f"sqlite:///{path}"
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Settings:
    def __init__(self):
        self.database_url = _db_url()
        secret = os.environ.get("SESSION_SECRET", "").strip()
        if not secret:
            log.warning("SESSION_SECRET is not set: using a temporary one, so everyone is logged out when the server restarts.")
            secret = secrets.token_urlsafe(48)
        self.session_secret = secret
        self.admin_email = os.environ.get("ADMIN_EMAIL", "controls@fibreking.com").strip().lower()
        self.admin_password = os.environ.get("ADMIN_PASSWORD", "")
        # Send the login cookie over HTTPS only. Replit serves HTTPS; set COOKIE_SECURE=0 for a plain-HTTP server.
        self.cookie_secure = os.environ.get("COOKIE_SECURE", "1" if os.environ.get("REPL_ID") else "0") not in ("0", "false", "no", "")
        self.session_hours = float(os.environ.get("SESSION_HOURS", "12"))


settings = Settings()
