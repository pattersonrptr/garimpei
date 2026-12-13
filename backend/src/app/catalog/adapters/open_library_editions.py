"""Works and editions from Open Library (Phase 6, slice 6e-5): the Search API
(https://openlibrary.org/dev/docs/api/search) finds works by author and by
title (6h), and
``/works/<id>/editions.json`` lists one work's editions. Keyless.
"""

import requests

from src.app.catalog.adapters.parsing import text as _text
from src.app.catalog.adapters.parsing import year as _year
from src.app.catalog.entities import BookEdition, BookWork
from src.app.catalog.isbn import InvalidIsbnError, normalize_isbn
from src.app.catalog.ports import BookEditionsGateway, BookMetadataUnavailableError

SEARCH_URL = "https://openlibrary.org/search.json"
EDITIONS_URL = "https://openlibrary.org/works/{work_id}/editions.json"
COVER_URL = "https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"
SEARCH_FIELDS = "key,title,author_name,cover_i,edition_count"
EDITIONS_LIMIT = 500  # a classic has a few hundred; Dom Casmurro has 114
DEFAULT_TIMEOUT_SECONDS = 10.0


def _cover(cover_id: object) -> str | None:
    # Open Library uses -1 for "no cover".
    if isinstance(cover_id, int) and cover_id > 0:
        return COVER_URL.format(cover_id=cover_id)
    return None


def _strings(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(text for text in (_text(v) for v in value) if text)


def _isbn13(entry: dict) -> str | None:
    """The first valid ISBN, as ISBN-13 (ISBN-10s are converted)."""
    for raw in (*_strings(entry.get("isbn_13")), *_strings(entry.get("isbn_10"))):
        try:
            return normalize_isbn(raw)
        except InvalidIsbnError:
            continue
    return None


class OpenLibraryEditions(BookEditionsGateway):
    """BookEditionsGateway backed by Open Library."""

    def __init__(self, http=requests, timeout: float = DEFAULT_TIMEOUT_SECONDS):
        self.http = http
        self.timeout = timeout

    def _get(self, url: str, params: dict):
        try:
            response = self.http.get(url, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise BookMetadataUnavailableError(
                f"Open Library request failed: {exc}"
            ) from exc
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise BookMetadataUnavailableError(
                f"Open Library answered {response.status_code}"
            )
        try:
            return response.json() or {}
        except ValueError as exc:
            raise BookMetadataUnavailableError(
                "Open Library sent invalid JSON"
            ) from exc

    def search_works(self, term: str, limit: int) -> list[BookWork]:
        """Books by an author first, then books with the term in the title
        (6h): a general search mixes books by someone with books about them."""
        works: dict[str, BookWork] = {}
        for field in ("author", "title"):
            for work in self._search(field, term, limit):
                works.setdefault(work.work_id, work)
        return list(works.values())[:limit]

    def _search(self, field: str, term: str, limit: int) -> list[BookWork]:
        body = self._get(
            SEARCH_URL, {field: term, "limit": limit, "fields": SEARCH_FIELDS}
        )
        works = []
        for doc in (body or {}).get("docs") or []:
            key, title = _text(doc.get("key")), _text(doc.get("title"))
            if not key or not title:
                continue
            count = doc.get("edition_count")
            works.append(
                BookWork(
                    work_id=key.removeprefix("/works/"),
                    title=title,
                    authors=_strings(doc.get("author_name")),
                    cover_url=_cover(doc.get("cover_i")),
                    edition_count=count if isinstance(count, int) else 0,
                )
            )
        return works

    def editions_of(self, work_id: str) -> list[BookEdition] | None:
        body = self._get(
            EDITIONS_URL.format(work_id=work_id), {"limit": EDITIONS_LIMIT}
        )
        if body is None:
            return None
        editions = []
        for entry in body.get("entries") or []:
            if not isinstance(entry, dict):
                continue
            isbn13, title = _isbn13(entry), _text(entry.get("title"))
            if not isbn13 or not title:
                continue
            publishers = _strings(entry.get("publishers"))
            covers = entry.get("covers")
            editions.append(
                BookEdition(
                    isbn13=isbn13,
                    title=title,
                    subtitle=_text(entry.get("subtitle")),
                    publisher=publishers[0] if publishers else None,
                    year=_year(entry.get("publish_date")),
                    cover_url=_cover(covers[0])
                    if isinstance(covers, list) and covers
                    else None,
                )
            )
        return editions
