"""
E2E tests for the customer journey fixes found in the exploratory test
(docs/qa/exploratory-report.md). Each class names the finding it covers.
C (changing an alert checks the offers collected) and T (editing respects
the plan) moved to test_book_alerts.py in 6g-2, on book alerts.
"""

import pytest

from src.app.catalog.persistence.models import (
    PriceHistory as PriceHistoryModel,
)
from src.app.catalog.persistence.models import (
    Product as ProductModel,
)
from src.app.stores.persistence.models import Store as StoreModel

# ============================================================================
# Helpers and fixtures
# ============================================================================


@pytest.fixture
def other_site(test_db):
    site = StoreModel(
        name="other_site", base_url="https://other.example.com", is_active=True
    )
    test_db.add(site)
    test_db.commit()
    test_db.refresh(site)
    return site


def add_listing(test_db, site, title, price):
    product = ProductModel(
        url=f"https://example.com/{title.lower().replace(' ', '-')}",
        title=title,
        is_available=True,
        source_website_id=site.id,
    )
    test_db.add(product)
    test_db.commit()
    test_db.refresh(product)
    test_db.add(PriceHistoryModel(product_id=product.id, price=price))
    test_db.commit()
    return product


def titles(response):
    assert response.status_code == 200, response.text
    return {item["attributes"]["title"] for item in response.json()["data"]}


# ============================================================================
# E / F: the products list
# ============================================================================


class TestProductsList:
    def test_customer_sees_the_whole_catalog(
        self, client, auth_headers, sample_store, other_site, test_db
    ):
        """Since 6g-5b no alert narrows the list: the offers are public."""
        add_listing(test_db, sample_store, "Dom Casmurro", 30)
        add_listing(test_db, other_site, "Memorias Postumas", 40)
        listed = titles(client.get("/products/", headers=auth_headers))
        assert {"Dom Casmurro", "Memorias Postumas"} <= set(listed)

    def test_staff_see_the_whole_catalog(
        self, client, superuser_auth_headers, sample_store, test_db
    ):
        add_listing(test_db, sample_store, "Anything", 10)
        listed = titles(client.get("/products/", headers=superuser_auth_headers))
        assert "Anything" in listed

    def test_title_filter_ignores_case_and_accents(
        self, client, superuser_auth_headers, sample_store, test_db
    ):
        add_listing(test_db, sample_store, "Microsserviços prontos", 10)
        add_listing(test_db, sample_store, "Outro livro", 10)

        listed = titles(
            client.get(
                "/products/",
                params={"title": "MICROSSERVI"},
                headers=superuser_auth_headers,
            )
        )

        assert listed == {"Microsserviços prontos"}
