"""Book metadata from Open Library's Books API
(https://openlibrary.org/dev/docs/api/books), for ISBNs BrasilAPI does not
know, such as imported books. One request per ISBN, edition level, keyless.
"""

import requests

from src.app.catalog.adapters.parsing import text as _text
from src.app.catalog.adapters.parsing import year as _year
from src.app.catalog.entities import BookMetadata
from src.app.catalog.ports import BookMetadataGateway, BookMetadataUnavailableError

BASE_URL = "https://openlibrary.org/api/books"
DEFAULT_TIMEOUT_SECONDS = 10.0


def _names(entries: object) -> tuple[str, ...]:
    if not isinstance(entries, list):
        return ()
    names = (_text(e.get("name")) for e in entries if isinstance(e, dict))
    return tuple(name for name in names if name)


class OpenLibraryBooks(BookMetadataGateway):
    """BookMetadataGateway backed by Open Library."""

    def __init__(self, http=requests, timeout: float = DEFAULT_TIMEOUT_SECONDS):
        self.http = http
        self.timeout = timeout

    def fetch(self, isbn13: str) -> BookMetadata | None:
        key = f"ISBN:{isbn13}"
        try:
            response = self.http.get(
                BASE_URL,
                params={"bibkeys": key, "format": "json", "jscmd": "data"},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise BookMetadataUnavailableError(
                f"Open Library request failed: {exc}"
            ) from exc
        if response.status_code != 200:
            raise BookMetadataUnavailableError(
                f"Open Library answered {response.status_code}"
            )
        try:
            edition = (response.json() or {}).get(key)
        except ValueError as exc:
            raise BookMetadataUnavailableError(
                "Open Library sent invalid JSON"
            ) from exc

        if not isinstance(edition, dict):
            return None
        title = _text(edition.get("title"))
        if not title:
            return None

        publishers = _names(edition.get("publishers"))
        pages = edition.get("number_of_pages")
        cover = edition.get("cover")
        return BookMetadata(
            isbn13=isbn13,
            title=title,
            subtitle=_text(edition.get("subtitle")),
            authors=_names(edition.get("authors")),
            publisher=publishers[0] if publishers else None,
            year=_year(edition.get("publish_date")),
            page_count=pages if isinstance(pages, int) else None,
            synopsis=None,
            cover_url=_text(cover.get("medium")) if isinstance(cover, dict) else None,
        )
