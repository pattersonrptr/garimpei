from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo


class ProductCondition(StrEnum):
    """Product condition enumeration."""

    NEW = "new"
    USED = "used"
    REFURBISHED = "refurbished"
    UNDETERMINED = "undetermined"


@dataclass(kw_only=True)
class Product:
    """Product domain entity representing a tracked product from e-commerce sites."""

    # Identification
    id: int | None = None
    url: str
    title: str
    source_product_code: str | None = None

    # Content
    description: str | None = None
    image_urls: str | None = None  # URLs separated by commas

    # Location
    city: str | None = None
    state: str | None = None

    # Product details
    condition: ProductCondition = ProductCondition.UNDETERMINED
    seller_name: str | None = None
    is_available: bool = True

    # Source information
    source_website_id: int
    source_metadata: dict | None = None

    # The product this offer is for, once matched (see CanonicalProduct)
    canonical_product_id: int | None = None

    # Current price and when it was seen: the latest price_history point.
    # Every check of an offer adds a point, so this is also the last check
    # ("updated 3 h ago").
    current_price: float | None = None
    last_checked_at: datetime | None = None

    # Timestamps
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        self.condition = ProductCondition(self.condition)


@dataclass(frozen=True)
class ProductListFilters:
    """What a product listing is narrowed to (every field is optional)."""

    title: str | None = None
    condition: str | None = None
    is_available: bool | None = None
    source_website_id: int | None = None
    canonical_product_id: int | None = None  # only this book's offers


@dataclass(kw_only=True)
class PriceHistory:
    """PriceHistory domain entity representing a price record for a tracked product."""

    id: int | None = None
    product_id: int
    price: float
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


# A product keeps one price point per day: the day's latest price (decided
# Nov 25, 2026). The day turns at midnight in São Paulo (decided Dec 1, 2026).
PRICE_DAY_ZONE = ZoneInfo("America/Sao_Paulo")


def same_price_day(a: datetime, b: datetime) -> bool:
    """True when two moments fall on the same day in São Paulo."""

    def day(moment: datetime):
        if moment.tzinfo is None:  # stored as naive UTC
            moment = moment.replace(tzinfo=UTC)
        return moment.astimezone(PRICE_DAY_ZONE).date()

    return day(a) == day(b)


class ProductCategory(StrEnum):
    """What kind of thing a canonical product is. Books come first."""

    BOOK = "book"


class IdentifierKind(StrEnum):
    """The scheme of a product identifier."""

    ISBN13 = "isbn13"


@dataclass(kw_only=True)
class ProductIdentifier:
    """A code that identifies a canonical product (an ISBN-13, an EAN, ...)."""

    id: int | None = None
    kind: IdentifierKind
    value: str

    def __post_init__(self) -> None:
        self.kind = IdentifierKind(self.kind)


@dataclass(kw_only=True)
class CanonicalProduct:
    """The product itself, independent of any store.

    Offers (today's ``Product``) point to it. Category-specific data (author,
    publisher, ...) lives in ``attributes``, so a new category needs no new
    columns.
    """

    id: int | None = None
    category: ProductCategory
    title: str
    attributes: dict = field(default_factory=dict)
    identifiers: list[ProductIdentifier] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        self.category = ProductCategory(self.category)


@dataclass(frozen=True, kw_only=True)
class BookMetadata:
    """What a book metadata source knows about a book."""

    isbn13: str
    title: str
    subtitle: str | None = None
    authors: tuple[str, ...] = ()
    publisher: str | None = None
    year: int | None = None
    page_count: int | None = None
    synopsis: str | None = None
    cover_url: str | None = None


@dataclass(frozen=True, kw_only=True)
class BookWork:
    """A book in all its editions, as a title search finds it (6e-5)."""

    work_id: str
    title: str
    authors: tuple[str, ...] = ()
    cover_url: str | None = None
    edition_count: int = 0


@dataclass(frozen=True, kw_only=True)
class BookEdition:
    """One edition of a work, identified by its ISBN-13 (6e-5)."""

    isbn13: str
    title: str
    subtitle: str | None = None
    publisher: str | None = None
    year: int | None = None
    cover_url: str | None = None


