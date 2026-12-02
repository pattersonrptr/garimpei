"""Give the catalog's books without a cover the one Open Library has.

New books already get it when they are created; this fills the ones created
before (Phase 6, slice 6d-1). Safe to run again: books with a cover are skipped.

Usage (from backend/):
    python -m src.scripts.fill_covers
"""

import sys

from src.app.catalog.adapters.open_library_covers import OpenLibraryCovers
from src.app.catalog.covers import FillMissingCoversUseCase
from src.app.catalog.persistence.repositories import CanonicalProductRepository
from src.app.infrastructure.database_config import SessionLocal


def main() -> int:
    db = SessionLocal()
    try:
        report = FillMissingCoversUseCase(
            CanonicalProductRepository(db), OpenLibraryCovers()
        ).execute()
    finally:
        db.close()
    print(
        f"{report.filled} covers filled, {report.still_missing} books still without one"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
