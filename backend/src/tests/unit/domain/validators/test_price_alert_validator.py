"""Unit tests for PriceAlertValidator."""

from unittest.mock import Mock

from src.app.alerts.entities import PriceAlert as PriceAlertEntity
from src.app.alerts.http.price_alert_schema import (
    PriceAlertAttributesForCreation,
    PriceAlertAttributesForUpdate,
    PriceAlertCreateRequest,
    PriceAlertResourceForCreation,
    PriceAlertResourceForUpdate,
    PriceAlertUpdateRequest,
)
from src.app.alerts.http.validators import PriceAlertValidator

# ============================================================================
# Helpers
# ============================================================================

ISBN13 = "9788535914849"


def make_create_request(**overrides) -> PriceAlertCreateRequest:
    attrs_data = {
        "isbn": overrides.pop("isbn", ISBN13),
        "max_price": overrides.pop("max_price", 2500.00),
        "user_id": overrides.pop("user_id", 1),
        "is_active": overrides.pop("is_active", True),
        "frequency_minutes": overrides.pop("frequency_minutes", 1440),
        "source_website_ids": overrides.pop("source_website_ids", []),
        **overrides,
    }
    attrs = PriceAlertAttributesForCreation(**attrs_data)
    return PriceAlertCreateRequest(
        data=PriceAlertResourceForCreation(type="price_alert", attributes=attrs)
    )


def make_update_request(**overrides) -> PriceAlertUpdateRequest:
    attrs = PriceAlertAttributesForUpdate(**overrides)
    return PriceAlertUpdateRequest(
        data=PriceAlertResourceForUpdate(type="price_alert", attributes=attrs)
    )


def make_price_alert_entity(**overrides) -> PriceAlertEntity:
    """A book alert, unless ``canonical_product_id=None`` makes it a keyword one."""
    defaults = {
        "id": 1,
        "search_term": "1984",
        "max_price": 2500.00,
        "is_active": True,
        "frequency_minutes": 1440,
        "user_id": 1,
        "source_website_ids": [],
        "canonical_product_id": 7,
        "condition": "any",
    }
    defaults.update(overrides)
    return PriceAlertEntity(**defaults)


def make_validator(existing: PriceAlertEntity | None = None, store_exists=True):
    """A validator whose book is in the catalog, with no alert on it yet;
    ``existing`` is the alert an update changes."""
    alerts = Mock()
    alerts.get_by_book_and_user_id.return_value = None
    alerts.get_by_id.return_value = (
        existing if existing is not None else make_price_alert_entity()
    )
    stores = Mock()
    stores.get_by_id.return_value = Mock() if store_exists else None
    books = Mock()
    books.find_by_isbn.return_value = Mock(id=7, title="1984")
    return PriceAlertValidator(alerts, stores, books)


# ============================================================================
# Tests: validate_create_request
# ============================================================================


class TestPriceAlertValidatorCreate:
    """Tests for PriceAlertValidator.validate_create_request"""

    def test_valid_create_request_returns_no_errors(self):
        errors = make_validator().validate_create_request(make_create_request())

        assert errors == []

    def test_create_with_invalid_type_returns_400(self):
        request = make_create_request()
        request.data.type = "price_alerts"

        errors = make_validator().validate_create_request(request)

        assert len(errors) == 1
        assert errors[0].code == "INVALID_TYPE"
        assert errors[0].status == "400"

    def test_create_without_isbn_returns_422(self):
        """6g-2: every alert is on a book; a search term alone is refused."""
        errors = make_validator().validate_create_request(
            make_create_request(isbn=None, search_term="python fluente")
        )

        assert len(errors) == 1
        assert errors[0].code == "MISSING_FIELD"
        assert errors[0].status == "422"
        assert errors[0].source["pointer"] == "/data/attributes/isbn"

    def test_create_with_negative_max_price_returns_422(self):
        errors = make_validator().validate_create_request(
            make_create_request(max_price=-100.0)
        )

        assert len(errors) >= 1
        assert any(e.code == "INVALID_FIELD" for e in errors)

    def test_create_with_negative_frequency_minutes_returns_422(self):
        errors = make_validator().validate_create_request(
            make_create_request(frequency_minutes=-10)
        )

        assert len(errors) >= 1
        assert any(e.code == "INVALID_FIELD" for e in errors)

    def test_create_with_nonexistent_source_website_returns_404(self):
        errors = make_validator(store_exists=False).validate_create_request(
            make_create_request(source_website_ids=[999])
        )

        assert len(errors) == 1
        assert errors[0].code == "SOURCE_WEBSITE_NOT_FOUND"


# ============================================================================
# Tests: validate_update_request
# ============================================================================


class TestPriceAlertValidatorUpdate:
    """Tests for PriceAlertValidator.validate_update_request"""

    def test_valid_update_request_returns_no_errors(self):
        errors = make_validator().validate_update_request(
            1, make_update_request(max_price=30.0)
        )

        assert errors == []

    def test_update_with_invalid_type_returns_400(self):
        request = make_update_request(max_price=30.0)
        request.data.type = "price_alerts"

        errors = make_validator().validate_update_request(1, request)

        assert len(errors) == 1
        assert errors[0].code == "INVALID_TYPE"

    def test_update_with_search_term_returns_422(self):
        """6g-2: a book alert's title comes from the book; it is not edited."""
        errors = make_validator().validate_update_request(
            1, make_update_request(search_term="Another title")
        )

        assert len(errors) == 1
        assert errors[0].code == "INVALID_FIELD"
        assert errors[0].status == "422"
        assert errors[0].source["pointer"] == "/data/attributes/search_term"

    def test_update_of_a_keyword_alert_returns_422(self):
        """6g-2: an alert without a book can only be deleted (6g-6 deletes
        the ones left)."""
        keyword_alert = make_price_alert_entity(
            search_term="python", canonical_product_id=None, condition=None
        )

        errors = make_validator(existing=keyword_alert).validate_update_request(
            1, make_update_request(max_price=30.0)
        )

        assert len(errors) == 1
        assert errors[0].code == "KEYWORD_ALERT"
        assert errors[0].status == "422"

    def test_update_with_negative_max_price_returns_422(self):
        errors = make_validator().validate_update_request(
            1, make_update_request(max_price=-50.0)
        )

        assert len(errors) >= 1
        assert any(e.code == "INVALID_FIELD" for e in errors)

    def test_update_with_negative_frequency_minutes_returns_422(self):
        errors = make_validator().validate_update_request(
            1, make_update_request(frequency_minutes=-5)
        )

        assert len(errors) >= 1
        assert any(e.code == "INVALID_FIELD" for e in errors)

    def test_update_with_nonexistent_source_website_returns_404(self):
        """
        Characterization (Nov 12, 2026): on update, a store id that does not
        exist gives 404 SOURCE_WEBSITE_NOT_FOUND pointing at the store ids.
        """
        errors = make_validator(store_exists=False).validate_update_request(
            1, make_update_request(source_website_ids=[999])
        )

        assert len(errors) == 1
        assert errors[0].code == "SOURCE_WEBSITE_NOT_FOUND"
        assert errors[0].status == "404"
        assert errors[0].source["pointer"] == "/data/attributes/source_website_ids"
