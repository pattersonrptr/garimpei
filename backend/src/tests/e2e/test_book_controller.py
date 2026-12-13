"""Public /books endpoints end to end (FastAPI + SQLite), with no login."""

from datetime import UTC, datetime, timedelta

import pytest

from src.app.catalog.entities import (
    CanonicalProduct,
    IdentifierKind,
    ProductCategory,
    ProductIdentifier,
)
from src.app.catalog.persistence.models import PriceHistory as PriceHistoryModel
from src.app.catalog.persistence.models import Product as ProductModel
from src.app.catalog.persistence.repositories import CanonicalProductRepository
from src.app.stores.persistence.models import Store as StoreModel

ISBN13 = "9788535914849"
NO_OFFERS_ISBN13 = "9788535902778"  # check digit computed


@pytest.fixture
def book_with_offer(test_db, sample_store):
    book = CanonicalProductRepository(test_db).create(
        CanonicalProduct(
            category=ProductCategory.BOOK,
            title="1984",
            attributes={"authors": ["George Orwell"], "publisher": "Companhia"},
            identifiers=[ProductIdentifier(kind=IdentifierKind.ISBN13, value=ISBN13)],
        )
    )
    offer = ProductModel(
        url="https://ev/1984?condition=usado",
        title="1984",
        source_website_id=sample_store.id,
        condition="used",
        canonical_product_id=book.id,
    )
    test_db.add(offer)
    test_db.flush()
    test_db.add(
        PriceHistoryModel(
            product_id=offer.id,
            price=17.5,
            created_at=datetime.now(UTC).replace(tzinfo=None),
        )
    )
    test_db.commit()
    return book


class TestPublicBooks:
    def test_search_needs_no_login(self, client, book_with_offer):
        response = client.get("/books/", params={"q": "orwell"})

        assert response.status_code == 200
        body = response.json()
        assert body["meta"]["total"] == 1
        book = body["data"][0]
        assert book["id"] == ISBN13
        assert book["attributes"]["lowest_used"] == 17.5
        assert book["attributes"]["lowest_new"] is None

    def test_book_page_has_offers(self, client, book_with_offer):
        response = client.get("/books/978-85-359-1484-9")

        assert response.status_code == 200
        attributes = response.json()["data"]["attributes"]
        assert attributes["publisher"] == "Companhia"
        (offer,) = attributes["offers"]
        assert offer["store"] == "Test Website"
        assert offer["condition"] == "used"
        assert offer["price"] == 17.5
        assert offer["last_checked_at"].endswith("+00:00")

    def test_book_page_says_when_the_book_joined_the_catalog(
        self, client, book_with_offer
    ):
        """The site shows "Buscando preços" for a book added moments ago (6e-3)."""
        attributes = client.get(f"/books/{ISBN13}").json()["data"]["attributes"]

        added_at = datetime.fromisoformat(attributes["added_at"])
        assert added_at.utcoffset() == timedelta(0)
        assert abs(datetime.now(UTC) - added_at) < timedelta(minutes=1)

    def test_book_page_has_a_verdict_per_condition(self, client, book_with_offer):
        attributes = client.get(f"/books/{ISBN13}").json()["data"]["attributes"]

        verdicts = {v["condition"]: v for v in attributes["verdicts"]}
        assert verdicts["used"]["status"] == "learning"  # one day of history
        assert verdicts["used"]["current"] == 17.5
        assert verdicts["used"]["days"] == 1
        assert verdicts["new"]["status"] == "no_offer"

    def test_unknown_or_invalid_isbn_is_404(self, client, book_with_offer):
        assert client.get("/books/9780306406157").status_code == 404
        assert client.get("/books/not-an-isbn").status_code == 404

    def test_price_history_has_daily_lows(self, client, book_with_offer):
        response = client.get(f"/books/{ISBN13}/price-history", params={"days": 30})

        assert response.status_code == 200
        (low,) = response.json()["data"]
        assert (low["condition"], low["price"]) == ("used", 17.5)

    def test_page_size_over_the_cap_is_refused(self, client):
        assert client.get("/books/", params={"q": "x", "limit": 51}).status_code == 422


