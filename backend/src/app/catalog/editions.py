"""Search by title: pick an edition (Phase 6, slice 6e-5, decision 12,
docs/plan/phase-6-books-on-demand.md).

A title search lists works (a book in all its editions); picking a work lists
its editions, Brazilian ISBNs first. Only the edition the user picks enters
the catalog, through ``AddBookUseCase`` (6e-1).
"""

from dataclasses import dataclass

from src.app.catalog.entities import BookEdition, BookWork
from src.app.catalog.ports import BookEditionsGateway, CatalogIsbns

WORKS_LIMIT = 10
BRAZILIAN_PREFIXES = ("97885", "97865")


class WorkNotFoundError(Exception):
    """The editions source does not know this work."""


@dataclass(frozen=True)
class EditionChoice:
    edition: BookEdition
    in_catalog: bool  # True: the book page exists, no lookup needed


class SearchWorksUseCase:
    """The works a title search finds."""

    def __init__(self, source: BookEditionsGateway):
        self.source = source

    def execute(self, term: str) -> list[BookWork]:
        return self.source.search_works(term.strip(), WORKS_LIMIT)


def _order(edition: BookEdition) -> tuple[bool, bool, int]:
    """Brazilian first; newest first in each group; unknown year last."""
    return (
        not edition.isbn13.startswith(BRAZILIAN_PREFIXES),
        edition.year is None,
        -(edition.year or 0),
    )


class ListEditionsUseCase:
    """A work's editions to pick from, each ISBN once."""

    def __init__(self, source: BookEditionsGateway, catalog: CatalogIsbns):
        self.source, self.catalog = source, catalog

    def execute(self, work_id: str) -> list[EditionChoice]:
        editions = self.source.editions_of(work_id)
        if editions is None:
            raise WorkNotFoundError(work_id)
        unique: dict[str, BookEdition] = {}
        for edition in editions:
            unique.setdefault(edition.isbn13, edition)
        known = self.catalog.existing(list(unique))
        return [
            EditionChoice(edition=e, in_catalog=e.isbn13 in known)
            for e in sorted(unique.values(), key=_order)
        ]
