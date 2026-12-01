"""
Garimpei API: the FastAPI application's entry point.

Garimpei is a price comparator: stores' offers (new and used), price
history, a "good price / wait" verdict and alerts. The code is grouped by
domain module under ``src/app/<module>/`` (accounts, alerts, billing,
catalog, searches, stores, admin); ``src/app/web`` holds the app-wide
middleware, JSON:API error handlers and routes, ``src/app/composition.py``
connects modules through their ports, and ``src/app/infrastructure`` holds
the shared technical pieces (database session, text matching, e-mail sender).
"""

# ============================================================================
# STANDARD LIBRARY IMPORTS
# ============================================================================
import os

# ============================================================================
# THIRD-PARTY IMPORTS
# ============================================================================
from fastapi import FastAPI

from src.app.composition import compose
from src.app.web.errors import setup_exception_handlers
from src.app.web.middleware import setup_middleware
from src.app.web.routers import setup_routers
from src.config import settings

# ============================================================================
# APPLICATION IMPORTS
# ============================================================================
from src.config.logging_config import get_logger, setup_logging

# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================
# Initialize logging FIRST (before any other imports that might log)
setup_logging(
    app_name="product-tracker",
    log_level=settings.LOG_LEVEL,
    enable_console=True,
    enable_file=os.getenv("ENABLE_FILE_LOGGING", "true").lower() != "false",
    json_logs=settings.ENABLE_JSON_LOGS,
)

logger = get_logger(__name__)
logger.info(f"Starting Product Tracker API in {settings.ENVIRONMENT} mode")

# ============================================================================
# APPLICATION INITIALIZATION
# ============================================================================
app = FastAPI(
    title="Product Tracker API",
    description="REST API for tracking product prices across e-commerce platforms",
    version="1.0.0",
)

# ============================================================================
# MIDDLEWARE SETUP
# ============================================================================
# Register middleware in correct order (see src/app/web/middleware.py for execution order)
setup_middleware(app)

# ============================================================================
# ROUTER REGISTRATION
# ============================================================================
# Register all API endpoints, after connecting modules through their ports
compose()
setup_routers(app)

# ============================================================================
# EXCEPTION HANDLERS
# ============================================================================
# Register global exception handlers for JSON:API compliance
setup_exception_handlers(app)
