"""Integration tests for CatalogListings (alerts' Listings port).

The adapter alerts uses to find the listings it sends to alert owners,
over the real catalog tables and an in-memory SQLite database.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.app.accounts.persistence.models import User
from src.app.alerts.entities import Listing
from src.app.alerts.persistence.listings import CatalogListings
from src.app.alerts.persistence.models import PriceAlert as PriceAlertModel
from src.app.catalog.entities import (
    CanonicalProduct,
    IdentifierKind,
    ProductCategory,
    ProductIdentifier,
)
from src.app.catalog.persistence.models import PriceHistory as PriceHistoryModel
from src.app.catalog.persistence.models import Product as ProductModel
from src.app.catalog.persistence.repositories import CanonicalProductRepository

# Import all models to register with Base.metadata
from src.app.infrastructure.database_config import Base
from src.app.stores.persistence.models import Store as StoreModel

OLX, ENJOEI = 1, 2
NOW = datetime(2026, 11, 10, 15, tzinfo=UTC)


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add_all(
        [
            StoreModel(id=OLX, name="OLX", base_url="https://olx"),
            StoreModel(id=ENJOEI, name="Enjoei", base_url="https://enjoei"),
        ]
    )
    session.commit()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def listings(db):
    return CatalogListings(db, now=lambda: NOW)


def a_listing(
    db,
    title,
    store=OLX,
    prices=(),
    condition="used",
    available=True,
    book_id=None,
    url=None,
):
    """A listing with price points given as (naive UTC datetime, price)."""
    listing = ProductModel(
        url=url or f"https://store/{title}",
        title=title,
        source_website_id=store,
        condition=condition,
        is_available=available,
        canonical_product_id=book_id,
    )
    db.add(listing)
    db.flush()
    db.add_all(
        PriceHistoryModel(product_id=listing.id, price=price, created_at=moment)
        for moment, price in prices
    )
    db.commit()
    return listing


def priced(price):
    return [(datetime(2026, 11, 10, 12), price)]


def a_book(db, isbn, title):
    return CanonicalProductRepository(db).create(
        CanonicalProduct(
            category=ProductCategory.BOOK,
            title=title,
            attributes={"authors": ["George Orwell"]},
            identifiers=[ProductIdentifier(kind=IdentifierKind.ISBN13, value=isbn)],
        )
    )


def a_keyword_alert(db, search_term, max_price, stores):
    owner = User(
        username=f"owner-{search_term}",
        email=f"{search_term}@example.com",
        hashed_password="x",
        is_active=True,
    )
    db.add(owner)
    db.flush()
    alert = PriceAlertModel(search_term=search_term, max_price=max_price, user=owner)
    alert.source_websites = [db.get(StoreModel, store) for store in stores]
    db.add(alert)
    db.commit()
    return alert


# get_by_id


def test_listing_carries_what_the_alert_email_needs(db, listings):
    saved = a_listing(
        db,
        "iPhone 13 128GB",
        store=ENJOEI,
        prices=priced(2500.0),
        condition="used",
        url="https://enjoei/iphone-13",
    )

    assert listings.get_by_id(saved.id) == Listing(
        id=saved.id,
        title="iPhone 13 128GB",
        url="https://enjoei/iphone-13",
        store_id=ENJOEI,
        price=2500.0,
        condition="used",
        is_available=True,
    )


def test_listing_price_is_its_latest_price_point(db, listings):
    saved = a_listing(
        db,
        "iPhone 13",
        prices=[
            (datetime(2026, 11, 9, 12), 3000.0),
            (datetime(2026, 11, 10, 12), 2700.0),
        ],
    )

    assert listings.get_by_id(saved.id).price == 2700.0


def test_listing_without_price_points_has_no_price(db, listings):
    saved = a_listing(db, "iPhone 13")

    assert listings.get_by_id(saved.id).price is None


def test_unknown_listing_is_none(listings):
    assert listings.get_by_id(999) is None


# cheapest_match


# opportunities_for_alert


# available_offers_for_book


def test_book_offers_are_that_books_offers_in_stock(db, listings):
    orwell = a_book(db, "9788535914849", "1984")
    other = a_book(db, "9788535902778", "A revolução dos bichos")
    used = a_listing(db, "1984 usado", prices=priced(20.0), book_id=orwell.id)
    new = a_listing(
        db, "1984 novo", prices=priced(55.0), condition="new", book_id=orwell.id
    )
    a_listing(
        db, "1984 esgotado", prices=priced(15.0), book_id=orwell.id, available=False
    )
    a_listing(db, "Bichos", prices=priced(10.0), book_id=other.id)

    found = listings.available_offers_for_book(orwell.id, limit=200)

    assert sorted((o.id, o.condition, o.price) for o in found) == sorted(
        [(used.id, "used", 20.0), (new.id, "new", 55.0)]
    )


def test_book_offers_stop_at_the_limit(db, listings):
    orwell = a_book(db, "9788535914849", "1984")
    for n in range(3):
        a_listing(db, f"1984 cópia {n}", prices=priced(20.0), book_id=orwell.id)

    assert len(listings.available_offers_for_book(orwell.id, limit=2)) == 2
