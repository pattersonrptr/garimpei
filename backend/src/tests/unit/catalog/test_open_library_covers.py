"""OpenLibraryCovers against a fake HTTP client (no network)."""

import requests

from src.app.catalog.adapters.open_library_covers import OpenLibraryCovers

ISBN13 = "9788535914849"
COVER = f"https://covers.openlibrary.org/b/isbn/{ISBN13}-M.jpg"


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code


class FakeHttp:
    def __init__(self, status_code=200, error=None):
        self.status_code, self.error, self.calls = status_code, error, []

    def head(self, url, timeout, allow_redirects):
        self.calls.append(url)
        if self.error:
            raise self.error
        return FakeResponse(self.status_code)


def test_gives_the_cover_url_when_open_library_has_one():
    http = FakeHttp(200)

    assert OpenLibraryCovers(http=http).cover_for(ISBN13) == COVER
    # Without default=false Open Library answers 200 with a blank image.
    assert http.calls == [f"{COVER}?default=false"]


def test_no_cover_when_open_library_does_not_have_it():
    assert OpenLibraryCovers(http=FakeHttp(404)).cover_for(ISBN13) is None


def test_no_cover_when_open_library_cannot_be_reached():
    http = FakeHttp(error=requests.ConnectionError("down"))

    assert OpenLibraryCovers(http=http).cover_for(ISBN13) is None
