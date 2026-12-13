import argparse

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.app.accounts.persistence.models import User
from src.app.billing.persistence.models import Plan
from src.app.catalog.persistence.models import PriceHistory, Product
from src.app.infrastructure.database_config import SessionLocal
from src.app.stores.persistence.models import Store as StoreModel
from src.scripts.fixtures import get_fixtures

FIXTURE_DEPENDENCIES = {
    "all": [
        "plans",
        "source_websites",
        "users",
        "products",
        "price_history",
    ],
    "plans": [],
    "users": [],
    "source_websites": [],
    "products": ["source_websites"],
    "price_history": ["products"],
}

FIXTURE_INSERT_ORDER = [
    "plans",
    "source_websites",
    "users",
    "products",
    "price_history",
]


def resolve_dependencies(selected):
    resolved = set()

    def add_with_deps(fixture):
        if fixture not in resolved:
            for dep in FIXTURE_DEPENDENCIES.get(fixture, []):
                add_with_deps(dep)
            resolved.add(fixture)

    for f in selected:
        add_with_deps(f)
    # Returns the fixtures in the order they should be inserted
    return [f for f in FIXTURE_INSERT_ORDER if f in resolved]


def _upsert(db, model, rows):
    """Insert rows, skipping any that already exist (ON CONFLICT DO NOTHING)."""
    if not rows:
        return
    stmt = pg_insert(model.__table__).values(rows).on_conflict_do_nothing()
    db.execute(stmt)


def load_fixtures(selected_fixtures):
    db = SessionLocal()
    data = get_fixtures()
    try:
        if "plans" in selected_fixtures:
            _upsert(db, Plan, data.get("plans", []))

        if "source_websites" in selected_fixtures:
            _upsert(db, StoreModel, data["source_websites"])

        if "users" in selected_fixtures:
            _upsert(db, User, data.get("users", []))

        if "products" in selected_fixtures:
            _upsert(db, Product, data["products"])

        if "price_history" in selected_fixtures:
            _upsert(db, PriceHistory, data["price_history"])

        db.commit()
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load fixtures into the database.")
    parser.add_argument(
        "fixtures",
        nargs="+",
        choices=list(FIXTURE_DEPENDENCIES.keys()),
        help="Fixtures to be loaded (ex: users, source_websites, price_history, products)",
    )
    args = parser.parse_args()
    fixtures_to_load = resolve_dependencies(args.fixtures)
    print(f"Loading fixtures: {fixtures_to_load}")
    load_fixtures(fixtures_to_load)
    print("Fixtures loaded successfully.")
