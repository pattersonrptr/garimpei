"""Proxy support for the keyword scrapers: only a proxy of our own.

The proxy comes from the ``PROXY_*`` environment variables. Without it the
scraper connects directly. Free proxy lists are never used: they are unknown
servers that can read and change the traffic.

Usage in PlaywrightScraper::

    rotator = get_proxy_rotator()        # None without a configured proxy
    proxy_dict = rotator.next_proxy()    # Playwright-compatible dict
    rotator.report_failure(proxy_dict)   # logs the failure
"""

from __future__ import annotations

import logging
from typing import Any

from src.config.proxy import ProxyConfig, load_proxy_config

logger = logging.getLogger(__name__)


class PaidProxyRotator:
    """Wraps a single paid proxy from environment variables.

    No rotation — always returns the same proxy.  Never expires.
    """

    def __init__(self, config: ProxyConfig) -> None:
        self._config = config

    def next_proxy(self) -> dict[str, Any]:
        """Return the paid proxy dict for Playwright."""
        return self._config.to_playwright_proxy()

    def report_failure(self, proxy: dict[str, Any]) -> None:
        """Log the failure — can't rotate, nothing to remove."""
        logger.warning("Paid proxy failed: %s", proxy.get("server"))

    @property
    def pool_size(self) -> int:
        return 1

    @property
    def mode(self) -> str:
        return "paid"


def get_proxy_rotator() -> PaidProxyRotator | None:
    """The configured proxy, or None (``PROXY_ENABLED`` off or no server)."""
    config = load_proxy_config()
    if config is None:
        return None
    logger.info("Using the configured proxy: %s", config.server)
    return PaidProxyRotator(config)
