"""Adding a book to the catalog on demand (Phase 6, slice 6e-1, decision 13,
docs/plan/phase-6-books-on-demand.md).

Searching the catalog is free; adding a book is what makes requests to the
stores, so it is limited: each user adds at most ``PER_USER_DAILY`` books a
day and everyone together at most ``DAILY_CAP``. The day turns at midnight in
São Paulo, like the price day.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, time

from src.app.catalog.entities import PRICE_DAY_ZONE, CanonicalProduct
from src.app.catalog.isbn import InvalidIsbnError
from src.app.catalog.matching import IsbnMatcher
from src.app.catalog.ports import (
    BookAdditions,
    BookMetadataGateway,
    CanonicalProductRepositoryInterface,
    PriceLookups,
)
from src.app.catalog.use_cases import GetOrCreateBookByIsbnUseCase

logger = logging.getLogger(__name__)

PER_USER_DAILY = 10
DAILY_CAP = 100


class UserDailyLimitReachedError(Exception):
    """The user already added ``PER_USER_DAILY`` books today."""


class DailyCapReachedError(Exception):
    """Everyone together already added ``DAILY_CAP`` books today."""


@dataclass(frozen=True)
class AddedBook:
    book: CanonicalProduct
    added: bool  # False: the book was already in the catalog


def start_of_day(moment: datetime) -> datetime:
    """Midnight in São Paulo of the day ``moment`` falls on, in UTC."""
    local = moment.astimezone(PRICE_DAY_ZONE)
    midnight = datetime.combine(local.date(), time(), tzinfo=PRICE_DAY_ZONE)
    return midnight.astimezone(UTC)


class AddBookUseCase:
    """A signed-in user adds a book by ISBN: create it, then ask for its prices."""

    def __init__(
        self,
        products: CanonicalProductRepositoryInterface,
        metadata: BookMetadataGateway,
        additions: BookAdditions,
        lookups: PriceLookups,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        matcher: IsbnMatcher | None = None,
    ):
        self.products = products
        self.additions = additions
        self.lookups = lookups
        self.clock = clock
        self.matcher = matcher or IsbnMatcher()
        self.get_book = GetOrCreateBookByIsbnUseCase(products, metadata, self.matcher)

    def execute(self, user_id: int, isbn: str) -> AddedBook:
        """
        Raises:
            InvalidIsbnError: ``isbn`` is not a valid ISBN
            UserDailyLimitReachedError / DailyCapReachedError: limits reached
            BookNotFoundError: no metadata source knows the book
            BookMetadataUnavailableError: the metadata source failed
        """
        identifier = self.matcher.identify(isbn)
        if identifier is None:
            raise InvalidIsbnError(f"Not a valid ISBN: {isbn!r}")

        existing = self.products.get_by_identifier(identifier.kind, identifier.value)
        if existing:
            return AddedBook(book=existing, added=False)

        now = self.clock()
        since = start_of_day(now)
        if self.additions.count_by_user_since(user_id, since) >= PER_USER_DAILY:
            raise UserDailyLimitReachedError()
        if self.additions.count_since(since) >= DAILY_CAP:
            raise DailyCapReachedError()

        book = self.get_book.execute(identifier.value)
        self.additions.record(user_id, book.id, now)
        try:
            self.lookups.request(identifier.value)
        except Exception:  # noqa: BLE001 - the daily collection picks it up
            logger.warning("Could not queue a price lookup for %s", identifier.value)
        return AddedBook(book=book, added=True)
