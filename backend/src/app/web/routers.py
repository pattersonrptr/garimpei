"""Every module's router, registered on the app."""

from fastapi import FastAPI

from src.app.accounts.http.auth_controller import (
    auth_router as auth_controller,
)
from src.app.accounts.http.user_controller import (
    router as user_controller,
)
from src.app.admin.http.admin_controller import (
    router as admin_controller,
)
from src.app.alerts.http.my_alerts_controller import (
    router as my_alerts_controller,
)
from src.app.alerts.http.notification_log_controller import (
    router as notification_log_controller,
)
from src.app.alerts.http.price_alert_controller import (
    router as price_alert_controller,
)
from src.app.billing.http.plan_controller import (
    router as plan_controller,
)
from src.app.billing.http.subscription_controller import (
    router as subscription_controller,
)
from src.app.catalog.http.book_controller import (
    router as book_controller,
)
from src.app.catalog.http.offer_controller import (
    router as offer_controller,
)
from src.app.catalog.http.price_history_controller import (
    router as price_history_controller,
)
from src.app.catalog.http.product_controller import (
    router as product_controller,
)
from src.app.searches.http.saved_search_controller import (
    router as search_config_controller,
)
from src.app.searches.http.search_run_controller import (
    router as search_execution_log_controller,
)
from src.app.stores.http.run_state_controller import (
    router as store_run_state_controller,
)
from src.app.stores.http.store_controller import (
    router as source_website_controller,
)


def setup_routers(app: FastAPI) -> None:
    """
    Register all API routers for the application.

    Current routes:
    - /auth: Authentication endpoints (login, token refresh)
    - /users: User management endpoints (CRUD operations)
    - /products: Product tracking endpoints (CRUD operations)
    - /offers: Offer ingestion by ISBN for collectors
    - /books: Public book pages (search, offers, daily lows), no login
    - /source-websites: Source website management endpoints (CRUD operations)
    - /price-histories: Price history tracking endpoints
    - /price-alerts: Price alert management endpoints (CRUD + notify)
    - /notification-logs: Notification log management endpoints
    - /search-configs: Search configuration management
    - /search-execution-logs: Search execution log management

    Args:
        app: FastAPI application instance
    """
    app.include_router(admin_controller)
    app.include_router(auth_controller)
    app.include_router(plan_controller)
    app.include_router(subscription_controller)
    app.include_router(user_controller)
    app.include_router(product_controller)
    app.include_router(offer_controller)
    app.include_router(book_controller)
    app.include_router(source_website_controller)
    app.include_router(store_run_state_controller)
    app.include_router(price_history_controller)
    app.include_router(price_alert_controller)
    app.include_router(my_alerts_controller)
    app.include_router(notification_log_controller)
    app.include_router(search_config_controller)
    app.include_router(search_execution_log_controller)
