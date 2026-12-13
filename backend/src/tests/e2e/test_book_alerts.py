"""Book alerts end to end (Phase 4c): create an alert on a book by ISBN, then
an offer for that book at or under the price sends the e-mail. Since 6g-2
every alert is on a book: the API refuses one without."""

from unittest.mock import MagicMock

import pytest

from src.app.alerts import wiring as alerts_wiring
from src.app.alerts.entities import MailResult
from src.app.alerts.persistence.models import NotificationLog as NotificationLogModel
from src.app.alerts.persistence.models import PriceAlert as PriceAlertModel
from src.app.catalog.entities import BookMetadata
from src.app.catalog.http.offer_controller import get_book_metadata_gateway
from src.app.catalog.ports import BookMetadataGateway
from src.main import app

ISBN13 = "9788535914849"
OTHER_ISBN13 = "9788535902778"  # check digit computed, not typed
TITLES = {ISBN13: "1984", OTHER_ISBN13: "Animal Farm"}


class StubMetadata(BookMetadataGateway):
    def fetch(self, isbn13):
        return BookMetadata(isbn13=isbn13, title=TITLES[isbn13], authors=("Orwell",))


@pytest.fixture
def email(monkeypatch):
    service = MagicMock()
    service.send_price_alert_email.return_value = MailResult(success=True)
    monkeypatch.setattr(alerts_wiring, "alert_mailer", lambda: service)
    app.dependency_overrides[get_book_metadata_gateway] = StubMetadata
    return service


def ingest(client, headers, store_id, price, condition="used", url=None, isbn=ISBN13):
    response = client.post(
        "/offers/",
        json={
            "data": {
                "type": "offers",
                "attributes": {
                    "isbn": isbn,
                    "source_website_id": store_id,
                    "url": url or f"https://store/{isbn}/{condition}/{price}",
                    "price": price,
                    "condition": condition,
                },
            }
        },
        headers=headers,
    )
    assert response.status_code in (200, 201), response.json()
    return response


def create_alert(client, headers, user_id, max_price, condition="used", isbn=ISBN13):
    return client.post(
        "/price-alerts/",
        json={
            "data": {
                "type": "price_alert",
                "attributes": {
                    "isbn": isbn,
                    "condition": condition,
                    "max_price": max_price,
                    "user_id": user_id,
                },
            }
        },
        headers=headers,
    )


@pytest.fixture
def book(client, staff_auth_headers, sample_store, email):
    """The book exists in the catalog with a used offer at R$ 28.50."""
    ingest(client, staff_auth_headers, sample_store.id, 28.5)


class TestCreateBookAlert:
    def test_creates_an_alert_on_the_book_without_a_search_config(
        self, client, auth_headers, sample_user, book, test_db
    ):
        response = create_alert(client, auth_headers, sample_user.id, 20)

        assert response.status_code == 201, response.json()
        attributes = response.json()["data"]["attributes"]
        assert attributes["search_term"] == "1984"
        assert attributes["condition"] == "used"
        assert attributes["canonical_product_id"] is not None
        assert attributes["source_website_ids"] == []
        # the old keyword scrapers must not start searching the title
        assert attributes["search_config_id"] is None

    def test_an_isbn_10_finds_the_same_book(
        self, client, auth_headers, sample_user, book
    ):
        response = create_alert(
            client, auth_headers, sample_user.id, 20, isbn="8535914846"
        )

        assert response.status_code == 201

    def test_condition_defaults_to_any(self, client, auth_headers, sample_user, book):
        response = create_alert(
            client, auth_headers, sample_user.id, 20, condition=None
        )

        assert response.json()["data"]["attributes"]["condition"] == "any"

    def test_an_offer_already_under_the_price_is_sent_at_once(
        self, client, auth_headers, sample_user, book, email
    ):
        create_alert(client, auth_headers, sample_user.id, 30)

        email.send_price_alert_email.assert_called_once()
        assert email.send_price_alert_email.call_args.kwargs["product_price"] == 28.5

    def test_unknown_book_is_404(self, client, auth_headers, sample_user, email):
        response = create_alert(
            client, auth_headers, sample_user.id, 20, isbn="9780000000002"
        )

        assert response.status_code == 404
        assert response.json()["errors"][0]["code"] == "BOOK_NOT_FOUND"

    def test_one_alert_per_book_and_condition(
        self, client, auth_headers, sample_user, book
    ):
        assert create_alert(client, auth_headers, sample_user.id, 20).status_code == 201
        again = create_alert(client, auth_headers, sample_user.id, 15)
        other_condition = create_alert(client, auth_headers, sample_user.id, 60, "new")

        assert again.status_code == 409
        assert again.json()["errors"][0]["code"] == "DUPLICATE_BOOK_ALERT"
        assert other_condition.status_code == 201

    def test_isbn_and_search_term_together_are_refused(
        self, client, auth_headers, sample_user, book
    ):
        response = client.post(
            "/price-alerts/",
            json={
                "data": {
                    "type": "price_alert",
                    "attributes": {
                        "isbn": ISBN13,
                        "search_term": "1984",
                        "max_price": 20,
                        "user_id": sample_user.id,
                    },
                }
            },
            headers=auth_headers,
        )

        assert response.status_code == 422


