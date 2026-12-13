"""Unit tests for PriceAlert Use Cases — SearchConfig linking logic (Issue #35)."""

from datetime import datetime
from unittest.mock import Mock

import pytest

from src.app.alerts.entities import PriceAlert as PriceAlertEntity
from src.app.alerts.use_cases import (
    DeletePriceAlertUseCase,
    GetPriceAlertByIdUseCase,
    GetPriceAlertsByUserIdUseCase,
    ListPriceAlertsUseCase,
    UpdatePriceAlertUseCase,
)
from src.app.searches.entities import SavedSearch

# ============================================================================
# Helpers
# ============================================================================


def make_price_alert_entity(**overrides):
    defaults = {
        "id": 1,
        "search_term": "iPhone 13",
        "max_price": 2500.00,
        "is_active": True,
        "frequency_minutes": 60,
        "user_id": 1,
        "search_config_id": 10,
        "source_website_ids": [1, 2],
        "created_at": datetime(2024, 1, 1),
        "updated_at": datetime(2024, 1, 1),
    }
    defaults.update(overrides)
    return PriceAlertEntity(**defaults)


def make_search_config_entity(**overrides):
    defaults = {
        "id": 10,
        "search_term": "iPhone 13",
        "is_active": True,
        "frequency_days": 1,
        "user_id": 1,
        "source_website_ids": [1, 2],
        "created_at": datetime(2024, 1, 1),
        "updated_at": datetime(2024, 1, 1),
    }
    defaults.update(overrides)
    return SavedSearch(**defaults)


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def mock_pa_repo():
    return Mock()


@pytest.fixture
def mock_sc_repo():
    return Mock()


# ============================================================================
# UpdatePriceAlertUseCase
# ============================================================================


class TestUpdatePriceAlertUseCase:
    """Since 6g-2 only book alerts are updated (the API refuses the others)."""

    def test_returns_none_when_alert_not_found(self, mock_pa_repo):
        """Returns None when the alert does not exist."""
        mock_pa_repo.get_by_id.return_value = None

        uc = UpdatePriceAlertUseCase(mock_pa_repo)
        result = uc.execute(999, make_price_alert_entity())

        assert result is None

    def test_book_alert_update_never_links_a_search_config(self, mock_pa_repo):
        """
        Characterization (Nov 12, 2026): a book alert has no SearchConfig.
        Even when its term changes, it is saved with search_config_id None.
        """
        existing = make_price_alert_entity(
            canonical_product_id=5, search_config_id=None, search_term="Dom Casmurro"
        )
        mock_pa_repo.get_by_id.return_value = existing
        changed = make_price_alert_entity(
            canonical_product_id=5, search_config_id=99, search_term="Memórias"
        )

        uc = UpdatePriceAlertUseCase(mock_pa_repo)
        uc.execute(1, changed)

        saved = mock_pa_repo.update.call_args.args[1]
        assert saved.search_config_id is None


# ============================================================================
# DeletePriceAlertUseCase
# ============================================================================


class TestDeletePriceAlertUseCase:
    """Soft delete; since 6g-5a no SearchConfig is cleaned up."""

    def test_deletes_the_alert(self, mock_pa_repo):
        mock_pa_repo.get_by_id.return_value = make_price_alert_entity()
        mock_pa_repo.delete.return_value = True

        result = DeletePriceAlertUseCase(mock_pa_repo).execute(1)

        assert result is True
        mock_pa_repo.delete.assert_called_once_with(1)

    def test_returns_false_when_alert_not_found(self, mock_pa_repo):
        """Returns False when the alert does not exist."""
        mock_pa_repo.get_by_id.return_value = None

        result = DeletePriceAlertUseCase(mock_pa_repo).execute(999)

        assert result is False
        mock_pa_repo.delete.assert_not_called()


# ============================================================================
# GetPriceAlertByIdUseCase (unchanged interface — sanity check)
# ============================================================================


class TestGetPriceAlertByIdUseCase:
    """Tests for GetPriceAlertByIdUseCase."""

    def test_returns_entity_when_found(self, mock_pa_repo):
        entity = make_price_alert_entity()
        mock_pa_repo.get_by_id.return_value = entity

        result = GetPriceAlertByIdUseCase(mock_pa_repo).execute(1)

        assert result == entity

    def test_returns_none_when_not_found(self, mock_pa_repo):
        mock_pa_repo.get_by_id.return_value = None

        result = GetPriceAlertByIdUseCase(mock_pa_repo).execute(999)

        assert result is None


# ============================================================================
# GetPriceAlertsByUserIdUseCase (unchanged — sanity check)
# ============================================================================


class TestGetPriceAlertsByUserIdUseCase:
    """Tests for GetPriceAlertsByUserIdUseCase."""

    def test_returns_list(self, mock_pa_repo):
        entity = make_price_alert_entity()
        mock_pa_repo.get_by_user_id.return_value = [entity]

        result = GetPriceAlertsByUserIdUseCase(mock_pa_repo).execute(1)

        assert result == [entity]


# ============================================================================
# ListPriceAlertsUseCase (unchanged — sanity check)
# ============================================================================


class TestListPriceAlertsUseCase:
    """Tests for ListPriceAlertsUseCase."""

    def test_returns_paginated_result(self, mock_pa_repo):
        entity = make_price_alert_entity()
        mock_pa_repo.get_all.return_value = ([entity], 1)

        result, total = ListPriceAlertsUseCase(mock_pa_repo).execute(limit=10, offset=0)

        assert total == 1
        assert result == [entity]
