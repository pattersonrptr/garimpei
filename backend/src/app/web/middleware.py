"""The app-wide middleware: CORS for the local front ends and the request log."""

import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from src.config.logging_config import get_logger

logger = get_logger(__name__)


async def log_requests_middleware(request: Request, call_next):
    """
    Log all HTTP requests with timing information.

    Logs:
    - Incoming request method and path
    - Response status code and duration
    - Errors with stack traces

    Args:
        request: FastAPI Request object
        call_next: Next middleware in chain

    Returns:
        Response object from next middleware
    """
    start_time = time.time()

    # Log incoming request
    logger.info(
        f"→ Request: {request.method} {request.url.path}",
        extra={
            "method": request.method,
            "path": request.url.path,
            "client_host": request.client.host if request.client else None,
        },
    )

    # Process request
    try:
        response = await call_next(request)
        duration_ms = (time.time() - start_time) * 1000

        # Log response
        log_level = logger.info if response.status_code < 400 else logger.error
        log_level(
            f"← Response: {request.method} {request.url.path} - {response.status_code} ({duration_ms:.2f}ms)",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        logger.exception(
            f"✗ Error: {request.method} {request.url.path} ({duration_ms:.2f}ms): {str(e)}",
            extra={
                "method": request.method,
                "path": request.url.path,
                "duration_ms": duration_ms,
            },
        )
        raise


def setup_cors(app: FastAPI) -> None:
    """
    Configure CORS middleware for the application.

    Allows requests from localhost development servers on ports 3000.
    In production, this should be configured with specific origins.

    Args:
        app: FastAPI application instance
    """
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            # Legacy CRA frontend (port 3000)
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            # New Vite frontend (port 5173 default, 5174 fallback)
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
            # Production Docker frontend (nginx on port 80)
            "http://localhost",
            "http://localhost:80",
            "http://127.0.0.1",
            "http://127.0.0.1:80",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def setup_middleware(app: FastAPI) -> None:
    """
    Register all middleware for the application.

    Middleware execution order (LIFO - Last In, First Out):
    1. Request/Response logging
    2. CORS (first registered, executes first on request)

    Args:
        app: FastAPI application instance
    """
    # CORS middleware (executes first on request)
    setup_cors(app)

    # Request logging middleware
    app.middleware("http")(log_requests_middleware)
