"""Public book pages API: search, a book with its offers, daily lows.

Reads need no login: this is what the public comparator pages read (Phase 3). Read-only,
no personal data, page size capped. This module is the composition root for
the catalog's read model.
"""

import re
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from src.app.accounts.entities import User as UserEntity
from src.app.accounts.http.auth import get_current_active_user, get_current_staff_user
from src.app.catalog import wiring
from src.app.catalog.book_additions import (
    PER_USER_DAILY,
    AddBookUseCase,
    DailyCapReachedError,
    UserDailyLimitReachedError,
)
from src.app.catalog.editions import (
    EditionChoice,
    ListEditionsUseCase,
    SearchWorksUseCase,
    WorkNotFoundError,
)
from src.app.catalog.entities import (
    BookDetail,
    BookSummary,
    BookWork,
    CanonicalProduct,
    DailyLow,
    IdentifierKind,
    PriceVerdict,
    PublicOffer,
)
from src.app.catalog.isbn import InvalidIsbnError
from src.app.catalog.ports import (
    BookCatalogReader,
    BookEditionsGateway,
    BookMetadataGateway,
    BookMetadataUnavailableError,
    FinishedLookups,
    PriceLookups,
)
from src.app.catalog.use_cases import (
    MAX_HISTORY_DAYS,
    MAX_PAGE_SIZE,
    BookNotFoundError,
    GetBookUseCase,
    GetDailyLowsUseCase,
    JudgeBookPricesUseCase,
    ListBooksUseCase,
    RecordLookupFinishedUseCase,
    SearchBooksUseCase,
)
from src.app.infrastructure.database_config import get_db
from src.common.jsonapi import JsonApiError, JsonApiErrorResponse

router = APIRouter(tags=["books (public)"], prefix="/books")

JSONAPI = "application/vnd.api+json"


def get_finished_lookups(db=Depends(get_db)) -> FinishedLookups:
    return wiring.finished_lookups(db)


def get_book_catalog(db=Depends(get_db)) -> BookCatalogReader:
    return wiring.book_catalog(db)


def get_book_metadata_gateway() -> BookMetadataGateway:
    """The book metadata source (overridden in tests)."""
    return wiring.book_metadata()


def get_book_editions_gateway() -> BookEditionsGateway:
    """Where a title search finds works and editions (overridden in tests)."""
    return wiring.book_editions()


def get_price_lookups() -> PriceLookups:
    """The collectors' price lookup queue (overridden in tests)."""
    return wiring.price_lookups()


def _iso(moment) -> str | None:
    return moment.isoformat() if moment else None


def _summary(book: BookSummary) -> dict:
    return {
        "type": "books",
        "id": book.isbn13,
        "attributes": {
            "isbn13": book.isbn13,
            "title": book.title,
            "authors": list(book.authors),
            "cover_url": book.cover_url,
            "lowest_new": book.lowest_new,
            "lowest_used": book.lowest_used,
            "offer_count": book.offer_count,
            # The site puts this in the price-history URL to renew its cached
            # chart (web/src/lib/api.ts, getDailyLows): renaming it brings the
            # stale chart back without any error.
            "last_checked_at": _iso(book.last_checked_at),
        },
    }


def _offer(offer: PublicOffer, is_current: bool) -> dict:
    return {
        "store": offer.store,
        "url": offer.url,
        "condition": offer.condition.value,
        "price": offer.price,
        "is_available": offer.is_available,
        "last_checked_at": _iso(offer.last_checked_at),
        "is_current": is_current,
    }


def _verdict(verdict: PriceVerdict) -> dict:
    return {
        "condition": verdict.condition.value,
        "status": verdict.status.value,
        "current": verdict.current,
        "days": verdict.days,
        "low": verdict.low,
        "high": verdict.high,
        "p25": verdict.p25,
        "p75": verdict.p75,
    }


def _detail(book: BookDetail, verdicts: list[PriceVerdict]) -> dict:
    summary = book.summary()
    attributes = {
        key: book.attributes.get(key)
        for key in ("subtitle", "publisher", "year", "page_count", "synopsis")
    }
    resource = _summary(summary)
    resource["attributes"].update(attributes)
    resource["attributes"]["offers"] = [
        _offer(o, book.is_current(o)) for o in book.offers
    ]
    resource["attributes"]["verdicts"] = [_verdict(v) for v in verdicts]
    resource["attributes"]["added_at"] = _iso(book.added_at)
    resource["attributes"]["looked_up_at"] = _iso(book.looked_up_at)
    return resource