class TestIngestingOffersChecksBookAlerts:
    def test_an_offer_under_the_price_sends_the_email(
        self,
        client,
        auth_headers,
        staff_auth_headers,
        sample_user,
        sample_store,
        book,
        email,
        test_db,
    ):
        create_alert(client, auth_headers, sample_user.id, 20)
        email.send_price_alert_email.assert_not_called()  # R$ 28.50 is too much

        ingest(client, staff_auth_headers, sample_store.id, 19.9)

        email.send_price_alert_email.assert_called_once()
        sent = email.send_price_alert_email.call_args.kwargs
        assert sent["product_price"] == 19.9
        assert sent["to_email"] == sample_user.email
        assert test_db.query(NotificationLogModel).count() == 1

    def test_the_same_offer_is_not_sent_twice(
        self,
        client,
        auth_headers,
        staff_auth_headers,
        sample_user,
        sample_store,
        book,
        email,
    ):
        create_alert(client, auth_headers, sample_user.id, 20)
        ingest(
            client,
            staff_auth_headers,
            sample_store.id,
            19.9,
            url="https://s/a",
        )
        ingest(
            client,
            staff_auth_headers,
            sample_store.id,
            19.5,
            url="https://s/a",
        )

        assert email.send_price_alert_email.call_count == 1

    def test_an_offer_in_another_condition_is_ignored(
        self,
        client,
        auth_headers,
        staff_auth_headers,
        sample_user,
        sample_store,
        book,
        email,
    ):
        create_alert(client, auth_headers, sample_user.id, 20, condition="used")

        ingest(client, staff_auth_headers, sample_store.id, 15, condition="new")

        email.send_price_alert_email.assert_not_called()

    def test_a_paused_alert_sends_nothing(
        self,
        client,
        auth_headers,
        staff_auth_headers,
        sample_user,
        sample_store,
        book,
        email,
        test_db,
    ):
        create_alert(client, auth_headers, sample_user.id, 20)
        test_db.query(PriceAlertModel).update({"is_active": False})
        test_db.commit()

        ingest(client, staff_auth_headers, sample_store.id, 10)

        email.send_price_alert_email.assert_not_called()

    def test_a_deactivated_owner_gets_no_email(
        self,
        client,
        auth_headers,
        staff_auth_headers,
        sample_user,
        sample_store,
        book,
        email,
        test_db,
    ):
        create_alert(client, auth_headers, sample_user.id, 20)
        sample_user.is_active = False
        test_db.commit()

        ingest(client, staff_auth_headers, sample_store.id, 19.9)

        email.send_price_alert_email.assert_not_called()
        assert test_db.query(NotificationLogModel).count() == 0

    def test_a_reactivated_owner_hears_about_an_offer_collected_again(
        self,
        client,
        auth_headers,
        staff_auth_headers,
        sample_user,
        sample_store,
        book,
        email,
        test_db,
    ):
        create_alert(client, auth_headers, sample_user.id, 20)
        sample_user.is_active = False
        test_db.commit()
        ingest(client, staff_auth_headers, sample_store.id, 19.9, url="https://s/a")

        sample_user.is_active = True
        test_db.commit()
        ingest(client, staff_auth_headers, sample_store.id, 19.9, url="https://s/a")

        email.send_price_alert_email.assert_called_once()
        assert email.send_price_alert_email.call_args.kwargs["to_email"] == (
            sample_user.email
        )

    def test_an_alert_failure_does_not_fail_the_ingestion(
        self,
        client,
        auth_headers,
        staff_auth_headers,
        sample_user,
        sample_store,
        book,
        email,
    ):
        create_alert(client, auth_headers, sample_user.id, 20)
        email.send_price_alert_email.side_effect = RuntimeError("smtp down")

        response = ingest(client, staff_auth_headers, sample_store.id, 10)

        assert response.status_code == 201


