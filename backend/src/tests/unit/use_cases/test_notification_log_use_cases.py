"""
Unit tests for NotificationLog use cases.

Tests CRUD use cases and SendPriceAlertNotificationUseCase with mocked repos + email service.
"""

from datetime import UTC, datetime
from unittest.mock import MagicMock

from src.app.accounts.entities import User as UserEntity
from src.app.alerts.entities import Listing
from src.app.alerts.entities import NotificationLog as NotificationLogEntity
from src.app.alerts.entities import PriceAlert as PriceAlertEntity
from src.app.alerts.use_cases import (
    CreateNotificationLogUseCase,
    DeleteNotificationLogUseCase,
    GetNotificationLogByIdUseCase,
    GetNotificationLogsByPriceAlertIdUseCase,
    ListNotificationLogsUseCase,
)
from src.app.stores.entities import Store

# ============================================================================
# Helpers
# ============================================================================


def make_notification_log(**overrides):
    defaults = {
        "id": 1,
        "price_alert_id": 10,
        "user_id": 1,
        "product_id": 100,
        "email_to": "user@example.com",
        "subject": "🎯 Oportunidade! iPhone 13",
        "status": "sent",
        "error_message": None,
        "sent_at": datetime(2024, 1, 1, tzinfo=UTC),
        "created_at": datetime(2024, 1, 1, tzinfo=UTC),
    }
    defaults.update(overrides)
    return NotificationLogEntity(**defaults)


def make_price_alert(**overrides):
    defaults = {
        "id": 10,
        "search_term": "iPhone 13",
        "max_price": 2500.00,
        "is_active": True,
        "frequency_minutes": 60,
        "user_id": 1,
        "search_config_id": 5,
        "source_website_ids": [1, 2],
        "created_at": datetime(2024, 1, 1, tzinfo=UTC),
        "updated_at": datetime(2024, 1, 1, tzinfo=UTC),
    }
    defaults.update(overrides)
    return PriceAlertEntity(**defaults)


def make_listing(**overrides):
    defaults = {
        "id": 100,
        "url": "https://example.com/product/1",
        "title": "iPhone 13 128GB",
        "store_id": 1,
        "price": 2000.00,
        "condition": "undetermined",
        "is_available": True,
    }
    defaults.update(overrides)
    return Listing(**defaults)


def make_user(**overrides):
    defaults = {
        "id": 1,
        "username": "testuser",
        "email": "user@example.com",
        "hashed_password": "hashed",
        "is_active": True,
    }
    defaults.update(overrides)
    return UserEntity(**defaults)


def make_source_website(**overrides):
    defaults = {
        "id": 1,
        "name": "Mercado Livre",
        "base_url": "https://www.mercadolivre.com.br",
        "is_active": True,
    }
    defaults.update(overrides)
    return Store(**defaults)


# ============================================================================
# CRUD Use Cases
# ============================================================================


class TestCreateNotificationLogUseCase:
    def test_execute_creates_and_returns_entity(self):
        repo = MagicMock()
        log = make_notification_log(id=None)
        created = make_notification_log(id=1)
        repo.create.return_value = created

        result = CreateNotificationLogUseCase(repo).execute(log)

        repo.create.assert_called_once_with(log)
        assert result.id == 1

    def test_execute_returns_entity_with_generated_id(self):
        repo = MagicMock()
        log = make_notification_log(id=None)
        repo.create.return_value = make_notification_log(id=42)

        result = CreateNotificationLogUseCase(repo).execute(log)
        assert result.id == 42


class TestGetNotificationLogByIdUseCase:
    def test_execute_returns_entity_when_found(self):
        repo = MagicMock()
        repo.get_by_id.return_value = make_notification_log(id=1)

        result = GetNotificationLogByIdUseCase(repo).execute(1)

        assert result is not None
        assert result.id == 1

    def test_execute_returns_none_when_not_found(self):
        repo = MagicMock()
        repo.get_by_id.return_value = None

        result = GetNotificationLogByIdUseCase(repo).execute(999)
        assert result is None


class TestGetNotificationLogsByPriceAlertIdUseCase:
    def test_execute_returns_list_of_entities(self):
        repo = MagicMock()
        logs = [make_notification_log(id=1), make_notification_log(id=2)]
        repo.get_by_price_alert_id.return_value = logs

        result = GetNotificationLogsByPriceAlertIdUseCase(repo).execute(10)

        assert len(result) == 2
        repo.get_by_price_alert_id.assert_called_once_with(10)

    def test_execute_returns_empty_list_when_no_logs(self):
        repo = MagicMock()
        repo.get_by_price_alert_id.return_value = []

        result = GetNotificationLogsByPriceAlertIdUseCase(repo).execute(999)
        assert result == []


class TestListNotificationLogsUseCase:
    def test_execute_returns_paginated_results(self):
        repo = MagicMock()
        logs = [make_notification_log(id=1)]
        repo.get_all.return_value = (logs, 1)

        result_logs, total = ListNotificationLogsUseCase(repo).execute(
            limit=10, offset=0
        )

        assert len(result_logs) == 1
        assert total == 1

    def test_execute_passes_pagination_params(self):
        repo = MagicMock()
        repo.get_all.return_value = ([], 0)

        ListNotificationLogsUseCase(repo).execute(
            limit=5, offset=10, sort_by="sent_at", sort_order="asc"
        )

        repo.get_all.assert_called_once_with(
            limit=5, offset=10, sort_by="sent_at", sort_order="asc"
        )


class TestDeleteNotificationLogUseCase:
    def test_execute_returns_true_when_deleted(self):
        repo = MagicMock()
        repo.delete.return_value = True

        result = DeleteNotificationLogUseCase(repo).execute(1)
        assert result is True

    def test_execute_returns_false_when_not_found(self):
        repo = MagicMock()
        repo.delete.return_value = False

        result = DeleteNotificationLogUseCase(repo).execute(999)
        assert result is False
