"""The collectors' side of the backend API: offers go to POST /offers
(architecture rule 5: collectors never write to the database) and the list of
books to check comes from GET /offers/collection-queue; each store's run
state lives in the backend too (GET/PUT .../run-state)."""

from collections.abc import Callable
from dataclasses import asdict, fields
from datetime import date

import requests

from src.collectors.offers import CollectedOffer
from src.collectors.ports import (
    CollectionQueue,
    FinishedLookups,
    OfferSink,
    StoreDirectory,
    StoreRunLog,
    StoreRunState,
)

JSONAPI = "application/vnd.api+json"


def login(base_url: str, username: str, password: str, timeout: float = 10) -> str:
    """A staff access token for the collector's service account."""
    response = requests.post(
        f"{base_url}/auth/login",
        data={"username": username, "password": password, "grant_type": "password"},
        timeout=timeout,
    )
    response.raise_for_status()
    body = response.json()
    token = body.get("data", {}).get("attributes", {}).get("access_token") or body.get(
        "access_token"
    )
    if not token:
        raise RuntimeError("login answered without an access token")
    return token


class _BackendApi:
    """An authenticated session to the backend. Access tokens expire (30 min by
    default) and a run over many books is longer than that, so a 401 logs in
    again once and repeats the request."""

    def __init__(
        self,
        base_url: str,
        authenticate: Callable[[], str],
        session: requests.Session | None = None,
        timeout: float = 30,
    ):
        self.base_url = base_url.rstrip("/")
        self.authenticate = authenticate
        self.session = session or requests.Session()
        self.session.headers["Content-Type"] = JSONAPI
        self.timeout = timeout
        self._use_token(authenticate())

    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        send = getattr(self.session, method)
        response = send(url, timeout=self.timeout, **kwargs)
        if response.status_code == 401:
            self._use_token(self.authenticate())
            response = send(url, timeout=self.timeout, **kwargs)
        return response

    def _use_token(self, token: str) -> None:
        self.session.headers["Authorization"] = f"Bearer {token}"


class ApiOfferSink(_BackendApi, OfferSink):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._store_ids: dict[str, int] = {}

    def send(self, store_name: str, offer: CollectedOffer) -> None:
        attributes = {
            "isbn": offer.isbn,
            "source_website_id": self._store_id(store_name),
            "url": offer.url,
            "price": offer.price,
            "condition": offer.condition,
            "is_available": offer.is_available,
            "city": offer.city,
            "state": offer.state,
        }
        response = self._request(
            "post",
            f"{self.base_url}/offers/",
            json={"data": {"type": "offers", "attributes": attributes}},
        )
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"POST /offers {response.status_code}: {response.text[:200]}"
            )

    def _store_id(self, store_name: str) -> int:
        if store_name not in self._store_ids:
            response = self._request(
                "get", f"{self.base_url}/source-websites/name/{store_name}"
            )
            response.raise_for_status()
            self._store_ids[store_name] = int(response.json()["data"]["id"])
        return self._store_ids[store_name]


class ApiStoreDirectory(_BackendApi, StoreDirectory):
    def is_active(self, store_name: str) -> bool:
        response = self._request(
            "get", f"{self.base_url}/source-websites/name/{store_name}"
        )
        response.raise_for_status()
        return bool(response.json()["data"]["attributes"]["is_active"])


class ApiCollectionQueue(_BackendApi, CollectionQueue):
    def isbns_for(self, store_name: str) -> list[str]:
        response = self._request(
            "get",
            f"{self.base_url}/offers/collection-queue",
            params={"store": store_name},
        )
        response.raise_for_status()
        return [item["attributes"]["isbn"] for item in response.json()["data"]]


class ApiFinishedLookups(_BackendApi, FinishedLookups):
    def finished(self, isbn13: str) -> None:
        response = self._request(
            "post", f"{self.base_url}/books/{isbn13}/lookup-finished"
        )
        if response.status_code not in (200, 204):
            raise RuntimeError(
                f"POST lookup-finished {response.status_code}: {response.text[:200]}"
            )


class ApiStoreRunLog(_BackendApi, StoreRunLog):
    """Each store's run state, kept by the backend (Phase 6, slice 6f-2b,
    decision 16): GET and PUT /source-websites/name/{name}/run-state."""

    def get(self, store_name: str) -> StoreRunState:
        response = self._request("get", self._url(store_name))
        if response.status_code != 200:
            raise RuntimeError(
                f"GET run-state {response.status_code}: {response.text[:200]}"
            )
        attributes = response.json()["data"]["attributes"]
        return StoreRunState(
            **{
                f.name: _parse(f.name, attributes.get(f.name))
                for f in fields(StoreRunState)
            }
        )

    def save(self, store_name: str, state: StoreRunState) -> None:
        attributes = {
            name: value.isoformat() if isinstance(value, date) else value
            for name, value in asdict(state).items()
        }
        response = self._request(
            "put",
            self._url(store_name),
            json={"data": {"type": "store_run_states", "attributes": attributes}},
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"PUT run-state {response.status_code}: {response.text[:200]}"
            )

    def _url(self, store_name: str) -> str:
        return f"{self.base_url}/source-websites/name/{store_name}/run-state"


_DATES = {"last_run", "last_blocked", "paused_until", "failed_on"}


def _parse(name: str, value):
    if name in _DATES and value:
        return date.fromisoformat(value)
    if name == "failed_attempts" and value is None:
        return 0
    return value
