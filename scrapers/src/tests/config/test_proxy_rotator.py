"""Tests for src/config/proxy_rotator.py."""

from unittest.mock import patch

from src.config.proxy import ProxyConfig
from src.config.proxy_rotator import PaidProxyRotator, get_proxy_rotator

# ---------------------------------------------------------------------------
# PaidProxyRotator
# ---------------------------------------------------------------------------


class TestPaidProxyRotator:
    def _make_config(self) -> ProxyConfig:
        return ProxyConfig(
            server="http://proxy.example.com:8080",
            username="user",
            password="pass",
        )

    def test_mode(self):
        rotator = PaidProxyRotator(self._make_config())
        assert rotator.mode == "paid"

    def test_pool_size_always_one(self):
        rotator = PaidProxyRotator(self._make_config())
        assert rotator.pool_size == 1

    def test_next_proxy_returns_playwright_dict(self):
        rotator = PaidProxyRotator(self._make_config())
        proxy = rotator.next_proxy()
        assert proxy["server"] == "http://proxy.example.com:8080"
        assert proxy["username"] == "user"
        assert proxy["password"] == "pass"

    def test_next_proxy_always_same(self):
        rotator = PaidProxyRotator(self._make_config())
        assert rotator.next_proxy() == rotator.next_proxy()

    def test_report_failure_does_not_raise(self):
        rotator = PaidProxyRotator(self._make_config())
        proxy = rotator.next_proxy()
        rotator.report_failure(proxy)  # should not raise
        # Still returns same proxy — paid rotator can't remove it.
        assert rotator.pool_size == 1


# ---------------------------------------------------------------------------
# get_proxy_rotator
# ---------------------------------------------------------------------------


class TestGetProxyRotator:
    @patch("src.config.proxy_rotator.load_proxy_config")
    def test_returns_paid_when_env_set(self, mock_load):
        mock_load.return_value = ProxyConfig(
            server="http://paid:8080",
            username="u",
            password="p",
        )
        rotator = get_proxy_rotator()
        assert isinstance(rotator, PaidProxyRotator)
        assert rotator.mode == "paid"

    @patch("src.config.proxy_rotator.load_proxy_config", return_value=None)
    def test_no_proxy_is_used_without_an_own_proxy(self, mock_load):
        """Never a free proxy: unknown servers can read and change traffic."""
        assert get_proxy_rotator() is None
