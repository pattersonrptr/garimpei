from configparser import ConfigParser
from pathlib import Path

from sqlalchemy.engine import make_url

from src.app.infrastructure.database_config import engine

ALEMBIC_INI = Path(__file__).resolve().parents[4] / "alembic.ini"


def test_the_api_talks_to_postgresql_through_psycopg_3():
    """psycopg2 is in maintenance; SQLAlchemy 2.1 defaults to psycopg 3."""
    assert engine.dialect.name == "postgresql"
    assert engine.dialect.driver == "psycopg"


def test_migrations_use_the_same_driver_as_the_api():
    config = ConfigParser()
    config.read(ALEMBIC_INI)
    url = make_url(config.get("alembic", "sqlalchemy.url"))
    assert url.get_backend_name() == "postgresql"
    assert url.get_driver_name() == "psycopg"
