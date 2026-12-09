from dataclasses import dataclass, field
from datetime import UTC, date, datetime


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass(kw_only=True)
class Store:
    """A store whose offers are collected (an e-commerce site or marketplace)."""

    id: int | None = None
    name: str
    base_url: str
    is_active: bool = True
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)


@dataclass(frozen=True, kw_only=True)
class StoreRunState:
    """What the daily collection remembers about a store between runs."""

    last_run: date | None = None
    last_blocked: date | None = None
    paused_until: date | None = None
    failed_on: date | None = None
    failed_attempts: int = 0
    last_offer_count: int | None = None
    last_error: str | None = None
