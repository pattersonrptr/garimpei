"""Search by title: pick an edition (Phase 6, slice 6e-5, decision 12).

A title search lists works (a book in all its editions); a work lists its
editions, Brazilian ISBNs (978-85, 978-65) first, newest first in each group,
each ISBN once, marking the ones already in the catalog. Only the edition the
user picks enters the catalog, through 6e-1.
"""

import pytest

from src.app.catalog.editions import (
    ListEditionsUseCase,
    SearchWorksUseCase,
    WorkNotFoundError,
)
from src.app.catalog.entities import BookEdition, BookWork
from src.app.catalog.ports import BookEditionsGateway, CatalogIsbns


def isbn13(prefix: str, n: int) -> str:
    """A valid ISBN-13 starting with ``prefix`` (e.g. "97885") for each n."""
    body = f"{prefix}{n:0{12 - len(prefix)}d}"
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(body))
    return body + str((10 - total % 10) % 10)


BR_85 = isbn13("97885", 1)
BR_65 = isbn13("97865", 2)
US = isbn13("97803", 3)
UK = isbn13("97818", 4)

WORK_ID = "OL1003040W"


class FakeEditions(BookEditionsGateway):
    def __init__(self, works=(), editions=None):
        self.works, self.editions = list(works), editions
        self.searched = []

    def search_works(self, term, limit):
        self.searched.append((term, limit))
        return self.works

    def editions_of(self, work_id):
        return self.editions


class FakeCatalog(CatalogIsbns):
    def __init__(self, isbns=()):
        self.isbns = set(isbns)

    def existing(self, isbns):
        return self.isbns & set(isbns)


def edition(isbn, year=None, title="Dom Casmurro", **extra):
    return BookEdition(isbn13=isbn, title=title, year=year, **extra)


def listed(editions, in_catalog=()):
    use_case = ListEditionsUseCase(
        FakeEditions(editions=editions), FakeCatalog(in_catalog)
    )
    return use_case.execute(WORK_ID)


class TestSearchWorks:
    def test_returns_the_works_the_source_finds_for_the_title(self):
        work = BookWork(
            work_id=WORK_ID,
            title="Dom Casmurro",
            authors=("Machado de Assis",),
            edition_count=114,
        )
        source = FakeEditions(works=[work])

        works = SearchWorksUseCase(source).execute("  dom casmurro ")

        assert works == [work]
        assert [term for term, _ in source.searched] == ["dom casmurro"]


class TestListEditions:
    def test_brazilian_editions_come_first(self):
        editions = listed(
            [
                edition(US, 2016),
                edition(BR_85, 2002),
                edition(UK, 2020),
                edition(BR_65, 2019),
            ]
        )

        assert [e.edition.isbn13 for e in editions][:2] == [BR_65, BR_85]

    def test_newest_first_within_each_group_and_unknown_year_last(self):
        old_br, new_br, undated_br = (
            isbn13("97885", 10),
            isbn13("97885", 11),
            isbn13("97885", 12),
        )
        old_us, new_us = isbn13("97803", 20), isbn13("97803", 21)

        editions = listed(
            [
                edition(undated_br),
                edition(old_us, 1999),
                edition(old_br, 2000),
                edition(new_us, 2011),
                edition(new_br, 2019),
            ]
        )

        assert [e.edition.isbn13 for e in editions] == [
            new_br,
            old_br,
            undated_br,
            new_us,
            old_us,
        ]

    def test_an_isbn_listed_twice_shows_once(self):
        editions = listed(
            [
                edition(BR_85, 2016, publisher="Penguin-Companhia"),
                edition(BR_85, 2016, publisher="Penguin"),
            ]
        )

        assert [e.edition.isbn13 for e in editions] == [BR_85]
        assert editions[0].edition.publisher == "Penguin-Companhia"

    def test_editions_already_in_the_catalog_are_marked(self):
        editions = listed([edition(BR_85, 2016), edition(US, 2011)], in_catalog=[US])

        marks = {e.edition.isbn13: e.in_catalog for e in editions}
        assert marks == {BR_85: False, US: True}

    def test_a_work_with_no_editions_lists_nothing(self):
        assert listed([]) == []

    def test_an_unknown_work_is_not_found(self):
        use_case = ListEditionsUseCase(FakeEditions(editions=None), FakeCatalog())

        with pytest.raises(WorkNotFoundError):
            use_case.execute("OL0W")