@dataclass(frozen=True, kw_only=True)
class QueuedProduct:
    """A product a collector should look up at a store, and when that store last
    gave it a price (None: never). Collectors check the stalest first."""

    kind: IdentifierKind
    value: str
    last_checked_at: datetime | None = None


# ── Public read model (the comparator pages) ──────────────────────────────────


# A price no store confirmed for longer than this is no longer today's price
# (6i-5): a store that blocks the collectors keeps its last price forever.
CURRENT_PRICE_MAX_AGE = timedelta(days=7)


def is_current_price(checked_at: datetime | None, as_of: datetime) -> bool:
    """Is a price last checked at ``checked_at`` still today's price?"""
    return checked_at is None or as_of - checked_at <= CURRENT_PRICE_MAX_AGE


@dataclass(frozen=True, kw_only=True)
class PublicOffer:
    """One store's offer for a book, as a visitor sees it."""

    store: str  # the store's slug, e.g. "estante_virtual"
    url: str
    condition: ProductCondition
    price: float | None
    is_available: bool
    last_checked_at: datetime | None


@dataclass(frozen=True, kw_only=True)
class BookSummary:
    """A book in search results: who wrote it and how cheap it is in stock."""

    isbn13: str
    title: str
    authors: tuple[str, ...] = ()
    cover_url: str | None = None
    lowest_new: float | None = None
    lowest_used: float | None = None
    offer_count: int = 0
    last_checked_at: datetime | None = None  # the latest check of any offer


@dataclass(frozen=True, kw_only=True)
class BookDetail:
    """A book page: the book's metadata and every store's offer."""

    isbn13: str
    title: str
    attributes: dict = field(default_factory=dict)
    offers: tuple[PublicOffer, ...] = ()
    added_at: datetime | None = None  # when the book joined the catalog
    looked_up_at: datetime | None = None  # when the stores were asked for it (6h-3)
    as_of: datetime | None = None  # when the offers were read; None: no price is old

    def lowest(self, condition: ProductCondition) -> float | None:
        """The price of the best offer in this condition ("from R$ X")."""
        best = self.best_offer(condition)
        return best.price if best else None

    def best_offer(self, condition: ProductCondition) -> PublicOffer | None:
        """The cheapest offer in this condition (rule: offers out of stock or
        with an old price are listed, but never count)."""
        priced = [
            (o.price, o)
            for o in self.offers
            if o.condition == condition
            and o.is_available
            and o.price is not None
            and self.is_current(o)
        ]
        return min(priced, key=lambda pair: pair[0])[1] if priced else None

    def is_current(self, offer: PublicOffer) -> bool:
        """Is this offer's price still today's price?"""
        return self.as_of is None or is_current_price(offer.last_checked_at, self.as_of)

    def summary(self) -> "BookSummary":
        """The book reduced to a search result."""
        return BookSummary(
            isbn13=self.isbn13,
            title=self.title,
            authors=tuple(self.attributes.get("authors", ())),
            cover_url=self.attributes.get("cover_url"),
            lowest_new=self.lowest(ProductCondition.NEW),
            lowest_used=self.lowest(ProductCondition.USED),
            offer_count=len(self.offers),
            last_checked_at=max(
                (o.last_checked_at for o in self.offers if o.last_checked_at),
                default=None,
            ),
        )


@dataclass(frozen=True, kw_only=True)
class DailyLow:
    """The lowest price seen for a book on one day, per condition."""

    day: date
    condition: ProductCondition
    price: float


class VerdictStatus(StrEnum):
    """Is the current price a good one, judged against the book's history."""

    GOOD = "good"  # at or below the 25th percentile and past the margin
    NORMAL = "normal"
    HIGH = "high"  # at or above the 75th percentile and past the margin: wait
    LEARNING = "learning"  # not enough history yet
    NO_OFFER = "no_offer"  # nothing in stock at a current price


@dataclass(frozen=True, kw_only=True)
class PriceVerdict:
    """The price verdict for one condition (new or used) of a book.

    ``low``, ``high``, ``p25`` and ``p75`` describe the daily lows of the
    window with outliers removed; they are None when there is no history.
    """

    condition: ProductCondition
    status: VerdictStatus
    current: float | None
    days: int
    low: float | None = None
    high: float | None = None
    p25: float | None = None
    p75: float | None = None
