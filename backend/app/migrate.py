"""Bring the database schema up to date at start-up (Alembic migrations in backend/migrations)."""
from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

from .config import settings

HERE = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    cfg = Config(str(HERE / "alembic.ini"))
    cfg.set_main_option("script_location", str(HERE / "migrations"))
    cfg.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
    return cfg


def upgrade():
    command.upgrade(alembic_config(), "head")
