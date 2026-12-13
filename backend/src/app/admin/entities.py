"""The admin summary: the platform's numbers at a glance."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Counts:
    total: int
    active: int


@dataclass(frozen=True, kw_only=True)
class AdminSummary:
    users: Counts
    alerts: Counts
    products: int
    stores: Counts
