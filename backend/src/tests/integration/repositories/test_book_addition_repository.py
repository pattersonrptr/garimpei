"""BookAdditionRepository: who added which book and when (Phase 6, slice 6e-1).

Uses SQLite in-memory, like the other repository tests.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import src.app  # noqa: F401 - loads every model for create_all
from src.app.catalog.persistence.repositories import BookAdditionRepository
from src.app.infrastructure.database_config import Base

USER, OTHER_USER = 1, 2
BOOK, OTHER_BOOK = 10, 11
MORNING = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
NOON = datetime(2026, 12, 2, 15, 0, tzinfo=UTC)
EVENING = datetime(2026, 12, 2, 21, 0, tzinfo=UTC)


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def test_counts_a_users_additions_since_a_moment(db):
    repo = BookAdditionRepository(db)
    repo.record(USER, BOOK, MORNING)
    repo.record(USER, OTHER_BOOK, EVENING)
    repo.record(OTHER_USER, BOOK, EVENING)

    assert repo.count_by_user_since(USER, NOON) == 1
    assert repo.count_by_user_since(USER, MORNING) == 2


def test_counts_everyones_additions_since_a_moment(db):
    repo = BookAdditionRepository(db)
    repo.record(USER, BOOK, MORNING)
    repo.record(USER, OTHER_BOOK, EVENING)
    repo.record(OTHER_USER, BOOK, EVENING)

    assert repo.count_since(NOON) == 2
    assert repo.count_since(MORNING) == 3