def update_alert(client, headers, alert_id, **attributes):
    return client.put(
        f"/price-alerts/{alert_id}",
        json={
            "data": {"type": "price_alert", "id": alert_id, "attributes": attributes}
        },
        headers=headers,
    )


class TestAnAlertNeedsABook:
    """6g-2: the keyword path is closed; what is left of it goes in 6g-5."""

    def test_an_alert_without_a_book_is_refused(
        self, client, auth_headers, sample_user, sample_store, test_db
    ):
        response = client.post(
            "/price-alerts/",
            json={
                "data": {
                    "type": "price_alert",
                    "attributes": {
                        "search_term": "python fluente",
                        "max_price": 50,
                        "user_id": sample_user.id,
                        "frequency_minutes": 1440,
                        "source_website_ids": [sample_store.id],
                    },
                }
            },
            headers=auth_headers,
        )

        assert response.status_code == 422, response.json()
        error = response.json()["errors"][0]
        assert error["code"] == "MISSING_FIELD"
        assert error["source"]["pointer"] == "/data/attributes/isbn"
        assert test_db.query(PriceAlertModel).count() == 0

    def test_the_title_of_a_book_alert_cannot_be_changed(
        self, client, auth_headers, sample_user, book
    ):
        alert = create_alert(client, auth_headers, sample_user.id, 20).json()["data"]

        response = update_alert(
            client, auth_headers, alert["id"], search_term="Another title"
        )

        assert response.status_code == 422, response.json()
        error = response.json()["errors"][0]
        assert error["code"] == "INVALID_FIELD"
        assert error["source"]["pointer"] == "/data/attributes/search_term"
        shown = client.get(f"/price-alerts/{alert['id']}", headers=auth_headers)
        assert shown.json()["data"]["attributes"]["search_term"] == "1984"

    def test_a_keyword_alert_cannot_be_changed(
        self, client, auth_headers, sample_user, sample_store, add_keyword_alert
    ):
        alert = add_keyword_alert(sample_user.id, "python", [sample_store.id], 100)

        response = update_alert(client, auth_headers, alert["id"], max_price=50)

        assert response.status_code == 422, response.json()
        assert response.json()["errors"][0]["code"] == "KEYWORD_ALERT"
        shown = client.get(f"/price-alerts/{alert['id']}", headers=auth_headers)
        assert shown.json()["data"]["attributes"]["max_price"] == 100

    def test_a_keyword_alert_can_still_be_deleted(
        self, client, auth_headers, sample_user, sample_store, add_keyword_alert
    ):
        alert = add_keyword_alert(sample_user.id, "python", [sample_store.id])

        response = client.delete(f"/price-alerts/{alert['id']}", headers=auth_headers)

        assert response.status_code == 204


