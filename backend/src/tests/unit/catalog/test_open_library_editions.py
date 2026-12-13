"""OpenLibraryEditions against a fake HTTP client (no network): works for a
title search and the editions of a work (6e-5).

Shapes come from real answers of https://openlibrary.org/search.json and
https://openlibrary.org/works/<id>/editions.json (Dec 8, 2026).
"""

import pytest
import requests

from src.app.catalog.adapters.open_library_editions import (
    SEARCH_URL,
    OpenLibraryEditions,
)
from src.app.catalog.ports import BookMetadataUnavailableError

WORK_ID = "OL1003040W"


def isbn10_of(first9: str) -> str:
    """The ISBN-10 with these 9 digits and its check digit."""
    total = sum((10 - i) * int(d) for i, d in enumerate(first9))
    check = (11 - total % 11) % 11
    return first9 + ("X" if check == 10 else str(check))


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code, self._payload = status_code, payload

    def json(self):
        return self._payload


class FakeHttp:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        if self.error:
            raise self.error
        return self.response


def answer(payload, status=200):
    return FakeHttp(FakeResponse(status, payload))


def work(key, title):
    return {"key": f"/works/{key}", "title": title, "edition_count": 1}


class ByField(FakeHttp):
    """Answers the author search and the title search with their own works."""

    def __init__(self, author=(), title=()):
        super().__init__()
        self.docs = {"author": list(author), "title": list(title)}

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        field = "author" if "author" in params else "title"
        return FakeResponse(200, {"docs": self.docs[field]})


SEARCH = {
    "numFound": 86,
    "docs": [
        {
            "key": "/works/OL1003040W",
            "title": "Dom Casmurro",
            "author_name": ["Machado de Assis"],
            "cover_i": 8231994,
            "edition_count": 114,
        },
        {
            "key": "/works/OL35798215W",
            "title": "Dom Casmurro : a Novel",
            "edition_count": 1,
        },
    ],
}


class TestSearchWorks:
    def test_maps_each_work(self):
        http = answer(SEARCH)

        works = OpenLibraryEditions(http=http).search_works("dom casmurro", 10)

        first, second = works
        assert first.work_id == "OL1003040W"
        assert first.title == "Dom Casmurro"
        assert first.authors == ("Machado de Assis",)
        assert first.cover_url == "https://covers.openlibrary.org/b/id/8231994-M.jpg"
        assert first.edition_count == 114
        assert second.authors == ()
        assert second.cover_url is None

    def test_asks_by_author_and_by_title_separately(self):
        http = answer(SEARCH)

        OpenLibraryEditions(http=http).search_works("dom casmurro", 10)

        asked = {
            (
                url,
                params.get("author"),
                params.get("title"),
                params.get("q"),
                params["limit"],
            )
            for url, params in http.calls
        }
        assert len(http.calls) == 2
        assert asked == {
            (SEARCH_URL, None, "dom casmurro", None, 10),
            (SEARCH_URL, "dom casmurro", None, None, 10),
        }

    def test_books_by_the_author_come_before_books_with_the_name_in_the_title(self):
        # "Kevin Mitnick": his own books, then Takedown, a book about him (6h).
        http = ByField(
            author=[
                work("OL1W", "The Art of Deception"),
                work("OL2W", "Ghost in the Wires"),
            ],
            title=[work("OL3W", "Takedown: The Pursuit and Capture of Kevin Mitnick")],
        )

        works = OpenLibraryEditions(http=http).search_works("kevin mitnick", 10)

        assert [w.work_id for w in works] == ["OL1W", "OL2W", "OL3W"]

    def test_a_work_found_both_ways_shows_once(self):
        http = ByField(
            author=[work("OL1W", "Ghost in the Wires")],
            title=[work("OL1W", "Ghost in the Wires"), work("OL3W", "Takedown")],
        )

        works = OpenLibraryEditions(http=http).search_works("ghost", 10)

        assert [w.work_id for w in works] == ["OL1W", "OL3W"]

    def test_returns_at_most_the_limit(self):
        http = ByField(
            author=[work("OL1W", "A"), work("OL2W", "B")],
            title=[work("OL3W", "C"), work("OL4W", "D")],
        )

        works = OpenLibraryEditions(http=http).search_works("x", 3)

        assert [w.work_id for w in works] == ["OL1W", "OL2W", "OL3W"]

    def test_nothing_found_is_an_empty_list(self):
        works = OpenLibraryEditions(http=answer({"numFound": 0, "docs": []}))

        assert works.search_works("xyzzy", 10) == []

    def test_a_network_failure_means_unavailable(self):
        http = FakeHttp(error=requests.ConnectionError("down"))

        with pytest.raises(BookMetadataUnavailableError):
            OpenLibraryEditions(http=http).search_works("dom casmurro", 10)

    def test_a_server_error_means_unavailable(self):
        with pytest.raises(BookMetadataUnavailableError):
            OpenLibraryEditions(http=answer(None, 503)).search_works("dom", 10)


