"""The metadata chain (6e-1b): BrasilAPI first, Open Library when BrasilAPI
does not know the ISBN (imported books) or is down, and for the fields
BrasilAPI leaves empty (thin CBL records: no author, year or cover)."""

import pytest

from src.app.catalog.entities import BookMetadata
from src.app.catalog.metadata import FallbackBookMetadata
from src.app.catalog.ports import BookMetadataGateway, BookMetadataUnavailableError

ISBN13 = "9780316037709"


class Source(BookMetadataGateway):
    def __init__(self, title=None, down=False, **fields):
        self.title, self.down, self.fields, self.asked = title, down, fields, []

    def fetch(self, isbn13):
        self.asked.append(isbn13)
        if self.down:
            raise BookMetadataUnavailableError("down")
        if self.title is None:
            return None
        return BookMetadata(isbn13=isbn13, title=self.title, **self.fields)


COMPLETE = {
    "authors": ("Kevin Mitnick",),
    "publisher": "Little, Brown",
    "year": 2011,
    "page_count": 432,
    "cover_url": "https://example.com/brasilapi.jpg",
}


def test_a_complete_book_from_the_first_source_wins_without_asking_the_second():
    first = Source("From BrasilAPI", **COMPLETE)
    second = Source("From Open Library")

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


def test_empty_fields_of_the_first_source_come_from_the_second():
    """Dom Casmurro (L&PM): CBL sends title and publisher only."""
    first = Source("DOM CASMURRO", publisher="Lpm Editores")
    second = Source(
        "Dom Casmurro",
        authors=("Machado de Assis",),
        publisher="L&PM",
        year=2002,
        page_count=256,
        cover_url="https://covers.openlibrary.org/b/id/10558903-M.jpg",
    )

    book = FallbackBookMetadata(first, second).fetch(ISBN13)

    assert book.authors == ("Machado de Assis",)
    assert book.year == 2002
    assert book.page_count == 256
    assert book.cover_url == "https://covers.openlibrary.org/b/id/10558903-M.jpg"


def test_fields_the_first_source_has_are_kept():
    first = Source("DOM CASMURRO", publisher="Lpm Editores", synopsis="Bentinho...")
    second = Source(
        "Dom Casmurro",
        subtitle="Romance",
        publisher="L&PM",
        synopsis="Bentinho and Capitu",
        authors=("Machado de Assis",),
    )

    book = FallbackBookMetadata(first, second).fetch(ISBN13)

    assert book.title == "DOM CASMURRO"
    assert book.publisher == "Lpm Editores"
    assert book.synopsis == "Bentinho..."


def test_the_synopsis_never_comes_from_the_second_source():
    """BrasilAPI's synopsis is in Portuguese; Open Library's would not be."""
    first = Source("DOM CASMURRO")
    second = Source("Dom Casmurro", synopsis="An English blurb")

    assert FallbackBookMetadata(first, second).fetch(ISBN13).synopsis is None


def test_a_thin_book_stays_as_it_is_when_the_second_source_is_down():
    first = Source("DOM CASMURRO", publisher="Lpm Editores")

    book = FallbackBookMetadata(first, Source(down=True)).fetch(ISBN13)

    assert book.title == "DOM CASMURRO"
    assert book.authors == ()


def test_a_thin_book_stays_as_it_is_when_the_second_source_does_not_know_it():
    first = Source("DOM CASMURRO", publisher="Lpm Editores")

    book = FallbackBookMetadata(first, Source()).fetch(ISBN13)

    assert book.title == "DOM CASMURRO"
    assert book.publisher == "Lpm Editores"
