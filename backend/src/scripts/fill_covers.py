"""Give the catalog's books without a cover the one Open Library has.

New books already get it when they are created; this fills the ones created
before (Phase 6, slice 6d-1). Safe to run again: books with a cover are skipped.

Usage (from backend/):
    python -m src.scripts.fill_covers
"""

import sys

from src.app.catalog import wiring
from src.app.infrastructure.database_config import SessionLocal


def main() -> int:
    db = SessionLocal()
    try:
        report = wiring.fill_missing_covers(db).execute()
    finally:
        db.close()
    print(
        f"{report.filled} covers filled, {report.still_missing} books still without one"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
