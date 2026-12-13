"""A book to hang test alerts on: every price alert is on a book."""

from typing import cast

from src.app.catalog.persistence.models import CanonicalProduct as CanonicalProductModel


def add_book(db, title: str = "Duna") -> int:
    """Adds a book to the catalog and returns its id (flushed, not committed)."""
    book = CanonicalProductModel(category="book", title=title, attributes={})
    db.add(book)
    db.flush()
    return cast(int, book.id)
