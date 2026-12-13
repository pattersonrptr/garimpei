"""
E2E tests for the customer journey fixes found in the exploratory test
(docs/qa/exploratory-report.md). Each class names the finding it covers.
C (changing an alert checks the offers collected) and T (editing respects
the plan) moved to test_book_alerts.py in 6g-2, on book alerts.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest

from src.app.accounts.adapters.passwords import hash_password
from src.app.accounts.persistence.models import User
from src.app.alerts import wiring as alerts_wiring
from src.app.alerts.entities import MailResult
from src.app.catalog.persistence.models import (
    PriceHistory as PriceHistoryModel,
)
from src.app.catalog.persistence.models import (
    Product as ProductModel,
)
from src.app.searches.persistence.models import SearchRun as SearchRunModel
from src.app.stores.persistence.models import Store as StoreModel

# ============================================================================
# Helpers and fixtures
# ============================================================================


@pytest.fixture
def email_service(monkeypatch):
    """Record the alert emails instead of sending them."""
    service = MagicMock()
    service.send_price_alert_email.return_value = MailResult(success=True)
    monkeypatch.setattr(alerts_wiring, "alert_mailer", lambda: service)
    return service


@pytest.fixture
def other_site(test_db):
    site = StoreModel(
        name="other_site", base_url="https://other.example.com", is_active=True
    )
    test_db.add(site)
    test_db.commit()
    test_db.refresh(site)
    return site


@pytest.fixture
def service_headers(client, test_db):
    """Same role as the Celery worker account: staff, not superuser."""
    test_db.add(
        User(
            username="celery_user",
            email="celery_user@example.com",
            hashed_password=hash_password("Celery@1234"),
            is_superuser=False,
            is_staff=True,
            is_active=True,
        )
    )
    test_db.commit()
    response = client.post(
        "/auth/login", data={"username": "celery_user", "password": "Celery@1234"}
    )
    token = response.json()["data"]["attributes"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def other_customer(client, test_db):
    """A second regular user and their auth headers."""
    user = User(
        username="othercustomer",
        email="othercustomer@example.com",
        hashed_password=hash_password("Other@1234"),
        is_superuser=False,
        is_active=True,
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    response = client.post(
        "/auth/login", data={"username": "othercustomer", "password": "Other@1234"}
    )
    token = response.json()["data"]["attributes"]["access_token"]
    return user, {"Authorization": f"Bearer {token}"}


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


def create_alert(add_keyword_alert, user, site, term, max_price=50):
    """A keyword alert, set up in the database since 6g-2 (the API refuses an
    alert without a book)."""
    return add_keyword_alert(user.id, term, [site.id], max_price, frequency_minutes=360)


def titles(response):
    assert response.status_code == 200, response.text
    return {item["attributes"]["title"] for item in response.json()["data"]}


# ============================================================================
# E / F: the products list
# ============================================================================


class TestProductsList:
    def test_customer_sees_only_what_their_alerts_found(
        self,
        client,
        add_keyword_alert,
        auth_headers,
        sample_user,
        sample_store,
        other_site,
        test_db,
        email_service,
    ):
        add_listing(test_db, sample_store, "Python Fluente 2a edição", 120)
        add_listing(test_db, other_site, "Python Fluente from another site", 10)
        add_listing(test_db, sample_store, "Cookbook nobody asked for", 10)
        create_alert(add_keyword_alert, sample_user, sample_store, "python fluente")

        listed = titles(client.get("/products/", headers=auth_headers))

        assert listed == {"Python Fluente 2a edição"}

    def test_customer_does_not_see_what_other_customers_alerts_found(
        self,
        client,
        add_keyword_alert,
        auth_headers,
        sample_user,
        sample_store,
        test_db,
        email_service,
    ):
        add_listing(test_db, sample_store, "Python Fluente", 120)
        add_listing(test_db, sample_store, "Clean Code", 120)
        create_alert(add_keyword_alert, sample_user, sample_store, "python fluente")
        other, other_headers = other_customer(client, test_db)
        create_alert(add_keyword_alert, other, sample_store, "clean code")

        assert titles(client.get("/products/", headers=auth_headers)) == {
            "Python Fluente"
        }
        assert titles(client.get("/products/", headers=other_headers)) == {"Clean Code"}

    def test_deleted_alert_no_longer_shows_its_listings(
        self,
        client,
        add_keyword_alert,
        auth_headers,
        sample_user,
        sample_store,
        test_db,
        email_service,
    ):
        add_listing(test_db, sample_store, "Python Fluente", 120)
        alert = create_alert(
            add_keyword_alert, sample_user, sample_store, "python fluente"
        )
        deleted = client.delete(f"/price-alerts/{alert['id']}", headers=auth_headers)
        assert deleted.status_code == 204, deleted.text

        assert titles(client.get("/products/", headers=auth_headers)) == set()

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

    def test_opportunities_only(
        self,
        client,
        add_keyword_alert,
        auth_headers,
        sample_user,
        sample_store,
        test_db,
        email_service,
    ):
        add_listing(test_db, sample_store, "Clean Code capa dura", 120)
        add_listing(test_db, sample_store, "Clean Code bolso", 40)
        create_alert(add_keyword_alert, sample_user, sample_store, "clean code")

        response = client.get(
            "/products/", params={"opportunities_only": True}, headers=auth_headers
        )

        assert titles(response) == {"Clean Code bolso"}
        assert response.json()["meta"]["total"] == 1


# ============================================================================
# A: deleting a search
# ============================================================================


class TestDeleteSearch:
    def test_search_used_by_an_alert_answers_409(
        self,
        client,
        add_keyword_alert,
        auth_headers,
        superuser_auth_headers,
        sample_user,
        sample_store,
        email_service,
    ):
        alert = create_alert(add_keyword_alert, sample_user, sample_store, "in use")
        sc_id = alert["attributes"]["search_config_id"]

        response = client.delete(
            f"/search-configs/{sc_id}", headers=superuser_auth_headers
        )

        assert response.status_code == 409
        error = response.json()["errors"][0]
        assert error["code"] == "SEARCH_CONFIG_IN_USE"
        assert error["meta"] == {"alert_count": 1}

    def test_search_with_run_history_can_be_deleted(
        self,
        client,
        superuser_auth_headers,
        sample_search_config,
        sample_search_execution_log,
        test_db,
    ):
        response = client.delete(
            f"/search-configs/{sample_search_config.id}",
            headers=superuser_auth_headers,
        )
        assert response.status_code == 204
        assert test_db.query(SearchRunModel).count() == 0

    def test_search_of_a_deleted_alert_can_be_deleted(
        self,
        client,
        add_keyword_alert,
        auth_headers,
        superuser_auth_headers,
        sample_user,
        sample_store,
        email_service,
    ):
        alert = create_alert(add_keyword_alert, sample_user, sample_store, "gone")
        sc_id = alert["attributes"]["search_config_id"]
        client.delete(f"/price-alerts/{alert['id']}", headers=auth_headers)

        response = client.delete(
            f"/search-configs/{sc_id}", headers=superuser_auth_headers
        )
        assert response.status_code == 204

    def test_admin_finds_a_search_by_term(
        self,
        client,
        add_keyword_alert,
        auth_headers,
        superuser_auth_headers,
        sample_user,
        sample_store,
        email_service,
    ):
        create_alert(add_keyword_alert, sample_user, sample_store, "Pocket Book")
        create_alert(add_keyword_alert, sample_user, sample_store, "other")

        response = client.get(
            "/search-configs/",
            params={"search_term": "pocket"},
            headers=superuser_auth_headers,
        )

        assert response.status_code == 200
        terms = [i["attributes"]["search_term"] for i in response.json()["data"]]
        assert terms == ["Pocket Book"]
        assert response.json()["meta"]["total"] == 1


# ============================================================================
# B / R: a search run is one log, updated until it finishes
# ============================================================================


class TestSearchRunProgress:
    def test_scraper_reports_progress_and_finish(
        self, client, service_headers, auth_headers, sample_search_config, test_db
    ):
        created = client.post(
            "/search-execution-logs/",
            json={
                "data": {
                    "type": "search_execution_log",
                    "attributes": {
                        "search_config_id": sample_search_config.id,
                        "status": "running",
                    },
                }
            },
            headers=service_headers,
        )
        log_id = created.json()["data"]["id"]

        def patch_log(**attributes):
            response = client.patch(
                f"/search-execution-logs/{log_id}",
                json={
                    "data": {
                        "type": "search_execution_logs",
                        "id": log_id,
                        "attributes": attributes,
                    }
                },
                headers=service_headers,
            )
            assert response.status_code == 200, response.text
            return response.json()["data"]["attributes"]

        progress = patch_log(listings_found=12, listings_checked=5, results_count=1)
        assert progress["status"] == "running"
        assert progress["finished_at"] is None

        done = patch_log(status="success", listings_checked=12, results_count=3)
        assert done["finished_at"] is not None

        status = client.get(
            f"/search-configs/{sample_search_config.id}/execution-status",
            headers=auth_headers,
        ).json()["data"]["attributes"]
        assert status["status"] == "success"
        assert status["listings_found"] == 12
        assert status["listings_checked"] == 12
        assert status["results_count"] == 3

    def test_customers_cannot_write_run_logs(
        self, client, auth_headers, sample_search_execution_log
    ):
        response = client.patch(
            f"/search-execution-logs/{sample_search_execution_log.id}",
            json={
                "data": {
                    "type": "search_execution_logs",
                    "attributes": {"status": "failed"},
                }
            },
            headers=auth_headers,
        )
        assert response.status_code == 403

    def test_a_lost_run_is_closed_instead_of_blocking_forever(
        self, client, auth_headers, sample_search_config, test_db
    ):
        test_db.add(
            SearchRunModel(
                search_config_id=sample_search_config.id,
                status="running",
                started_at=datetime.now(UTC) - timedelta(hours=2),
            )
        )
        test_db.commit()

        status = client.get(
            f"/search-configs/{sample_search_config.id}/execution-status",
            headers=auth_headers,
        ).json()["data"]["attributes"]

        assert status["status"] == "failed"
        assert status["finished_at"] is not None
