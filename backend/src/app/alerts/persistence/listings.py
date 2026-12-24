"""Listings over the catalog's offers (alerts' Listings port)."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from src.app.alerts.entities import Listing
from src.app.alerts.ports import Listings
from src.app.catalog.entities import Product, ProductListFilters, is_current_price
from src.app.catalog.persistence.repositories import ProductRepository


class CatalogListings(Listings):
    def __init__(
        self, db: Session, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ):
        self.products = ProductRepository(db)
        self.now = now

    def get_by_id(self, listing_id: int) -> Listing | None:
        product = self.products.get_by_id(listing_id)
        return _listing(product) if product else None

    def available_offers_for_book(
        self, canonical_product_id: int, limit: int
    ) -> list[Listing]:
        products, _ = self.products.get_all(
            limit=limit,
            filters=ProductListFilters(
                canonical_product_id=canonical_product_id, is_available=True
            ),
        )
        as_of = self.now()
        return [
            _listing(product)
            for product in products
            if is_current_price(product.last_checked_at, as_of)
        ]


def _listing(product: Product) -> Listing:
    assert product.id is not None  # saved products always have an id
    return Listing(
        id=product.id,
        title=product.title,
        url=product.url,
        store_id=product.source_website_id,
        price=product.current_price,
        condition=product.condition.value,
        is_available=product.is_available,
    )
