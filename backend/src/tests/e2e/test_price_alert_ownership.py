"""
E2E tests for per-user access to price alerts and search configs.

- Regular users manage their own alerts (the core feature of the free plan)
  and can "Run Now" only the searches behind their own active alerts, within
  their plan limits. Other users' resources answer 404 so IDs can't be probed.
- Staff (incl. the Celery service user) and superusers keep full access:
  the scrapers and Celery Beat list every active alert and search config.
"""

import pytest

from src.app.accounts.adapters.passwords import hash_password
from src.app.accounts.persistence.models import User


def _login(client, username, password):
    response = client.post(
        "/auth/login", data={"username": username, "password": password}
    )
    assert response.status_code == 200
    token = response.json()["data"]["attributes"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def other_user(test_db):
    user = User(
        username="otheruser",
        email="other@example.com",
        hashed_password=hash_password("Other@1234"),
        is_superuser=False,
        is_active=True,
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    return user


@pytest.fixture
def other_headers(client, other_user):
    return _login(client, "otheruser", "Other@1234")


@pytest.fixture
def service_headers(client, test_db):
    """Same role as the Celery worker account: staff, not superuser."""
    user = User(
        username="celery_user",
        email="celery_user@example.com",
        hashed_password=hash_password("Celery@1234"),
        is_superuser=False,
        is_staff=True,
        is_active=True,
    )
    test_db.add(user)
    test_db.commit()
    return _login(client, "celery_user", "Celery@1234")


def _max_price_update(alert_id, max_price):
    return {
        "data": {
            "type": "price_alert",
            "id": alert_id,
            "attributes": {"max_price": max_price},
        }
    }


@pytest.fixture
def user_alert(add_keyword_alert, sample_user, sample_store):
    """A keyword alert (set up in the database since 6g-2)."""
    return add_keyword_alert(
        sample_user.id, "clean architecture", [sample_store.id], frequency_minutes=1440
    )


# ============================================================================
# Regular user: own alerts
# ============================================================================


class TestRegularUserOwnAlerts:
    def test_can_read_and_delete_own_alert(self, client, auth_headers, user_alert):
        alert_id = user_alert["id"]
        base = f"/price-alerts/{alert_id}"
        assert client.get(base, headers=auth_headers).status_code == 200
        assert client.delete(base, headers=auth_headers).status_code == 204

    def test_list_returns_only_own_alerts(
        self, client, auth_headers, other_headers, user_alert
    ):
        mine = client.get("/price-alerts/", headers=auth_headers).json()["data"]
        theirs = client.get("/price-alerts/", headers=other_headers).json()["data"]
        assert [a["id"] for a in mine] == [user_alert["id"]]
        assert theirs == []


# ============================================================================
# Another user's alert
# ============================================================================


class TestOtherUsersAlert:
    @pytest.mark.parametrize(
        "method,suffix",
        [("get", ""), ("delete", "")],
    )
    def test_is_not_found(self, client, other_headers, user_alert, method, suffix):
        response = getattr(client, method)(
            f"/price-alerts/{user_alert['id']}{suffix}", headers=other_headers
        )
        assert response.status_code == 404

    def test_cannot_update(self, client, other_headers, user_alert):
        response = client.put(
            f"/price-alerts/{user_alert['id']}",
            json=_max_price_update(user_alert["id"], 1),
            headers=other_headers,
        )
        assert response.status_code == 404

    def test_cannot_list_by_user_id(
        self, client, other_headers, sample_user, user_alert
    ):
        response = client.get(
            f"/price-alerts/user/{sample_user.id}", headers=other_headers
        )
        assert response.status_code == 403


# ============================================================================
# Admin (superuser) and the Celery service user (staff)
# ============================================================================


class TestAdmin:
    def test_my_alerts_lists_only_own_alerts(
        self, client, superuser_auth_headers, user_alert
    ):
        listed = client.get("/price-alerts/", headers=superuser_auth_headers).json()[
            "data"
        ]
        assert user_alert["id"] not in [a["id"] for a in listed]

    def test_lists_and_reads_every_alert(
        self, client, superuser_auth_headers, user_alert
    ):
        listed = client.get(
            "/price-alerts/", params={"scope": "all"}, headers=superuser_auth_headers
        ).json()["data"]
        assert user_alert["id"] in [a["id"] for a in listed]
        response = client.get(
            f"/price-alerts/{user_alert['id']}", headers=superuser_auth_headers
        )
        assert response.status_code == 200


class TestServiceUser:
    """The scrapers authenticate as a staff user (CELERY_WORKER_USERNAME)."""

    def test_lists_every_active_alert(self, client, service_headers, user_alert):
        # scrapers ApiClient.get_active_price_alerts
        listed = client.get(
            "/price-alerts/",
            params={"limit": 100, "scope": "all"},
            headers=service_headers,
        ).json()["data"]
        assert user_alert["id"] in [a["id"] for a in listed]


class TestPublicListingData:
    def test_regular_user_can_read(self, client, auth_headers, sample_product):
        assert client.get("/products/", headers=auth_headers).status_code == 200
        assert client.get("/source-websites/", headers=auth_headers).status_code == 200

    def test_regular_user_cannot_write_products(
        self, client, auth_headers, sample_product
    ):
        response = client.delete(f"/products/{sample_product.id}", headers=auth_headers)
        assert response.status_code == 403
