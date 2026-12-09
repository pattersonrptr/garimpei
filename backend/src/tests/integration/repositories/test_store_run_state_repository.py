"""StoreRunStateRepository against a real database (SQLite in memory, foreign
keys on): each store's collection state (Phase 6, slice 6f-2a)."""

from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.app.infrastructure.database_config import Base
from src.app.stores.entities import Store, StoreRunState
from src.app.stores.persistence.repositories import (
    StoreRepository,
    StoreRunStateRepository,
)

BLOCKED_TWICE = StoreRunState(
    last_run=date(2026, 12, 8),
    last_blocked=date(2026, 12, 8),
    paused_until=date(2026, 12, 15),
    failed_on=date(2026, 12, 7),
    failed_attempts=2,
    last_offer_count=0,
    last_error="HTTP 403 on the search page",
)


@pytest.fixture
def test_db():
    from src.app.catalog.persistence.models import Product  # noqa: F401

    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def store_id(test_db) -> int:
    store = StoreRepository(test_db).create(
        Store(name="livraria_da_vila", base_url="https://vila.example.com")
    )
    return store.id


def test_a_store_that_never_ran_has_no_saved_state(test_db, store_id):
    assert StoreRunStateRepository(test_db).get(store_id) is None


def test_a_saved_state_is_read_back(test_db, store_id):
    StoreRunStateRepository(test_db).save(store_id, BLOCKED_TWICE)

    assert StoreRunStateRepository(test_db).get(store_id) == BLOCKED_TWICE


def test_saving_again_replaces_the_state(test_db, store_id):
    states = StoreRunStateRepository(test_db)
    states.save(store_id, BLOCKED_TWICE)
    collected = StoreRunState(last_run=date(2026, 12, 9), last_offer_count=42)

    states.save(store_id, collected)

    assert StoreRunStateRepository(test_db).get(store_id) == collected


def test_deleting_a_store_deletes_its_state(test_db, store_id):
    StoreRunStateRepository(test_db).save(store_id, BLOCKED_TWICE)

    assert StoreRepository(test_db).delete(store_id) is True

    assert StoreRunStateRepository(test_db).get(store_id) is None
