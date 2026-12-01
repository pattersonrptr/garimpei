from src.scripts.fixtures import get_fixtures


def test_a_paused_store_starts_inactive_in_a_new_dev_database():
    """Mercado Livre is paused: searches must not run on it until it is back."""
    stores = {store["name"]: store for store in get_fixtures()["source_websites"]}

    assert stores["mercado_livre"]["is_active"] is False
