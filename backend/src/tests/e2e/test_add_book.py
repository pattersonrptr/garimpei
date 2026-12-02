"""POST /books end to end (FastAPI + SQLite): a signed-in user adds a book by
ISBN (Phase 6, slice 6e-1), with a fake metadata source and a fake price
lookup queue."""

from datetime import UTC, datetime

import pytest

from src.app.catalog.entities import BookMetadata
from src.app.catalog.http.book_controller import (
    get_book_metadata_gateway,
    get_price_lookups,
)
from src.app.catalog.persistence.models import (
    CanonicalProduct as CanonicalProductModel,
)
from src.app.catalog.persistence.repositories import BookAdditionRepository
from src.app.catalog.ports import (
    BookMetadataGateway,
    BookMetadataUnavailableError,
    PriceLookups,
)
from src.main import app

ISBN13 = "9788535914849"


def isbn13(n: int) -> str:
    """A valid ISBN-13 (978-85-...) for each n."""
    body = f"97885{n:07d}"
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(body))
    return body + str((10 - total % 10) % 10)


class AnyBook(BookMetadataGateway):
    def __init__(self, unknown=(), error=None):
        self.unknown, self.error = set(unknown), error

    def fetch(self, isbn13):
        if self.error:
            raise self.error
        if isbn13 in self.unknown:
            return None
        return BookMetadata(isbn13=isbn13, title=f"Book {isbn13}", authors=("A",))


class RecordingLookups(PriceLookups):
    def __init__(self):
        self.requested = []

    def request(self, isbn13):
        self.requested.append(isbn13)


@pytest.fixture
def lookups(client):
    recording = RecordingLookups()
    app.dependency_overrides[get_price_lookups] = lambda: recording
    app.dependency_overrides[get_book_metadata_gateway] = lambda: AnyBook()
    return recording


def use_metadata(stub):
    app.dependency_overrides[get_book_metadata_gateway] = lambda: stub


def add(client, headers, isbn):
    return client.post(
        "/books/",
        json={"data": {"type": "books", "attributes": {"isbn": isbn}}},
        headers=headers,
    )


def first_error(response):
    return response.json()["errors"][0]


class TestAddBook:
    def test_a_new_isbn_returns_201_and_queues_a_price_lookup(
        self, client, auth_headers, lookups, test_db
    ):
        response = add(client, auth_headers, "978-85-359-1484-9")

        assert response.status_code == 201
        data = response.json()["data"]
        assert data["type"] == "books"
        assert data["id"] == ISBN13
        assert data["attributes"]["title"] == f"Book {ISBN13}"
        assert test_db.query(CanonicalProductModel).count() == 1
        assert lookups.requested == [ISBN13]

    def test_a_book_already_in_the_catalog_returns_200_and_queues_nothing(
        self, client, auth_headers, lookups
    ):
        add(client, auth_headers, ISBN13)

        response = add(client, auth_headers, ISBN13)

        assert response.status_code == 200
        assert response.json()["data"]["id"] == ISBN13
        assert lookups.requested == [ISBN13]

    def test_anonymous_requests_are_rejected(self, client, lookups):
        response = add(client, {}, ISBN13)

        assert response.status_code == 401
        assert lookups.requested == []

    def test_an_invalid_isbn_returns_422(self, client, auth_headers, lookups):
        response = add(client, auth_headers, "123")

        assert response.status_code == 422
        error = first_error(response)
        assert error["code"] == "INVALID_ISBN"
        assert error["source"]["pointer"] == "/data/attributes/isbn"

    def test_an_isbn_no_source_knows_returns_422(self, client, auth_headers, lookups):
        use_metadata(AnyBook(unknown=[ISBN13]))

        response = add(client, auth_headers, ISBN13)

        assert response.status_code == 422
        assert first_error(response)["code"] == "UNKNOWN_ISBN"
        assert lookups.requested == []

    def test_the_metadata_source_down_returns_503(self, client, auth_headers, lookups):
        use_metadata(AnyBook(error=BookMetadataUnavailableError("down")))

        assert add(client, auth_headers, ISBN13).status_code == 503

    def test_the_eleventh_new_book_of_the_day_returns_429(
        self, client, auth_headers, lookups
    ):
        for n in range(10):
            assert add(client, auth_headers, isbn13(n)).status_code == 201

        response = add(client, auth_headers, isbn13(10))

        assert response.status_code == 429
        assert first_error(response)["code"] == "DAILY_ADD_LIMIT"
        assert len(lookups.requested) == 10

    def test_the_global_daily_cap_returns_429(
        self, client, auth_headers, lookups, test_db
    ):
        repo = BookAdditionRepository(test_db)
        for i in range(100):
            repo.record(1000 + i, 1, datetime.now(UTC))

        response = add(client, auth_headers, ISBN13)

        assert response.status_code == 429
        assert first_error(response)["code"] == "DAILY_ADD_CAP"
        assert lookups.requested == []
