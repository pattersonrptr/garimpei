"""Works and editions end to end (FastAPI + SQLite, Phase 6, slice 6e-5):
public, no login, with a fake editions source."""

import pytest

from src.app.catalog.entities import (
    BookEdition,
    BookWork,
    CanonicalProduct,
    IdentifierKind,
    ProductCategory,
    ProductIdentifier,
)
from src.app.catalog.http.book_controller import get_book_editions_gateway
from src.app.catalog.persistence.repositories import CanonicalProductRepository
from src.app.catalog.ports import BookEditionsGateway, BookMetadataUnavailableError
from src.main import app

WORK_ID = "OL1003040W"
IN_CATALOG = "9788582850350"
NEW_EDITION = "9786586490084"


class FakeEditions(BookEditionsGateway):
    def __init__(self, error=None):
        self.error, self.asked = error, []

    def search_works(self, term, limit):
        if self.error:
            raise self.error
        return [
            BookWork(
                work_id=WORK_ID,
                title="Dom Casmurro",
                authors=("Machado de Assis",),
                cover_url="https://covers.openlibrary.org/b/id/8231994-M.jpg",
                edition_count=114,
            )
        ]

    def editions_of(self, work_id):
        self.asked.append(work_id)
        if self.error:
            raise self.error
        if work_id != WORK_ID:
            return None
        return [
            BookEdition(
                isbn13=IN_CATALOG, title="Dom Casmurro", publisher="Penguin", year=2016
            ),
            BookEdition(
                isbn13=NEW_EDITION,
                title="Dom Casmurro",
                publisher="Antofágica",
                year=2020,
            ),
        ]


@pytest.fixture
def source(client):
    fake = FakeEditions()
    app.dependency_overrides[get_book_editions_gateway] = lambda: fake
    return fake


def use_source(fake):
    app.dependency_overrides[get_book_editions_gateway] = lambda: fake


class TestWorks:
    def test_a_title_search_lists_works_without_login(self, client, source):
        response = client.get("/books/works", params={"q": "dom casmurro"})

        assert response.status_code == 200
        (work,) = response.json()["data"]
        assert work["type"] == "works"
        assert work["id"] == WORK_ID
        assert work["attributes"] == {
            "title": "Dom Casmurro",
            "authors": ["Machado de Assis"],
            "cover_url": "https://covers.openlibrary.org/b/id/8231994-M.jpg",
            "edition_count": 114,
        }

    def test_a_search_shorter_than_two_letters_is_refused(self, client, source):
        assert client.get("/books/works", params={"q": "d"}).status_code == 422

    def test_a_source_that_is_down_is_503(self, client):
        use_source(FakeEditions(error=BookMetadataUnavailableError("down")))

        response = client.get("/books/works", params={"q": "dom casmurro"})

        assert response.status_code == 503
        assert response.json()["errors"][0]["code"] == "METADATA_UNAVAILABLE"


class TestEditions:
    def test_lists_a_works_editions_marking_those_in_the_catalog(
        self, client, test_db, source
    ):
        CanonicalProductRepository(test_db).create(
            CanonicalProduct(
                category=ProductCategory.BOOK,
                title="Dom Casmurro",
                identifiers=[
                    ProductIdentifier(kind=IdentifierKind.ISBN13, value=IN_CATALOG)
                ],
            )
        )
        test_db.commit()

        response = client.get(f"/books/works/{WORK_ID}/editions")

        assert response.status_code == 200
        editions = response.json()["data"]
        assert [e["type"] for e in editions] == ["editions", "editions"]
        assert [e["id"] for e in editions] == [NEW_EDITION, IN_CATALOG]
        assert editions[0]["attributes"] == {
            "isbn13": NEW_EDITION,
            "title": "Dom Casmurro",
            "subtitle": None,
            "publisher": "Antofágica",
            "year": 2020,
            "cover_url": None,
            "in_catalog": False,
        }
        assert editions[1]["attributes"]["in_catalog"] is True

    def test_an_unknown_work_is_404(self, client, source):
        response = client.get("/books/works/OL999W/editions")

        assert response.status_code == 404
        assert response.json()["errors"][0]["code"] == "WORK_NOT_FOUND"

    @pytest.mark.parametrize("work_id", ["abc", "OL1W..", "OL1M", "OL1W%2F..%2Fadmin"])
    def test_a_malformed_work_id_is_404_and_the_source_is_not_asked(
        self, client, source, work_id
    ):
        response = client.get(f"/books/works/{work_id}/editions")

        assert response.status_code == 404
        assert source.asked == []

    def test_a_source_that_is_down_is_503(self, client):
        use_source(FakeEditions(error=BookMetadataUnavailableError("down")))

        response = client.get(f"/books/works/{WORK_ID}/editions")

        assert response.status_code == 503
