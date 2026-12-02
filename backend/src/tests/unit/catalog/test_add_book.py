"""Adding a book to the catalog on demand (Phase 6, slice 6e-1, decision 13).

A signed-in user adds an ISBN: the book is created from its metadata and a
price lookup is queued. A book already in the catalog adds nothing. Each user
adds at most 10 books a day and everyone together at most 100; the day turns
at midnight in São Paulo.
"""

from datetime import UTC, datetime

import pytest

from src.app.catalog.book_additions import (
    AddBookUseCase,
    DailyCapReachedError,
    UserDailyLimitReachedError,
)
from src.app.catalog.entities import BookMetadata
from src.app.catalog.isbn import InvalidIsbnError
from src.app.catalog.ports import (
    BookAdditions,
    BookMetadataGateway,
    CanonicalProductRepositoryInterface,
    PriceLookups,
)
from src.app.catalog.use_cases import BookNotFoundError

ISBN13 = "9788535914849"
OTHER_ISBN = "9788532530271"
USER, OTHER_USER = 7, 8
# 12:00 in São Paulo (UTC-3) on Dec 2, 2026.
NOW = datetime(2026, 12, 2, 15, 0, tzinfo=UTC)


class InMemoryProducts(CanonicalProductRepositoryInterface):
    def __init__(self):
        self.stored = []

    def get_by_identifier(self, kind, value):
        for product in self.stored:
            if any(i.kind == kind and i.value == value for i in product.identifiers):
                return product
        return None

    def create(self, product):
        product.id = len(self.stored) + 1
        self.stored.append(product)
        return product


class AnyBook(BookMetadataGateway):
    """Knows every ISBN, except those listed as unknown."""

    def __init__(self, unknown=()):
        self.unknown, self.asked = set(unknown), []

    def fetch(self, isbn13):
        self.asked.append(isbn13)
        if isbn13 in self.unknown:
            return None
        return BookMetadata(isbn13=isbn13, title=f"Book {isbn13}")


class InMemoryAdditions(BookAdditions):
    def __init__(self, earlier=()):
        self.rows = list(earlier)  # (user_id, book_id, at)

    def count_by_user_since(self, user_id, since):
        return sum(1 for u, _, at in self.rows if u == user_id and at >= since)

    def count_since(self, since):
        return sum(1 for _, _, at in self.rows if at >= since)

    def record(self, user_id, book_id, at):
        self.rows.append((user_id, book_id, at))


class RecordingLookups(PriceLookups):
    def __init__(self):
        self.requested = []

    def request(self, isbn13):
        self.requested.append(isbn13)


def adder(products=None, metadata=None, additions=None, lookups=None, now=NOW):
    return AddBookUseCase(
        products=products or InMemoryProducts(),
        metadata=metadata or AnyBook(),
        additions=additions if additions is not None else InMemoryAdditions(),
        lookups=lookups if lookups is not None else RecordingLookups(),
        clock=lambda: now,
    )


def additions_today(user_id, count, at=NOW):
    return [(user_id, 100 + i, at) for i in range(count)]


def test_a_new_isbn_creates_the_book_records_the_addition_and_queues_a_lookup():
    products, additions, lookups = (
        InMemoryProducts(),
        InMemoryAdditions(),
        RecordingLookups(),
    )

    result = adder(products, additions=additions, lookups=lookups).execute(
        USER, "978-85-359-1484-9"
    )

    assert result.added is True
    assert result.book.title == f"Book {ISBN13}"
    assert [p.id for p in products.stored] == [result.book.id]
    assert additions.rows == [(USER, result.book.id, NOW)]
    assert lookups.requested == [ISBN13]


def test_a_book_already_in_the_catalog_adds_nothing_and_queues_nothing():
    products = InMemoryProducts()
    existing = adder(products).execute(OTHER_USER, ISBN13).book
    metadata, additions, lookups = AnyBook(), InMemoryAdditions(), RecordingLookups()

    result = adder(products, metadata, additions, lookups).execute(USER, ISBN13)

    assert result.added is False
    assert result.book.id == existing.id
    assert metadata.asked == []
    assert additions.rows == []
    assert lookups.requested == []


def test_a_book_already_in_the_catalog_is_found_even_past_the_daily_limit():
    products = InMemoryProducts()
    adder(products).execute(OTHER_USER, ISBN13)
    full = InMemoryAdditions(additions_today(USER, 10))

    result = adder(products, additions=full).execute(USER, ISBN13)

    assert result.added is False


def test_a_user_adds_at_most_ten_books_a_day():
    products, lookups = InMemoryProducts(), RecordingLookups()
    full = InMemoryAdditions(additions_today(USER, 10))

    with pytest.raises(UserDailyLimitReachedError):
        adder(products, additions=full, lookups=lookups).execute(USER, ISBN13)

    assert products.stored == []
    assert lookups.requested == []


def test_another_users_additions_do_not_count_against_mine():
    others = InMemoryAdditions(additions_today(OTHER_USER, 10))

    assert adder(additions=others).execute(USER, ISBN13).added is True


def test_everyone_together_adds_at_most_one_hundred_books_a_day():
    many = InMemoryAdditions(
        [(1000 + i, 100 + i, NOW) for i in range(100)]  # 100 users, one each
    )
    products, lookups = InMemoryProducts(), RecordingLookups()

    with pytest.raises(DailyCapReachedError):
        adder(products, additions=many, lookups=lookups).execute(USER, ISBN13)

    assert products.stored == []
    assert lookups.requested == []


def test_the_day_turns_at_midnight_in_sao_paulo():
    # 00:30 in São Paulo on Dec 2 is 03:30 UTC.
    just_after_midnight = datetime(2026, 12, 2, 3, 30, tzinfo=UTC)
    # 23:30 in São Paulo on Dec 1, but already Dec 2 in UTC.
    late_yesterday = datetime(2026, 12, 2, 2, 30, tzinfo=UTC)
    yesterday = InMemoryAdditions(additions_today(USER, 10, at=late_yesterday))

    result = adder(additions=yesterday, now=just_after_midnight).execute(USER, ISBN13)

    assert result.added is True


def test_an_invalid_isbn_is_refused_before_anything_else():
    additions, lookups = InMemoryAdditions(), RecordingLookups()

    with pytest.raises(InvalidIsbnError):
        adder(additions=additions, lookups=lookups).execute(USER, "123")

    assert additions.rows == []
    assert lookups.requested == []


def test_an_isbn_no_metadata_source_knows_records_nothing():
    additions, lookups = InMemoryAdditions(), RecordingLookups()
    metadata = AnyBook(unknown=[ISBN13])

    with pytest.raises(BookNotFoundError):
        adder(metadata=metadata, additions=additions, lookups=lookups).execute(
            USER, ISBN13
        )

    assert additions.rows == []
    assert lookups.requested == []


def test_two_different_new_books_are_two_additions():
    additions = InMemoryAdditions()
    use_case = adder(additions=additions)

    use_case.execute(USER, ISBN13)
    use_case.execute(USER, OTHER_ISBN)

    assert additions.count_by_user_since(USER, NOW) == 2


class BrokenLookups(PriceLookups):
    def request(self, isbn13):
        raise ConnectionError("broker down")


def test_a_lookup_queue_that_is_down_still_adds_the_book():
    """The daily collection asks for every book in the catalog anyway."""
    additions = InMemoryAdditions()

    result = adder(additions=additions, lookups=BrokenLookups()).execute(USER, ISBN13)

    assert result.added is True
    assert len(additions.rows) == 1
