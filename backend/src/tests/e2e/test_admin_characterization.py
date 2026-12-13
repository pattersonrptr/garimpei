"""Characterization tests before the admin module.

They pin today's behavior of `GET /admin/summary` over HTTP (the cleanup
endpoint and the summary's runs went in 6g-5b), so the refactor that gives the
admin its own module (behind the other modules' use cases instead of their
ORM models) can prove it changed nothing. Each test kills a mutation that
survived the existing suite (Nov 28, 2026).
"""

from datetime import UTC, datetime, timedelta

from src.app.accounts.persistence.models import User as UserModel
from src.app.alerts.persistence.models import PriceAlert as PriceAlertModel
from src.app.alerts.persistence.models import price_alert_source_website
from src.app.catalog.entities import ProductCondition
from src.app.catalog.persistence.models import Product as ProductModel
from src.app.stores.persistence.models import Store as StoreModel
from src.tests.books import add_book

START = datetime(2026, 1, 1, 12, 0, 0)


def add(test_db, *rows):
    test_db.add_all(rows)
    test_db.commit()
    for row in rows:
        test_db.refresh(row)
    return rows[0] if len(rows) == 1 else rows


def add_alert(test_db, user_id, search_term="phone", store=None, **fields):
    alert = add(
        test_db,
        PriceAlertModel(
            search_term=search_term,
            canonical_product_id=add_book(test_db),
            max_price=fields.pop("max_price", 500.0),
            is_active=fields.pop("is_active", True),
            frequency_minutes=60,
            user_id=user_id,
            **fields,
        ),
    )
    if store is not None:
        test_db.execute(
            price_alert_source_website.insert().values(
                price_alert_id=alert.id, source_website_id=store.id
            )
        )
        test_db.commit()
    return alert


def add_product(test_db, store, title, days_old=5, **fields):
    """Add a product and return its id (the row may be gone after a cleanup)."""
    product = add(
        test_db,
        ProductModel(
            url=f"https://{store.name.lower().replace(' ', '-')}.example.com/"
            f"{title.lower().replace(' ', '-')}",
            title=title,
            condition=ProductCondition.NEW,
            is_available=fields.pop("is_available", True),
            source_website_id=store.id,
            updated_at=datetime.now(UTC) - timedelta(days=days_old),
            **fields,
        ),
    )
    return product.id


def summary(client, headers):
    response = client.get("/admin/summary", headers=headers)
    assert response.status_code == 200
    return response.json()["data"]["attributes"]


class TestAdminSummary:
    def test_a_staff_user_cannot_read_the_summary(self, client, staff_auth_headers):
        response = client.get("/admin/summary", headers=staff_auth_headers)

        assert response.status_code == 403

    def test_counts_all_users_and_the_active_ones(
        self, client, superuser_auth_headers, test_db
    ):
        add(
            test_db,
            UserModel(
                username="gone",
                email="gone@example.com",
                hashed_password="x",
                is_active=False,
            ),
        )

        attributes = summary(client, superuser_auth_headers)

        assert attributes["total-users"] == 2
        assert attributes["active-users"] == 1

    def test_alert_counts_leave_out_soft_deleted_alerts(
        self, client, superuser_auth_headers, test_db, sample_superuser
    ):
        user_id = sample_superuser.id
        add_alert(test_db, user_id, "active")
        add_alert(test_db, user_id, "paused", is_active=False)
        add_alert(test_db, user_id, "deleted", deleted_at=datetime.now(UTC))
        add_alert(
            test_db,
            user_id,
            "deleted and paused",
            is_active=False,
            deleted_at=datetime.now(UTC),
        )

        attributes = summary(client, superuser_auth_headers)

        assert attributes["total-alerts"] == 2
        assert attributes["active-alerts"] == 1

    def test_counts_every_product_available_or_not(
        self, client, superuser_auth_headers, test_db, sample_store
    ):
        add_product(test_db, sample_store, "In stock")
        add_product(test_db, sample_store, "Sold out", is_available=False)

        assert summary(client, superuser_auth_headers)["total-products"] == 2

    def test_counts_all_stores_and_the_active_ones(
        self, client, superuser_auth_headers, test_db, sample_store
    ):
        add(
            test_db,
            StoreModel(
                name="Closed", base_url="https://closed.example.com", is_active=False
            ),
        )

        attributes = summary(client, superuser_auth_headers)

        assert attributes["total-source-websites"] == 2
        assert attributes["active-source-websites"] == 1
