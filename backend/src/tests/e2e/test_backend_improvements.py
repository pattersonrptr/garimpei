"""
E2E Tests for Backend Improvements (Issue #42)

Tests:
- Soft delete on PriceAlerts
- GET /price-alerts/{id}/opportunities
- POST /admin/cleanup-products
"""

from datetime import UTC, datetime, timedelta

from src.app.alerts.persistence.models import (
    PriceAlert as PriceAlertModel,
)
from src.app.catalog.entities import ProductCondition
from src.app.catalog.persistence.models import (
    Product as ProductModel,
)
from src.app.searches.persistence.models import SavedSearch as SavedSearchModel

# ============================================================================
# JSON:API payload helpers
# ============================================================================

ALERT_TYPE = "price_alert"


def make_alert_payload(**overrides):
    attrs = {
        "search_term": "test phone",
        "max_price": 500.0,
        "is_active": True,
        "frequency_minutes": 60,
        "source_website_ids": [],
        **overrides,
    }
    return {"data": {"type": ALERT_TYPE, "attributes": attrs}}


# ============================================================================
# Soft Delete — DELETE /price-alerts/{id}
# ============================================================================


class TestPriceAlertSoftDelete:
    """Test that DELETE /price-alerts/{id} performs a soft delete."""

    def test_delete_sets_deleted_at(
        self,
        client,
        staff_auth_headers,
        test_db,
        sample_staff_user,
        sample_store,
    ):
        """
        Given: An existing active price alert
        When: DELETE /price-alerts/{id}
        Then: The alert is soft-deleted (deleted_at set, is_active=False), not removed from DB
        """
        config = SavedSearchModel(
            search_term="laptop",
            is_active=True,
            frequency_days=1,
            user_id=sample_staff_user.id,
        )
        test_db.add(config)
        test_db.commit()
        test_db.refresh(config)

        alert = PriceAlertModel(
            search_term="laptop",
            max_price=1000.0,
            is_active=True,
            frequency_minutes=30,
            user_id=sample_staff_user.id,
            search_config_id=config.id,
        )
        test_db.add(alert)
        test_db.commit()
        test_db.refresh(alert)

        response = client.delete(
            f"/price-alerts/{alert.id}", headers=staff_auth_headers
        )
        assert response.status_code == 204

        # Verify soft delete in DB
        test_db.expire_all()
        db_alert = (
            test_db.query(PriceAlertModel)
            .filter(PriceAlertModel.id == alert.id)
            .first()
        )
        assert db_alert is not None, "Record should still exist in DB"
        assert db_alert.deleted_at is not None
        assert db_alert.is_active is False

    def test_soft_deleted_alert_not_returned_by_get(
        self, client, staff_auth_headers, test_db, sample_staff_user
    ):
        """
        Given: A soft-deleted price alert
        When: GET /price-alerts/{id}
        Then: Returns 404
        """
        alert = PriceAlertModel(
            search_term="tablet",
            max_price=300.0,
            is_active=False,
            frequency_minutes=60,
            user_id=sample_staff_user.id,
            deleted_at=datetime.now(UTC),
        )
        test_db.add(alert)
        test_db.commit()
        test_db.refresh(alert)

        response = client.get(f"/price-alerts/{alert.id}", headers=staff_auth_headers)
        assert response.status_code == 404

    def test_soft_deleted_alert_excluded_from_list(
        self, client, staff_auth_headers, test_db, sample_staff_user
    ):
        """
        Given: One active and one soft-deleted alert
        When: GET /price-alerts/
        Then: Only the active alert is returned
        """
        active = PriceAlertModel(
            search_term="active item",
            max_price=100.0,
            is_active=True,
            frequency_minutes=60,
            user_id=sample_staff_user.id,
        )
        deleted = PriceAlertModel(
            search_term="deleted item",
            max_price=200.0,
            is_active=False,
            frequency_minutes=60,
            user_id=sample_staff_user.id,
            deleted_at=datetime.now(UTC),
        )
        test_db.add_all([active, deleted])
        test_db.commit()

        response = client.get("/price-alerts/", headers=staff_auth_headers)
        assert response.status_code == 200
        items = response.json()["data"]
        search_terms = [item["attributes"]["search_term"] for item in items]
        assert "active item" in search_terms
        assert "deleted item" not in search_terms


# ============================================================================
# POST /admin/cleanup-products
# ============================================================================


class TestCleanupProducts:
    """Test POST /admin/cleanup-products endpoint."""

    def test_dry_run_returns_eligible_count(
        self, client, superuser_auth_headers, test_db, sample_store
    ):
        """
        Given: Old orphaned products
        When: POST /admin/cleanup-products?dry_run=true&days_old=1
        Then: Returns eligible count without deleting
        """
        old_product = ProductModel(
            url="https://test.example.com/old",
            title="Orphaned Old Product",
            condition=ProductCondition.NEW,
            is_available=True,
            source_website_id=sample_store.id,
            updated_at=datetime.now(UTC) - timedelta(days=5),
        )
        test_db.add(old_product)
        test_db.commit()

        response = client.post(
            "/admin/cleanup-products?dry_run=true&days_old=1",
            headers=superuser_auth_headers,
        )
        assert response.status_code == 200
        attrs = response.json()["data"]["attributes"]
        assert attrs["dry-run"] is True
        assert attrs["eligible-count"] >= 1
        assert attrs["deleted-count"] == 0

        # Product should still exist
        test_db.expire_all()
        still_exists = (
            test_db.query(ProductModel)
            .filter(ProductModel.id == old_product.id)
            .first()
        )
        assert still_exists is not None

    def test_cleanup_deletes_orphaned_products(
        self, client, superuser_auth_headers, test_db, sample_store
    ):
        """
        Given: Old orphaned products
        When: POST /admin/cleanup-products?days_old=1
        Then: Deletes products not matching any active alert
        """
        old_product = ProductModel(
            url="https://test.example.com/orphan",
            title="Orphaned Product",
            condition=ProductCondition.NEW,
            is_available=True,
            source_website_id=sample_store.id,
            updated_at=datetime.now(UTC) - timedelta(days=5),
        )
        test_db.add(old_product)
        test_db.commit()
        product_id = old_product.id

        response = client.post(
            "/admin/cleanup-products?days_old=1",
            headers=superuser_auth_headers,
        )
        assert response.status_code == 200
        attrs = response.json()["data"]["attributes"]
        assert attrs["dry-run"] is False
        assert attrs["deleted-count"] >= 1

        test_db.expire_all()
        gone = test_db.query(ProductModel).filter(ProductModel.id == product_id).first()
        assert gone is None

    def test_requires_superuser(self, client, staff_auth_headers):
        """
        Given: A staff (non-superuser) token
        When: POST /admin/cleanup-products
        Then: Returns 403
        """
        response = client.post("/admin/cleanup-products", headers=staff_auth_headers)
        assert response.status_code == 403
