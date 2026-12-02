"""The metadata chain (Phase 6, slice 6e-1b, docs/plan/phase-6-books-on-demand.md).

BrasilAPI knows Brazilian editions best (with a Portuguese synopsis) but
answers "unknown" for imported books; Open Library knows those. The second
source is asked when the first does not know the ISBN or is down.
"""

from src.app.catalog.entities import BookMetadata
from src.app.catalog.ports import BookMetadataGateway, BookMetadataUnavailableError


class FallbackBookMetadata(BookMetadataGateway):
    """``first``, then ``second`` when ``first`` does not know the book."""

    def __init__(self, first: BookMetadataGateway, second: BookMetadataGateway):
        self.first = first
        self.second = second

    def fetch(self, isbn13: str) -> BookMetadata | None:
        try:
            book = self.first.fetch(isbn13)
        except BookMetadataUnavailableError as first_down:
            # The first source might know it: "unknown" would be a guess.
            book = self.second.fetch(isbn13)
            if book is None:
                raise first_down
            return book
        return book if book is not None else self.second.fetch(isbn13)