def isbn13_of(first12: str) -> str:
    """The ISBN-13 with these 12 digits and its check digit."""
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first12))
    return first12 + str((10 - total % 10) % 10)


class TestLookupFinished:
    """The collectors say when the stores were asked for a book a user just
    added, so the site stops saying "Ainda buscando" (6h-3)."""

    def test_a_book_not_looked_up_yet_has_no_lookup_time(self, client, book_with_offer):
        attributes = client.get(f"/books/{ISBN13}").json()["data"]["attributes"]

        assert attributes["looked_up_at"] is None

    def test_the_collectors_say_when_the_lookup_ended(
        self, client, book_with_offer, staff_auth_headers
    ):
        response = client.post(
            f"/books/{ISBN13}/lookup-finished", headers=staff_auth_headers
        )

        assert response.status_code == 204
        attributes = client.get(f"/books/{ISBN13}").json()["data"]["attributes"]
        looked_up_at = datetime.fromisoformat(attributes["looked_up_at"])
        assert looked_up_at.utcoffset() == timedelta(0)
        assert abs(datetime.now(UTC) - looked_up_at) < timedelta(minutes=1)

    def test_a_user_who_is_not_staff_cannot_say_it(
        self, client, book_with_offer, auth_headers
    ):
        response = client.post(f"/books/{ISBN13}/lookup-finished", headers=auth_headers)

        assert response.status_code == 403
        attributes = client.get(f"/books/{ISBN13}").json()["data"]["attributes"]
        assert attributes["looked_up_at"] is None

    def test_without_a_token_it_is_refused(self, client, book_with_offer):
        response = client.post(f"/books/{ISBN13}/lookup-finished")

        assert response.status_code == 401

    def test_a_book_the_catalog_does_not_have_is_404(
        self, client, book_with_offer, staff_auth_headers
    ):
        missing = isbn13_of("978853590001")

        response = client.post(
            f"/books/{missing}/lookup-finished", headers=staff_auth_headers
        )

        assert response.status_code == 404


def test_index_lists_books_without_login(client, book_with_offer):
    response = client.get("/books/index")

    assert response.status_code == 200
    assert [b["id"] for b in response.json()["data"]] == [ISBN13]


def test_index_says_when_any_store_last_checked_the_book(
    client, test_db, book_with_offer
):
    """The admin's catalog shows each book's last collection (6f-1a): the
    latest check among all its offers, in UTC."""
    other_store = StoreModel(
        name="Other Store", base_url="https://other.example.com", is_active=True
    )
    test_db.add(other_store)
    test_db.flush()
    other_offer = ProductModel(
        url="https://other/1984",
        title="1984",
        source_website_id=other_store.id,
        condition="new",
        canonical_product_id=book_with_offer.id,
    )
    test_db.add(other_offer)
    test_db.flush()
    # Newer than the fixture's check (now), so only the other store's counts
    latest = datetime.now(UTC).replace(tzinfo=None, microsecond=0) + timedelta(hours=1)
    # Points are appended as collected: the older one first
    test_db.add(
        PriceHistoryModel(
            product_id=other_offer.id,
            price=42.0,
            created_at=latest - timedelta(days=3),
        )
    )
    test_db.flush()
    test_db.add(
        PriceHistoryModel(product_id=other_offer.id, price=40.0, created_at=latest)
    )
    test_db.commit()

    (book,) = client.get("/books/index").json()["data"]

    checked_at = datetime.fromisoformat(book["attributes"]["last_checked_at"])
    assert checked_at == latest.replace(tzinfo=UTC)


def test_index_book_no_store_has_shows_no_last_check(client, test_db):
    CanonicalProductRepository(test_db).create(
        CanonicalProduct(
            category=ProductCategory.BOOK,
            title="Ghost in the Wires",
            attributes={"authors": ["Kevin Mitnick"]},
            identifiers=[
                ProductIdentifier(kind=IdentifierKind.ISBN13, value=NO_OFFERS_ISBN13)
            ],
        )
    )
    test_db.commit()

    (book,) = client.get("/books/index").json()["data"]

    assert book["id"] == NO_OFFERS_ISBN13
    assert book["attributes"]["last_checked_at"] is None
