import os
from collections.abc import Mapping
from configparser import ConfigParser

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker


def get_db_url_from_alembic_ini():
    config = ConfigParser()
    dirname = os.path.dirname(__file__)
    alembic_ini_path = os.path.join(dirname, "../../..", "alembic.ini")
    config.read(alembic_ini_path)
    return config.get("alembic", "sqlalchemy.url")


def database_url(environ: Mapping[str, str] = os.environ) -> str:
    """DATABASE_URL when set; otherwise alembic.ini's local default."""
    return environ.get("DATABASE_URL", "").strip() or get_db_url_from_alembic_ini()


db_url = database_url()

engine = create_engine(db_url)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
