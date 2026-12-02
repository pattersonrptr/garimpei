"""The metadata chain (6e-1b): BrasilAPI first, Open Library when BrasilAPI
does not know the ISBN (imported books) or is down."""

import pytest

from src.app.catalog.entities import BookMetadata
from src.app.catalog.metadata import FallbackBookMetadata
from src.app.catalog.ports import BookMetadataGateway, BookMetadataUnavailableError

ISBN13 = "9780316037709"


class Source(BookMetadataGateway):
    def __init__(self, title=None, down=False):
        self.title, self.down, self.asked = title, down, []

    def fetch(self, isbn13):
        self.asked.append(isbn13)
        if self.down:
            raise BookMetadataUnavailableError("down")
        if self.title is None:
            return None
        return BookMetadata(isbn13=isbn13, title=self.title)


def test_the_first_source_that_knows_the_book_wins():
    first, second = Source("From BrasilAPI"), Source("From Open Library")

    book = FallbackBookMetadata(first, second).fetch(ISBN13)

    assert book.title == "From BrasilAPI"
    assert second.asked == []


def test_a_book_the_first_source_does_not_know_comes_from_the_second():
    book = FallbackBookMetadata(Source(), Source("From Open Library")).fetch(ISBN13)

    assert book.title == "From Open Library"


def test_a_book_no_source_knows_is_none():
    assert FallbackBookMetadata(Source(), Source()).fetch(ISBN13) is None


def test_the_second_source_answers_when_the_first_is_down():
    chain = FallbackBookMetadata(Source(down=True), Source("From Open Library"))

    assert chain.fetch(ISBN13).title == "From Open Library"


def test_unknown_to_the_second_while_the_first_is_down_is_unavailable_not_none():
    """BrasilAPI might know it: try again later instead of saying unknown."""
    chain = FallbackBookMetadata(Source(down=True), Source())

    with pytest.raises(BookMetadataUnavailableError):
        chain.fetch(ISBN13)


def test_both_down_is_unavailable():
    chain = FallbackBookMetadata(Source(down=True), Source(down=True))

    with pytest.raises(BookMetadataUnavailableError):
        chain.fetch(ISBN13)
