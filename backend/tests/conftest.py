import os

import pytest

# Tests use their own database: TEST_DATABASE_URL (PostgreSQL) or a throwaway SQLite file.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:////tmp/palletlab-test.sqlite3")
os.environ["SESSION_SECRET"] = "test-secret-not-for-production"
os.environ["ADMIN_EMAIL"] = "admin@example.com"
os.environ["ADMIN_PASSWORD"] = "first-admin-pass"
os.environ["COOKIE_SECURE"] = "0"


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from app.db import Base, engine
    from app.main import app

    with engine.begin() as con:
        if engine.dialect.name == "postgresql":
            con.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
        else:
            Base.metadata.drop_all(con)
            con.execute(text("DROP TABLE IF EXISTS alembic_version"))
    with TestClient(app, headers={"X-PalletLab": "1"}) as c:
        yield c
