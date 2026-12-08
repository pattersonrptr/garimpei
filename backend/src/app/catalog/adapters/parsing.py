"""Small readers for loosely typed JSON from book sources (Open Library)."""

import re

_YEAR = re.compile(r"\b(\d{4})\b")


def text(value: object) -> str | None:
    """A non-empty stripped string, else None."""
    return value.strip() or None if isinstance(value, str) else None


def year(date: object) -> int | None:
    """The first four-digit year in a free-form date ("Nov 14, 2016")."""
    match = _YEAR.search(date) if isinstance(date, str) else None
    return int(match.group(1)) if match else None
