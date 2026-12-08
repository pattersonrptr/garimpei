"""Builds catalog's adapters and composed use cases.

Catalog's controllers call these factories with the request's database
session, so they depend on catalog's ports and use cases, never on the
concrete repositories or the book metadata client.
"""

from sqlalchemy.orm import Session

from src.app.catalog.adapters.brasilapi_books import BrasilApiBookMetadata
from src.app.catalog.adapters.celery_price_lookups import (
    CeleryPriceLookups,
    celery_client,
)
from src.app.catalog.adapters.open_library_books import OpenLibraryBooks
from src.app.catalog.adapters.open_library_covers import OpenLibraryCovers
from src.app.catalog.adapters.open_library_editions import OpenLibraryEditions
from src.app.catalog.adapters.stores import StoreDirectoryOverStores
from src.app.catalog.book_additions import AddBookUseCase
from src.app.catalog.covers import BookMetadataWithCover, FillMissingCoversUseCase
from src.app.catalog.metadata import FallbackBookMetadata
from src.app.catalog.persistence.repositories import (
    BookAdditionRepository,
    BookCatalogRepository,
    CanonicalProductRepository,
    PriceHistoryRepository,
    ProductRepository,
)
from src.app.catalog.ports import (
    BookCatalogReader,
    BookEditionsGateway,
    BookMetadataGateway,
    CatalogIsbns,
    ListingScope,
    PriceHistoryRepositoryInterface,
    PriceLookups,
    ProductRepositoryInterface,
    StoreDirectory,
)
from src.app.catalog.use_cases import (
    CountProductsUseCase,
    DeleteStaleProductsUseCase,
    GetOrCreateBookByIsbnUseCase,
    IngestOfferUseCase,
    ListCollectionQueueUseCase,
)
from src.app.stores import wiring as stores_wiring


def products(
    db: Session, scope: ListingScope | None = None
) -> ProductRepositoryInterface:
    """Listings; ``scope`` narrows lists to what alerts found."""
    return ProductRepository(db, scope)


def price_histories(db: Session) -> PriceHistoryRepositoryInterface:
    return PriceHistoryRepository(db)


def book_catalog(db: Session) -> BookCatalogReader:
    """The read model behind the public book pages."""
    return BookCatalogRepository(db)


def stores(db: Session) -> StoreDirectory:
    """The stores offers come from (over the stores module)."""
    return StoreDirectoryOverStores(
        stores_wiring.store_by_id(db), stores_wiring.store_by_name(db)
    )


def book_metadata() -> BookMetadataGateway:
    """Where a new ISBN's title, authors and cover come from: BrasilAPI, then
    Open Library (imported books); covers from Open Library when missing."""
    return BookMetadataWithCover(
        FallbackBookMetadata(BrasilApiBookMetadata(), OpenLibraryBooks()),
        OpenLibraryCovers(),
    )


def book_editions() -> BookEditionsGateway:
    """Where a title search finds works and their editions (6e-5)."""
    return OpenLibraryEditions()


def catalog_isbns(db: Session) -> CatalogIsbns:
    """Which ISBNs the catalog already has."""
    return CanonicalProductRepository(db)


def fill_missing_covers(db: Session) -> FillMissingCoversUseCase:
    """Covers for the books created before the cover chain existed."""
    return FillMissingCoversUseCase(CanonicalProductRepository(db), OpenLibraryCovers())


def add_book(
    db: Session, metadata: BookMetadataGateway, lookups: PriceLookups
) -> AddBookUseCase:
    """A signed-in user adds a book; its price lookup goes to the scrapers."""
    return AddBookUseCase(
        products=CanonicalProductRepository(db),
        metadata=metadata,
        additions=BookAdditionRepository(db),
        lookups=lookups,
    )


def price_lookups() -> PriceLookups:
    """Asks the scrapers to look up one book's prices (a Celery task)."""
    return CeleryPriceLookups(celery_client())


def ingest_offer(db: Session, metadata: BookMetadataGateway) -> IngestOfferUseCase:
    """A collector's offer: the book (created from its ISBN), the listing and
    its price point."""
    return IngestOfferUseCase(
        get_book=GetOrCreateBookByIsbnUseCase(CanonicalProductRepository(db), metadata),
        offers=ProductRepository(db),
        prices=PriceHistoryRepository(db),
    )


def collection_queue(db: Session) -> ListCollectionQueueUseCase:
    """The books the daily collection should look up next."""
    return ListCollectionQueueUseCase(CanonicalProductRepository(db))


def count_products(db: Session) -> CountProductsUseCase:
    """How many products there are (the admin summary)."""
    return CountProductsUseCase(ProductRepository(db))


def delete_stale_products(
    db: Session, scope: ListingScope
) -> DeleteStaleProductsUseCase:
    """The admin's cleanup; ``scope`` tells which listings active alerts find."""
    return DeleteStaleProductsUseCase(ProductRepository(db, scope))
