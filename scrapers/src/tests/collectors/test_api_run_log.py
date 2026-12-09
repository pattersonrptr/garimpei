"""The run log over the backend API (Phase 6, slice 6f-2b, decision 16): each
store's run state is read from and replaced at
/source-websites/name/{name}/run-state instead of Redis."""

from datetime import date

import pytest

from src.collectors.api_sink import ApiStoreRunLog
from src.collectors.ports import StoreRunState

BLOCKED_TWICE = StoreRunState(
    last_run=date(2026, 12, 8),
    last_blocked=date(2026, 12, 8),
    paused_until=date(2026, 12, 15),
    failed_on=date(2026, 12, 7),
    failed_attempts=2,
    last_offer_count=0,
    last_error="HTTP 403 on the search page",
)

BLOCKED_TWICE_JSON = {
    "last_run": "2026-12-08",
    "last_blocked": "2026-12-08",
    "paused_until": "2026-12-15",
    "failed_on": "2026-12-07",
    "failed_attempts": 2,
    "last_offer_count": 0,
    "last_error": "HTTP 403 on the search page",
}

BLANK_JSON = {
    "last_run": None,
    "last_blocked": None,
    "paused_until": None,
    "failed_on": None,
    "failed_attempts": 0,
    "last_offer_count": None,
    "last_error": None,
}


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code, self._body, self.text = status, body or {}, str(body)

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class RunStateSession:
    """The backend's run-state endpoint for one store, answering with the
    given status; GET returns the attributes last PUT (blank at first)."""

    def __init__(self, attributes=None, status=200):
        self.headers, self.status = {}, status
        self.attributes = dict(attributes or BLANK_JSON)
        self.gets, self.puts = [], []

    def get(self, url, timeout):
        self.gets.append(url)
        return FakeResponse(self.status, self._resource())

    def put(self, url, json, timeout):
        self.puts.append((url, json))
        if self.status == 200:
            self.attributes = json["data"]["attributes"]
        return FakeResponse(self.status, self._resource())

    def _resource(self):
        return {
            "data": {
                "type": "store_run_states",
                "id": "estante_virtual",
                "attributes": self.attributes,
            }
        }


URL = "http://api/source-websites/name/estante_virtual/run-state"


def run_log(session):
    return ApiStoreRunLog("http://api/", lambda: "t1", session=session)


def test_a_store_that_never_ran_has_a_blank_state():
    session = RunStateSession()

    assert run_log(session).get("estante_virtual") == StoreRunState()
    assert session.gets == [URL]


def test_reads_the_state_the_backend_keeps():
    session = RunStateSession(BLOCKED_TWICE_JSON)

    assert run_log(session).get("estante_virtual") == BLOCKED_TWICE


def test_saving_replaces_the_state_with_a_jsonapi_put():
    session = RunStateSession()

    run_log(session).save("estante_virtual", BLOCKED_TWICE)

    assert session.puts == [
        (
            URL,
            {"data": {"type": "store_run_states", "attributes": BLOCKED_TWICE_JSON}},
        )
    ]


def test_a_saved_state_comes_back_the_same():
    log = run_log(RunStateSession())

    log.save("estante_virtual", BLOCKED_TWICE)

    assert log.get("estante_virtual") == BLOCKED_TWICE


def test_a_state_the_backend_cannot_give_raises():
    with pytest.raises(Exception, match="503"):
        run_log(RunStateSession(status=503)).get("estante_virtual")


def test_a_state_the_backend_refuses_raises():
    with pytest.raises(Exception, match="422"):
        run_log(RunStateSession(status=422)).save("estante_virtual", BLOCKED_TWICE)
