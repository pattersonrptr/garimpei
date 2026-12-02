"""The cover chain (Phase 6, decision 7): BrasilAPI's cover first, then Open
Library's, for new books and for the books already in the catalog."""

from src.app.catalog.covers import BookMetadataWithCover, FillMissingCoversUseCase
from src.app.catalog.entities import BookMetadata
from src.app.catalog.ports import BookCovers, BookMetadataGateway, CoverSource

ISBN13 = "9788535914849"
BRASILAPI_COVER = "https://brasilapi.example/1984.jpg"
OPEN_LIBRARY_COVER = f"https://covers.openlibrary.org/b/isbn/{ISBN13}-M.jpg"


def a_book(cover_url=None):
    return BookMetadata(
        isbn13=ISBN13, title="1984", authors=("George Orwell",), cover_url=cover_url
    )


class FixedMetadata(BookMetadataGateway):
    def __init__(self, book):
        self.book = book

    def fetch(self, isbn13):
        return self.book


class CoversByIsbn(CoverSource):
    def __init__(self, covers):
        self.covers, self.asked = dict(covers), []

    def cover_for(self, isbn13):
        self.asked.append(isbn13)
        return self.covers.get(isbn13)


class InMemoryCovers(BookCovers):
    def __init__(self, books):
        self.books = dict(books)  # id -> (isbn13, cover_url)

    def books_without_cover(self):
        return [(i, isbn) for i, (isbn, cover) in self.books.items() if not cover]

    def set_cover(self, book_id, url):
        isbn, _ = self.books[book_id]
        self.books[book_id] = (isbn, url)


class TestBookMetadataWithCover:
    def test_keeps_the_cover_brasilapi_has(self):
        covers = CoversByIsbn({ISBN13: OPEN_LIBRARY_COVER})
        metadata = BookMetadataWithCover(FixedMetadata(a_book(BRASILAPI_COVER)), covers)

        assert metadata.fetch(ISBN13).cover_url == BRASILAPI_COVER
        assert covers.asked == []

    def test_asks_the_next_source_when_brasilapi_has_no_cover(self):
        covers = CoversByIsbn({ISBN13: OPEN_LIBRARY_COVER})
        metadata = BookMetadataWithCover(FixedMetadata(a_book()), covers)

        book = metadata.fetch(ISBN13)

        assert book.cover_url == OPEN_LIBRARY_COVER
        assert book.title == "1984"

    def test_a_book_no_source_has_a_cover_for_still_comes_back(self):
        metadata = BookMetadataWithCover(FixedMetadata(a_book()), CoversByIsbn({}))

        book = metadata.fetch(ISBN13)

        assert book.title == "1984"
        assert book.cover_url is None

    def test_an_unknown_book_does_not_ask_for_a_cover(self):
        covers = CoversByIsbn({ISBN13: OPEN_LIBRARY_COVER})

        assert BookMetadataWithCover(FixedMetadata(None), covers).fetch(ISBN13) is None
        assert covers.asked == []


class TestFillMissingCovers:
    def test_fills_the_books_without_a_cover_that_the_source_has(self):
        books = InMemoryCovers(
            {
                1: (ISBN13, None),
                2: ("9788532530271", "https://already/has.jpg"),
                3: ("9786555321449", None),
            }
        )
        covers = CoversByIsbn({ISBN13: OPEN_LIBRARY_COVER})

        report = FillMissingCoversUseCase(books, covers).execute()

        assert books.books[1] == (ISBN13, OPEN_LIBRARY_COVER)
        assert books.books[2] == ("9788532530271", "https://already/has.jpg")
        assert books.books[3] == ("9786555321449", None)
        assert covers.asked == [ISBN13, "9786555321449"]
        assert (report.filled, report.still_missing) == (1, 1)