class TestChangingABookAlert:
    """Moved from the keyword alerts' tests (customer journey, ownership) in
    6g-2: the rules hold for every alert, and every alert is on a book now."""

    def test_a_user_cannot_create_an_alert_for_someone_else(
        self, client, auth_headers, sample_user, sample_superuser, book
    ):
        response = create_alert(client, auth_headers, sample_superuser.id, 20)

        assert response.status_code == 201, response.json()
        assert response.json()["data"]["attributes"]["user_id"] == sample_user.id

    def test_the_owner_can_change_the_price(
        self, client, auth_headers, sample_user, book
    ):
        alert = create_alert(client, auth_headers, sample_user.id, 20).json()["data"]

        response = update_alert(client, auth_headers, alert["id"], max_price=25)

        assert response.status_code == 200, response.json()
        assert response.json()["data"]["attributes"]["max_price"] == 25

    def test_raising_the_price_sends_an_offer_now_under_it(
        self, client, auth_headers, sample_user, book, email, test_db
    ):
        alert = create_alert(client, auth_headers, sample_user.id, 20).json()["data"]
        email.send_price_alert_email.assert_not_called()  # R$ 28.50 is too much

        response = update_alert(client, auth_headers, alert["id"], max_price=30)

        assert response.status_code == 200, response.json()
        email.send_price_alert_email.assert_called_once()
        assert (
            test_db.query(NotificationLogModel)
            .filter_by(price_alert_id=int(alert["id"]))
            .count()
            == 1
        )

    def test_an_offer_is_sent_once_even_after_a_change(
        self, client, auth_headers, sample_user, book, email
    ):
        alert = create_alert(client, auth_headers, sample_user.id, 30).json()["data"]

        update_alert(client, auth_headers, alert["id"], max_price=40)

        assert email.send_price_alert_email.call_count == 1

    def test_pausing_while_raising_the_price_sends_nothing(
        self, client, auth_headers, sample_user, book, email
    ):
        alert = create_alert(client, auth_headers, sample_user.id, 20).json()["data"]

        update_alert(client, auth_headers, alert["id"], is_active=False, max_price=30)

        email.send_price_alert_email.assert_not_called()

    def test_a_sent_offer_can_still_be_deleted(
        self,
        client,
        auth_headers,
        superuser_auth_headers,
        sample_user,
        book,
        email,
        test_db,
    ):
        create_alert(client, auth_headers, sample_user.id, 30)
        offer_id = test_db.query(NotificationLogModel).one().product_id

        response = client.delete(
            f"/products/{offer_id}", headers=superuser_auth_headers
        )

        assert response.status_code == 204, response.text
        logs = test_db.query(NotificationLogModel).all()
        assert len(logs) == 1  # the e-mail history is kept
        assert logs[0].product_id is None


class TestEditRespectsPlan:
    """Moved from the keyword alerts' tests in 6g-2 (editing an alert used to
    be a way around the plan)."""

    def test_cannot_edit_frequency_below_plan_minimum(
        self, client, auth_headers, sample_user, book
    ):
        alert = create_alert(client, auth_headers, sample_user.id, 20).json()["data"]

        response = update_alert(client, auth_headers, alert["id"], frequency_minutes=30)

        assert response.status_code == 403
        error = response.json()["errors"][0]
        assert error["code"] == "PLAN_LIMIT_REACHED"
        assert error["meta"] == {
            "limit": "min_frequency_minutes",
            "value": 360,
            "plan": "free",
        }

    def test_cannot_reactivate_beyond_the_alert_limit(
        self, client, auth_headers, staff_auth_headers, sample_user, sample_store, book
    ):
        ingest(client, staff_auth_headers, sample_store.id, 40, isbn=OTHER_ISBN13)
        paused = create_alert(client, auth_headers, sample_user.id, 20, "new")
        paused = paused.json()["data"]
        update_alert(client, auth_headers, paused["id"], is_active=False)
        for condition in ("used", "any"):
            create_alert(client, auth_headers, sample_user.id, 20, condition)
        create_alert(client, auth_headers, sample_user.id, 20, isbn=OTHER_ISBN13)

        response = update_alert(client, auth_headers, paused["id"], is_active=True)

        assert response.status_code == 403
        assert response.json()["errors"][0]["meta"]["limit"] == "max_active_alerts"

    def test_editing_price_only_is_not_blocked(
        self, client, auth_headers, sample_user, book
    ):
        alert = create_alert(client, auth_headers, sample_user.id, 20).json()["data"]

        response = update_alert(client, auth_headers, alert["id"], max_price=99)

        assert response.status_code == 200