def _daily_low(low: DailyLow) -> dict:
    return {
        "day": low.day.isoformat(),
        "condition": low.condition.value,
        "price": low.price,
    }


def _not_found(detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content=JsonApiErrorResponse(
            errors=[
                JsonApiError(
                    status="404",
                    code="BOOK_NOT_FOUND",
                    title="Book not found",
                    detail=detail,
                    source={"parameter": "isbn"},
                )
            ]
        ).model_dump(),
        media_type=JSONAPI,
    )


@router.get("/")
def search_books(
    q: str = Query("", description="Title, author or ISBN"),
    limit: int = Query(20, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(0, ge=0),
    books: BookCatalogReader = Depends(get_book_catalog),
):
    """Books matching a title, an author or an ISBN, books in stock first."""
    result = SearchBooksUseCase(books).execute(q, limit, offset)
    return JSONResponse(
        content={
            "data": [_summary(b) for b in result.books],
            "meta": {"total": result.total},
        },
        media_type=JSONAPI,
    )


class _AddBookAttributes(BaseModel):
    isbn: str


class _AddBookData(BaseModel):
    type: Literal["books"]
    attributes: _AddBookAttributes


class AddBookRequest(BaseModel):
    data: _AddBookData


def get_add_book_use_case(
    db=Depends(get_db),
    metadata: BookMetadataGateway = Depends(get_book_metadata_gateway),
    lookups: PriceLookups = Depends(get_price_lookups),
) -> AddBookUseCase:
    return wiring.add_book(db, metadata, lookups)


def _error(status: int, code: str, title: str, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content=JsonApiErrorResponse(
            errors=[
                JsonApiError(
                    status=str(status),
                    code=code,
                    title=title,
                    detail=detail,
                    source={"pointer": "/data/attributes/isbn"},
                )
            ]
        ).model_dump(),
        media_type=JSONAPI,
    )


def _added(book: CanonicalProduct) -> dict:
    isbn13 = next(i.value for i in book.identifiers if i.kind == IdentifierKind.ISBN13)
    return {
        "type": "books",
        "id": isbn13,
        "attributes": {
            "isbn13": isbn13,
            "title": book.title,
            "authors": list(book.attributes.get("authors") or []),
            "cover_url": book.attributes.get("cover_url"),
        },
    }


@router.post("/")
def add_book(
    request: AddBookRequest,
    use_case: AddBookUseCase = Depends(get_add_book_use_case),
    current_user: UserEntity = Depends(get_current_active_user),
):
    """Add a book to the catalog by ISBN and ask the stores for its prices
    (Phase 6, slice 6e-1). Requires a signed-in user.

    Returns:
        - 201: the book was added and its price lookup queued
        - 200: the book was already in the catalog (nothing queued)
        - 422: invalid ISBN, or no metadata source knows it
        - 429: the user's daily limit or everyone's daily cap was reached
        - 503: the book metadata source is unavailable
    """
    isbn = request.data.attributes.isbn
    try:
        result = use_case.execute(current_user.id, isbn)
    except InvalidIsbnError as exc:
        return _error(422, "INVALID_ISBN", "Invalid ISBN", str(exc))
    except BookNotFoundError:
        return _error(
            422, "UNKNOWN_ISBN", "Unknown book", f"No metadata source knows {isbn}"
        )
    except UserDailyLimitReachedError:
        return _error(
            429,
            "DAILY_ADD_LIMIT",
            "Daily limit reached",
            f"You can add up to {PER_USER_DAILY} new books a day.",
        )
    except DailyCapReachedError:
        return _error(
            429,
            "DAILY_ADD_CAP",
            "Daily cap reached",
            "Garimpei is not adding new books today. Try again tomorrow.",
        )
    except BookMetadataUnavailableError as exc:
        return _error(503, "METADATA_UNAVAILABLE", "Try again later", str(exc))
    return JSONResponse(
        status_code=201 if result.added else 200,
        content={"data": _added(result.book)},
        media_type=JSONAPI,
    )


# Open Library work ids look like OL1003040W; anything else never reaches it.
WORK_ID = re.compile(r"OL\d+W")


def _work(work: BookWork) -> dict:
    return {
        "type": "works",
        "id": work.work_id,
        "attributes": {
            "title": work.title,
            "authors": list(work.authors),
            "cover_url": work.cover_url,
            "edition_count": work.edition_count,
        },
    }


def _edition(choice: EditionChoice) -> dict:
    edition = choice.edition
    return {
        "type": "editions",
        "id": edition.isbn13,
        "attributes": {
            "isbn13": edition.isbn13,
            "title": edition.title,
            "subtitle": edition.subtitle,
            "publisher": edition.publisher,
            "year": edition.year,
            "cover_url": edition.cover_url,
            "in_catalog": choice.in_catalog,
        },
    }


def _work_not_found(work_id: str) -> JSONResponse:
    return _error(404, "WORK_NOT_FOUND", "Work not found", f"No work {work_id}")


@router.get("/works")
def search_works(
    q: str = Query(..., min_length=2, description="Title or author"),
    source: BookEditionsGateway = Depends(get_book_editions_gateway),
):
    """Works (a book in all its editions) matching a title, from Open Library
    (Phase 6, slice 6e-5). Public; 503 when the source is down."""
    try:
        works = SearchWorksUseCase(source).execute(q)
    except BookMetadataUnavailableError as exc:
        return _error(503, "METADATA_UNAVAILABLE", "Try again later", str(exc))
    return JSONResponse(content={"data": [_work(w) for w in works]}, media_type=JSONAPI)


@router.get("/works/{work_id}/editions")
def list_editions(
    work_id: str,
    db=Depends(get_db),
    source: BookEditionsGateway = Depends(get_book_editions_gateway),
):
    """A work's editions, Brazilian first, each marked when already in the
    catalog (Phase 6, slice 6e-5). Public; 404 for an unknown work."""
    if not WORK_ID.fullmatch(work_id):
        return _work_not_found(work_id)
    use_case = ListEditionsUseCase(source, wiring.catalog_isbns(db))
    try:
        editions = use_case.execute(work_id)
    except WorkNotFoundError:
        return _work_not_found(work_id)
    except BookMetadataUnavailableError as exc:
        return _error(503, "METADATA_UNAVAILABLE", "Try again later", str(exc))
    return JSONResponse(
        content={"data": [_edition(e) for e in editions]}, media_type=JSONAPI
    )


@router.get("/index")
def list_books(
    limit: int = Query(MAX_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(0, ge=0),
    books: BookCatalogReader = Depends(get_book_catalog),
):
    """Every book in the catalog, a page at a time (the public sitemap)."""
    result = ListBooksUseCase(books).execute(limit, offset)
    return JSONResponse(
        content={
            "data": [_summary(b) for b in result.books],
            "meta": {"total": result.total},
        },
        media_type=JSONAPI,
    )


@router.get("/{isbn}")
def get_book(isbn: str, books: BookCatalogReader = Depends(get_book_catalog)):
    """A book with every store's offer, in stock and cheapest first, and the
    price verdict for new and used copies.

    Returns 404 for an unknown book or an invalid ISBN.
    """
    try:
        book = GetBookUseCase(books).execute(isbn)
    except (InvalidIsbnError, BookNotFoundError):
        return _not_found(f"No book with ISBN {isbn}")
    verdicts = JudgeBookPricesUseCase(books).execute(book)
    return JSONResponse(content={"data": _detail(book, verdicts)}, media_type=JSONAPI)


@router.post("/{isbn}/lookup-finished", status_code=204)
def lookup_finished(
    isbn: str,
    lookups: FinishedLookups = Depends(get_finished_lookups),
    current_user: UserEntity = Depends(get_current_staff_user),
):
    """The collectors finished asking the stores for a book a user added, so
    the book page stops saying "still searching" (6h-3). Requires staff access
    (collectors).

    Returns 204, or 404 for an unknown book or an invalid ISBN.
    """
    try:
        RecordLookupFinishedUseCase(lookups).execute(isbn)
    except (InvalidIsbnError, BookNotFoundError):
        return _not_found(f"No book with ISBN {isbn}")
    return Response(status_code=204)


@router.get("/{isbn}/price-history")
def get_price_history(
    isbn: str,
    days: int = Query(90, ge=1, le=MAX_HISTORY_DAYS),
    books: BookCatalogReader = Depends(get_book_catalog),
):
    """The book's lowest price per day and condition (Brazil's days)."""
    try:
        lows = GetDailyLowsUseCase(books).execute(isbn, days)
    except (InvalidIsbnError, BookNotFoundError):
        return _not_found(f"No book with ISBN {isbn}")
    return JSONResponse(
        content={"data": [_daily_low(low) for low in lows], "meta": {"days": days}},
        media_type=JSONAPI,
    )
