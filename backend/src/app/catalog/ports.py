from abc import ABC, abstractmethod
from datetime import datetime

from sqlalchemy import ColumnElement

from src.app.catalog.entities import (
    AlertEvaluation,
    BookDetail,
    BookEdition,
    BookMetadata,
    BookSummary,
    BookWork,
    CanonicalProduct,
    DailyLow,
    IdentifierKind,
    ProductListFilters,
    QueuedProduct,
)
from src.app.catalog.entities import PriceHistory as PriceHistoryEntity
from src.app.catalog.entities import Product as ProductEntity


class ProductRepositoryInterface(ABC):
    """
    Interface for Product Repository operations.

    Defines the contract for all product data access operations,
    following the Repository pattern from Domain-Driven Design.
    """

    @abstractmethod
    def create(self, product: ProductEntity) -> ProductEntity:
        """
        Create a new product in the repository.

        Args:
            product: ProductEntity with product data

        Returns:
            ProductEntity: Created product with generated ID

        Raises:
            IntegrityError: If constraints are violated
        """
        raise NotImplementedError

    @abstractmethod
    def get_by_id(self, product_id: int) -> ProductEntity | None:
        """
        Retrieve a product by its unique ID.

        Args:
            product_id: The unique identifier of the product

        Returns:
            ProductEntity if found, None otherwise
        """
        raise NotImplementedError

    @abstractmethod
    def get_by_url(self, url: str) -> ProductEntity | None:
        """
        Retrieve a product by its URL.

        Args:
            url: The product URL

        Returns:
            ProductEntity if found, None otherwise
        """
        raise NotImplementedError

    @abstractmethod
    def get_all(
        self,
        limit: int = 10,
        offset: int = 0,
        sort_by: str | None = None,
        sort_order: str | None = None,
        filters: ProductListFilters | None = None,
    ) -> tuple[list[ProductEntity], int]:
        """
        Retrieve all products with pagination, sorting and optional filters.

        Args:
            limit: Maximum number of products to return
            offset: Number of products to skip
            sort_by: Field name to sort by
            sort_order: Sort order ('asc' or 'desc')

        Returns:
            Tuple of (list of ProductEntity, total count)
        """
        raise NotImplementedError

    @abstractmethod
    def count(self) -> int:
        """How many products there are, available or not."""
        raise NotImplementedError

    @abstractmethod
    def count_stale(self, updated_before: datetime) -> int:
        """Products not updated since ``updated_before`` that no active alert
        finds."""
        raise NotImplementedError

    @abstractmethod
    def delete_stale(self, updated_before: datetime) -> int:
        """Delete the products ``count_stale`` counts; returns how many."""
        raise NotImplementedError

    @abstractmethod
    def update(self, product_id: int, product: ProductEntity) -> ProductEntity | None:
        """
        Update an existing product's information.

        Args:
            product_id: The ID of the product to update
            product: ProductEntity with updated data

        Returns:
            Updated ProductEntity if product exists, None otherwise

        Raises:
            IntegrityError: If update violates constraints
        """
        raise NotImplementedError

    @abstractmethod
    def delete(self, product_id: int) -> bool:
        """
        Delete a product from the repository.

        Args:
            product_id: The ID of the product to delete

        Returns:
            True if product was deleted, False if product not found
        """
        raise NotImplementedError

    @abstractmethod
    def search_by_term_and_sources(
        self,
        search_term: str,
        store_ids: list[int],
        max_price: float | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list["ProductEntity"], int]:
        """
        Search products whose title matches a search term (case-insensitive)
        and belong to one of the given stores.

        Optionally filters by max_price (latest price from price_history).
        Results are sorted by latest price ascending.

        Args:
            search_term: Keyword to match against product title
            store_ids: ids of the stores to search
            max_price: Optional maximum price filter
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            Tuple of (list of ProductEntity with current_price populated, total count)
        """
        raise NotImplementedError


