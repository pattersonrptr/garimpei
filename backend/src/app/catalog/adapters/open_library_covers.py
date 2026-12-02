"""Book covers from Open Library (https://openlibrary.org/dev/docs/api/covers).

Free and keyless; a cover is looked up by ISBN. Without ``default=false`` the
API answers 200 with a blank image, so the check asks for a 404 instead.
"""

import requests

from src.app.catalog.ports import CoverSource

BASE_URL = "https://covers.openlibrary.org/b/isbn"
DEFAULT_TIMEOUT_SECONDS = 10.0


class OpenLibraryCovers(CoverSource):
    """CoverSource backed by Open Library Covers."""

    def __init__(self, http=requests, timeout: float = DEFAULT_TIMEOUT_SECONDS):
        self.http = http
        self.timeout = timeout

    def cover_for(self, isbn13: str) -> str | None:
        url = f"{BASE_URL}/{isbn13}-M.jpg"
        try:
            response = self.http.head(
                f"{url}?default=false", timeout=self.timeout, allow_redirects=True
            )
        except requests.RequestException:
            return None
        return url if response.status_code == 200 else None
