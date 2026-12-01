import pytest

from src.scripts.fixtures import get_fixtures


@pytest.mark.parametrize("paused", ["olx", "mercado_livre"])
def test_a_paused_store_starts_inactive_in_a_new_dev_database(paused):
    """OLX and Mercado Livre are paused: searches must not run on them."""
    stores = {store["name"]: store for store in get_fixtures()["source_websites"]}

    assert stores[paused]["is_active"] is False