class PriceHistoryRepositoryInterface(ABC):
    """Abstract interface for PriceHistory data access."""

    @abstractmethod
    def create(self, price_history: PriceHistoryEntity) -> PriceHistoryEntity:
        """Persist a new price record and return it with assigned id."""
        ...

    @abstractmethod
    def update(self, price_history: PriceHistoryEntity) -> PriceHistoryEntity:
        """Save a record's new price and time (found by its id)."""
        ...

    @abstractmethod
    def get_by_id(self, price_history_id: int) -> PriceHistoryEntity | None:
        """Retrieve a price record by its primary key."""
        ...

    @abstractmethod
    def get_by_product_id(self, product_id: int) -> list[PriceHistoryEntity]:
        """Return all price records for a given product, ordered by created_at desc."""
        ...

    @abstractmethod
    def get_latest_by_product_id(self, product_id: int) -> PriceHistoryEntity | None:
        """Return the most recent price record for a given product."""
        ...

    @abstractmethod
    def get_all(
        self,
        limit: int = 10,
        offset: int = 0,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> tuple[list[PriceHistoryEntity], int]:
        """Return a paginated list of all price records and the total count."""
        ...

    @abstractmethod
    def delete(self, price_history_id: int) -> bool:
        """Delete a price record by id. Returns True if deleted, False if not found."""
        ...


class CoverSource(ABC):
    """Where a book's cover image can come from when its metadata has none."""

    @abstractmethod
    def cover_for(self, isbn13: str) -> str | None:
        """The cover's URL, or None. Never raises: a cover is optional."""


class BookCovers(ABC):
    """The catalog's books and their covers, for filling the missing ones."""

    @abstractmethod
    def books_without_cover(self) -> list[tuple[int, str]]:
        """(book id, ISBN-13) of every book with no cover yet."""

    @abstractmethod
    def set_cover(self, book_id: int, url: str) -> None:
        """Store the cover's URL, keeping the book's other attributes."""


class BookAdditions(ABC):
    """Who added which book to the catalog, and when (for the daily limits)."""

    @abstractmethod
    def count_by_user_since(self, user_id: int, since: datetime) -> int:
        """How many books this user added from ``since`` on."""

    @abstractmethod
    def count_since(self, since: datetime) -> int:
        """How many books everyone added from ``since`` on."""

    @abstractmethod
    def record(self, user_id: int, book_id: int, at: datetime) -> None:
        """Remember that the user added the book at that moment."""


class PriceLookups(ABC):
    """Asks the collectors to look up one book's prices now (6e-2)."""

    @abstractmethod
    def request(self, isbn13: str) -> None:
        """Queue the lookup. Raises when the queue cannot be reached."""


class BookMetadataUnavailableError(Exception):
    """The metadata source could not answer (network, timeout, server error)."""


class BookMetadataGateway(ABC):
    """What the catalog needs from a book metadata source.

    BrasilAPI, another provider or a test double all plug in here.
    """

    @abstractmethod
    def fetch(self, isbn13: str) -> BookMetadata | None:
        """Metadata for the ISBN-13, or None if the source does not know it.

        Raises:
            BookMetadataUnavailableError: the source could not be reached or failed.
        """
        raise NotImplementedError


class BookEditionsGateway(ABC):
    """Where a title search finds works and a work lists its editions (6e-5).

    Raises BookMetadataUnavailableError when the source cannot answer.
    """

    @abstractmethod
    def search_works(self, term: str, limit: int) -> list[BookWork]: ...

    @abstractmethod
    def editions_of(self, work_id: str) -> list[BookEdition] | None:
        """The work's editions; None when the source does not know the work."""


class CatalogIsbns(ABC):
    """Which of these ISBN-13s the catalog already has."""

    @abstractmethod
    def existing(self, isbns: list[str]) -> set[str]: ...


class CanonicalProductRepositoryInterface(ABC):
    """Storage the catalog needs for canonical products."""

    @abstractmethod
    def get_by_identifier(
        self, kind: IdentifierKind, value: str
    ) -> CanonicalProduct | None:
        """The canonical product that has this identifier, if any."""
        raise NotImplementedError

    @abstractmethod
    def create(self, product: CanonicalProduct) -> CanonicalProduct:
        """Store a new canonical product with its identifiers.

        If another request created a product with the same identifier first,
        returns that one instead of failing.
        """
        raise NotImplementedError


class CollectionQueueRepositoryInterface(ABC):
    """What the collection queue needs: products ordered by how long ago a
    store last priced them."""

    @abstractmethod
    def list_by_staleness(
        self, kind: IdentifierKind, store_id: int
    ) -> list[QueuedProduct]:
        """Every product with an identifier of this kind, the ones whose latest
        price point at this store is oldest first; products the store never
        priced come before all others."""
        raise NotImplementedError


class BookCatalogReader(ABC):
    """What the public pages read: books with their matched offers. Only offers
    linked to a book are public; keyword-alert listings never show."""

    @abstractmethod
    def search(
        self, term: str, limit: int, offset: int
    ) -> tuple[list[BookSummary], int]:
        """Books whose title or authors contain ``term`` (case and accents
        ignored; an empty term matches every book), books with offers in stock
        first, then by title; and the total."""
        raise NotImplementedError

    @abstractmethod
    def get_book(self, isbn13: str) -> BookDetail | None:
        """The book with this ISBN-13 and all its offers, cheapest first."""
        raise NotImplementedError

    @abstractmethod
    def daily_lows(self, isbn13: str, since: datetime) -> list[DailyLow]:
        """The book's lowest price per day and condition from ``since`` on,
        oldest day first (days in Brazil's time zone)."""
        raise NotImplementedError


class ListingScope(ABC):
    """Which listings price alerts found.

    Catalog owns this port and alerts implements it, so catalog's product
    list can narrow to "what my alerts found" without knowing alerts' tables.
    The answer is an SQL condition on catalog's products, so the list keeps
    one query with its paging and sorting.
    """

    @abstractmethod
    def found_by_alerts(
        self,
        *,
        user_id: int | None = None,
        alert_id: int | None = None,
        current_price: ColumnElement | None = None,
        active_only: bool = False,
    ) -> ColumnElement[bool]:
        """True for a listing that a live alert found: the alert's search term
        is in its title and it comes from one of the alert's stores. Only that
        user's alerts (``user_id``) or that one alert (``alert_id``). With
        ``current_price``, the listing's price must also be at or under the
        alert's max price. With ``active_only``, paused alerts do not count."""
        raise NotImplementedError


class PriceAlertChecks(ABC):
    """The price alerts catalog asks to look at a product or book that changed.

    Catalog owns this port and alerts implements it, so catalog's controllers
    trigger the checks without importing alerts.
    """

    @abstractmethod
    def check_book(self, canonical_product_id: int) -> None:
        """Check the book's alerts right after an offer for it came in."""
        raise NotImplementedError

    @abstractmethod
    def check_product(self, product_id: int) -> AlertEvaluation:
        """Check every active alert against one product (staff endpoint)."""
        raise NotImplementedError


class StoreDirectory(ABC):
    """What catalog asks about the stores offers come from.

    Catalog owns this port; an adapter over the stores module implements it.
    """

    @abstractmethod
    def exists(self, store_id: int) -> bool:
        """Whether a store has this id."""
        raise NotImplementedError

    @abstractmethod
    def id_named(self, name: str) -> int | None:
        """The id of the store with this name; None when there is none."""
        raise NotImplementedError
