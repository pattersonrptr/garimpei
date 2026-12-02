"""The cover chain (Phase 6, decision 7, docs/plan/phase-6-books-on-demand.md).

A book's cover comes from its metadata source first (BrasilAPI); when that has
none, from the next CoverSource (Open Library). Store images come later, with
the offers (6d-2).
"""

from dataclasses import dataclass, replace

from src.app.catalog.entities import BookMetadata
from src.app.catalog.ports import BookCovers, BookMetadataGateway, CoverSource


class BookMetadataWithCover(BookMetadataGateway):
    """A metadata source whose books without a cover ask ``covers`` for one."""

    def __init__(self, metadata: BookMetadataGateway, covers: CoverSource):
        self.metadata = metadata
        self.covers = covers

    def fetch(self, isbn13: str) -> BookMetadata | None:
        book = self.metadata.fetch(isbn13)
        if book is None or book.cover_url:
            return book
        return replace(book, cover_url=self.covers.cover_for(isbn13))


@dataclass(frozen=True)
class CoverReport:
    filled: int = 0
    still_missing: int = 0


class FillMissingCoversUseCase:
    """Give every book in the catalog without a cover the one ``covers`` has."""

    def __init__(self, books: BookCovers, covers: CoverSource):
        self.books = books
        self.covers = covers

    def execute(self) -> CoverReport:
        filled = missing = 0
        for book_id, isbn13 in self.books.books_without_cover():
            url = self.covers.cover_for(isbn13)
            if url:
                self.books.set_cover(book_id, url)
                filled += 1
            else:
                missing += 1
        return CoverReport(filled=filled, still_missing=missing)
