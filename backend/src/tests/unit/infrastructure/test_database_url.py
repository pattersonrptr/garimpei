"""The database address comes from DATABASE_URL (as in .env.example and the
compose file); alembic.ini only holds the local default."""

import os
import subprocess
import sys
from pathlib import Path

from src.app.infrastructure.database_config import database_url

BACKEND = Path(__file__).resolve().parents[4]
LOCAL_DEFAULT = "postgresql+psycopg://user:password@db:5432/price_monitor"


def test_the_api_uses_database_url_when_it_is_set():
    url = "postgresql+psycopg://garimpei:secret@rds.example:5432/garimpei"
    assert database_url({"DATABASE_URL": url}) == url


def test_without_database_url_the_local_default_is_used():
    assert database_url({}) == LOCAL_DEFAULT


def test_an_empty_database_url_counts_as_not_set():
    assert database_url({"DATABASE_URL": "  "}) == LOCAL_DEFAULT


def test_migrations_use_database_url_too(tmp_path):
    """With DATABASE_URL on a SQLite file, Alembic connects there instead of
    the local PostgreSQL default (which is not reachable from here)."""
    db_file = tmp_path / "migrations.db"
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "current"],
        cwd=BACKEND,
        env={**os.environ, "DATABASE_URL": f"sqlite:///{db_file.as_posix()}"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert db_file.exists()