def editions_answer(*entries):
    return answer({"size": len(entries), "entries": list(entries)})


class TestEditionsOf:
    def test_maps_an_edition(self):
        http = editions_answer(
            {
                "title": "Dom Casmurro",
                "subtitle": "romance",
                "publishers": ["Penguin-Companhia", "Companhia das Letras"],
                "publish_date": "16/07/2016",
                "isbn_13": ["9788582850350"],
                "covers": [8231994],
            }
        )

        (edition,) = OpenLibraryEditions(http=http).editions_of(WORK_ID)

        assert edition.isbn13 == "9788582850350"
        assert edition.title == "Dom Casmurro"
        assert edition.subtitle == "romance"
        assert edition.publisher == "Penguin-Companhia"
        assert edition.year == 2016
        assert edition.cover_url == "https://covers.openlibrary.org/b/id/8231994-M.jpg"
        assert http.calls[0][0] == (
            f"https://openlibrary.org/works/{WORK_ID}/editions.json"
        )

    def test_an_edition_with_only_an_isbn_10_gets_its_isbn_13(self):
        http = editions_answer(
            {"title": "Ghost in the wires", "isbn_10": [isbn10_of("031603770")]}
        )

        (edition,) = OpenLibraryEditions(http=http).editions_of(WORK_ID)

        assert edition.isbn13 == "9780316037709"

    def test_an_edition_without_a_valid_isbn_is_left_out(self):
        http = editions_answer(
            {"title": "Dom Casmurro", "publish_date": "1906"},
            {"title": "Dom Casmurro", "isbn_13": ["9788582850351"]},
            {"title": "Dom Casmurro", "isbn_13": ["9788582850350"]},
        )

        editions = OpenLibraryEditions(http=http).editions_of(WORK_ID)

        assert [e.isbn13 for e in editions] == ["9788582850350"]

    @pytest.mark.parametrize(
        "publish_date, year",
        [("3 dezembro 2019", 2019), ("Nov 14, 2016", 2016), ("sem data", None)],
    )
    def test_reads_the_year_out_of_the_publish_date(self, publish_date, year):
        http = editions_answer(
            {
                "title": "Dom Casmurro",
                "isbn_13": ["9788582850350"],
                "publish_date": publish_date,
            }
        )

        (edition,) = OpenLibraryEditions(http=http).editions_of(WORK_ID)

        assert edition.year == year

    def test_a_placeholder_cover_is_no_cover(self):
        http = editions_answer(
            {"title": "Dom Casmurro", "isbn_13": ["9788582850350"], "covers": [-1]}
        )

        (edition,) = OpenLibraryEditions(http=http).editions_of(WORK_ID)

        assert edition.cover_url is None

    def test_an_unknown_work_is_none(self):
        http = answer({"error": "notfound"}, 404)

        assert OpenLibraryEditions(http=http).editions_of("OL0W") is None

    def test_a_server_error_means_unavailable(self):
        with pytest.raises(BookMetadataUnavailableError):
            OpenLibraryEditions(http=answer(None, 500)).editions_of(WORK_ID)
