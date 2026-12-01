"""Loads every ORM model on the first import of ``src.app``.

SQLAlchemy resolves relationships between modules by class name, so every
model must be imported before the first query; Alembic's ``env.py`` and
``Base.metadata.create_all`` in the tests rely on it too. This is the one
registry of models.
"""

from src.app.accounts.persistence.models import User  # noqa: F401
from src.app.alerts.persistence.models import (
    NotificationLog,  # noqa: F401
    PriceAlert,  # noqa: F401
    price_alert_source_website,  # noqa: F401
)
from src.app.billing.persistence.models import (
    Plan,  # noqa: F401
    Subscription,  # noqa: F401
)
from src.app.catalog.persistence.models import (
    PriceHistory,  # noqa: F401
    Product,  # noqa: F401
)
from src.app.searches.persistence.models import (  # noqa: F401
    SavedSearch,  # noqa: F401
    SearchRun,  # noqa: F401
    search_config_source_website,
)
from src.app.stores.persistence.models import (
    Store,  # noqa: F401
)

__all__ = [
    "NotificationLog",
    "Plan",
    "PriceAlert",
    "price_alert_source_website",
    "PriceHistory",
    "Product",
    "SavedSearch",
    "search_config_source_website",
    "SearchRun",
    "Store",
    "Subscription",
    "User",
]
