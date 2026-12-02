"""OpenLibraryBooks against a fake HTTP client (no network): book metadata
for ISBNs BrasilAPI does not know, such as imported books (6e-1b)."""

import pytest
import requests

from src.app.catalog.adapters.open_library_books import BASE_URL, OpenLibraryBooks
from src.app.catalog.ports import BookMetadataUnavailableError

ISBN13 = "9780316037709"

# Shape of a real answer from
# https://openlibrary.org/api/books?bibkeys=ISBN:9780316037709&format=json&jscmd=data
EDITION = {
    "title": "Ghost in the wires",
    "subtitle": "my adventures as the world's most wanted hacker",
    "authors": [
        {
            "url": "http://openlibrary.org/authors/OL2737351A/Kevin_D._Mitnick",
            "name": "Kevin D. Mitnick",
        }
    ],
    "number_of_pages": 413,
    "publishers": [{"name": "Little, Brown and Company"}],
    "publish_date": "2011",
    "notes": "Includes index.",
    "cover": {
        "small": "https://covers.openlibrary.org/b/id/7090206-S.jpg",
        "medium": "https://covers.openlibrary.org/b/id/7090206-M.jpg",
        "large": "https://covers.openlibrary.org/b/id/7090206-L.jpg",
    },
}


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code, self._payload = status_code, payload

    def json(self):
        return self._payload


class FakeHttp:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def get(self, url, params, timeout):
        self.calls.append((url, params))
        if self.error:
            raise self.error
        return self.response


def answer(edition):
    return FakeHttp(FakeResponse(200, {f"ISBN:{ISBN13}": edition}))


def test_maps_an_edition_to_book_metadata():
    http = answer(EDITION)

    book = OpenLibraryBooks(http=http).fetch(ISBN13)

    assert book.isbn13 == ISBN13
    assert book.title == "Ghost in the wires"
    assert book.subtitle == "my adventures as the world's most wanted hacker"
    assert book.authors == ("Kevin D. Mitnick",)
    assert book.publisher == "Little, Brown and Company"
    assert book.year == 2011
    assert book.page_count == 413
    assert book.cover_url == "https://covers.openlibrary.org/b/id/7090206-M.jpg"
    assert book.synopsis is None
    assert http.calls == [
        (
            BASE_URL,
            {"bibkeys": f"ISBN:{ISBN13}", "format": "json", "jscmd": "data"},
        )
    ]


@pytest.mark.parametrize(
    "publish_date, year",
    [("March 15, 2011", 2011), ("2011-03-15", 2011), ("sem data", None)],
)
def test_reads_the_year_out_of_the_publish_date(publish_date, year):
    book = OpenLibraryBooks(http=answer({**EDITION, "publish_date": publish_date}))

    assert book.fetch(ISBN13).year == year


def test_an_edition_with_only_a_title_still_comes_back():
    book = OpenLibraryBooks(http=answer({"title": "Ghost in the wires"})).fetch(ISBN13)

    assert book.title == "Ghost in the wires"
    assert book.authors == ()
    assert book.publisher is None
    assert book.cover_url is None


def test_an_unknown_isbn_is_none():
    http = FakeHttp(FakeResponse(200, {}))

    assert OpenLibraryBooks(http=http).fetch(ISBN13) is None


def test_an_edition_without_a_title_is_none():
    assert OpenLibraryBooks(http=answer({"publish_date": "2011"})).fetch(ISBN13) is None


def test_a_network_failure_means_unavailable():
    http = FakeHttp(error=requests.ConnectionError("down"))

    with pytest.raises(BookMetadataUnavailableError):
        OpenLibraryBooks(http=http).fetch(ISBN13)


def test_a_server_error_means_unavailable():
    http = FakeHttp(FakeResponse(503, None))

    with pytest.raises(BookMetadataUnavailableError):
        OpenLibraryBooks(http=http).fetch(ISBN13)
