"""Each store's collection state (Phase 6, slice 6f-2a, decision 16): what the
daily collection remembers about a store between runs, kept by the backend
and read and written by the scrapers through the API. In-memory fakes for the
ports.
"""

from datetime import date

import pytest

from src.app.stores.entities import Store, StoreRunState
from src.app.stores.ports import (
    StoreRepositoryInterface,
    StoreRunStateRepositoryInterface,
)
from src.app.stores.use_cases import (
    GetStoreRunStateUseCase,
    SaveStoreRunStateUseCase,
    StoreNotFoundError,
)

VILA = Store(id=1, name="livraria_da_vila", base_url="https://vila.example.com")
MARTINS = Store(id=2, name="martins_fontes", base_url="https://martins.example.com")

BLOCKED_TWICE = StoreRunState(
    last_run=date(2026, 12, 8),
    last_blocked=date(2026, 12, 8),
    paused_until=date(2026, 12, 15),
    failed_on=date(2026, 12, 7),
    failed_attempts=2,
    last_offer_count=0,
    last_error="HTTP 403 on the search page",
)


class FakeStores(StoreRepositoryInterface):
    def __init__(self, *stores: Store):
        self.rows = {s.id: s for s in stores}

    def create(self, source_website):
        raise NotImplementedError

    def get_by_id(self, source_website_id):
        return self.rows.get(source_website_id)

    def get_by_name(self, name):
        return next((s for s in self.rows.values() if s.name == name), None)

    def get_all(self, limit=10, offset=0, sort_by=None, sort_order=None):
        raise NotImplementedError

    def update(self, source_website_id, source_website):
        raise NotImplementedError

    def delete(self, source_website_id):
        raise NotImplementedError

    def count(self, active_only=False):
        raise NotImplementedError


class FakeRunStates(StoreRunStateRepositoryInterface):
    def __init__(self):
        self.rows: dict[int, StoreRunState] = {}

    def get(self, store_id: int) -> StoreRunState | None:
        return self.rows.get(store_id)

    def save(self, store_id: int, state: StoreRunState) -> None:
        self.rows[store_id] = state


def _use_cases():
    stores, states = FakeStores(VILA, MARTINS), FakeRunStates()
    return (
        GetStoreRunStateUseCase(stores, states),
        SaveStoreRunStateUseCase(stores, states),
    )


class TestGetRunState:
    def test_a_store_that_never_ran_has_a_blank_state(self):
        get, _ = _use_cases()

        state = get.execute("livraria_da_vila")

        assert state == StoreRunState()
        assert state.last_run is None
        assert state.failed_attempts == 0
        assert state.last_offer_count is None
        assert state.last_error is None

    def test_an_unknown_store_is_not_found(self):
        get, _ = _use_cases()

        with pytest.raises(StoreNotFoundError):
            get.execute("traca")


class TestSaveRunState:
    def test_a_saved_state_is_read_back(self):
        get, save = _use_cases()

        save.execute("livraria_da_vila", BLOCKED_TWICE)

        assert get.execute("livraria_da_vila") == BLOCKED_TWICE

    def test_saving_replaces_the_whole_state(self):
        get, save = _use_cases()
        save.execute("livraria_da_vila", BLOCKED_TWICE)
        collected = StoreRunState(last_run=date(2026, 12, 9), last_offer_count=42)

        save.execute("livraria_da_vila", collected)

        state = get.execute("livraria_da_vila")
        assert state == collected
        assert state.paused_until is None
        assert state.last_error is None

    def test_each_store_keeps_its_own_state(self):
        get, save = _use_cases()

        save.execute("livraria_da_vila", BLOCKED_TWICE)

        assert get.execute("martins_fontes") == StoreRunState()

    def test_saving_for_an_unknown_store_is_not_found(self):
        _, save = _use_cases()

        with pytest.raises(StoreNotFoundError):
            save.execute("traca", BLOCKED_TWICE)
