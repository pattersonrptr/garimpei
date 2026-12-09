"""The one-time copy of the stores' run state from Redis to the backend
(Phase 6, slice 6f-2b): run once on each machine when the scrapers switch to
the backend, so a pause still running is not lost (posture rule 9). Goes away
once every machine has switched."""

import json
from datetime import date

from src.collectors.copy_run_states import copy_run_states
from src.collectors.ports import StoreRunState
from src.tests.collectors.fakes import InMemoryRunLog


class DictRedis:
    def __init__(self, values):
        self.values = dict(values)

    def get(self, key):
        return self.values.get(key)

    def scan_iter(self, match):
        prefix = match.rstrip("*")
        return [k for k in self.values if k.startswith(prefix)]


def redis_with(**states):
    return DictRedis(
        {f"collectors:run_state:{name}": json.dumps(s) for name, s in states.items()}
    )


EV_PAUSED = {
    "last_run": "2026-12-09",
    "last_blocked": "2026-12-09",
    "paused_until": "2026-12-16",
    "failed_on": None,
    "failed_attempts": 0,
}
VILA_DONE = {
    "last_run": "2026-12-09",
    "last_blocked": None,
    "paused_until": None,
    "failed_on": None,
    "failed_attempts": 0,
}


class RunLogRefusing(InMemoryRunLog):
    """The backend does not know these stores."""

    def __init__(self, *names):
        super().__init__()
        self.unknown = set(names)

    def save(self, store_name, state):
        if store_name in self.unknown:
            raise RuntimeError("404")
        super().save(store_name, state)


def test_copies_each_stores_state_to_the_backend():
    backend = InMemoryRunLog()

    result = copy_run_states(
        redis_with(estante_virtual=EV_PAUSED, livraria_da_vila=VILA_DONE), backend
    )

    assert backend.get("estante_virtual") == StoreRunState(
        last_run=date(2026, 12, 9),
        last_blocked=date(2026, 12, 9),
        paused_until=date(2026, 12, 16),
    )
    assert backend.get("livraria_da_vila") == StoreRunState(last_run=date(2026, 12, 9))
    assert result == {"estante_virtual": "copied", "livraria_da_vila": "copied"}


def test_keeps_a_state_the_backend_already_has():
    newer = StoreRunState(last_run=date(2026, 12, 10), last_offer_count=12)
    backend = InMemoryRunLog({"estante_virtual": newer})

    result = copy_run_states(redis_with(estante_virtual=EV_PAUSED), backend)

    assert backend.get("estante_virtual") == newer
    assert result == {"estante_virtual": "kept"}


def test_a_store_the_backend_refuses_does_not_stop_the_others():
    backend = RunLogRefusing("traca")

    result = copy_run_states(
        redis_with(traca=VILA_DONE, estante_virtual=EV_PAUSED), backend
    )

    assert result["traca"].startswith("failed")
    assert result["estante_virtual"] == "copied"


def test_leaves_redis_as_it_was():
    redis = redis_with(estante_virtual=EV_PAUSED)
    before = dict(redis.values)

    copy_run_states(redis, InMemoryRunLog())

    assert redis.values == before
