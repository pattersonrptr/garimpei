"""The admin summary (admin module plan, slice 2).

`GetAdminSummaryUseCase` gathers the platform's numbers through admin's own
`PlatformStats` port; the fake below stands in for the other modules.
"""

from src.app.admin.entities import Counts
from src.app.admin.ports import PlatformStats
from src.app.admin.use_cases import GetAdminSummaryUseCase


class FakePlatformStats(PlatformStats):
    def users(self) -> Counts:
        return Counts(total=5, active=4)

    def alerts(self) -> Counts:
        return Counts(total=3, active=2)

    def products(self) -> int:
        return 40

    def stores(self) -> Counts:
        return Counts(total=6, active=5)


def test_the_summary_has_the_counts_of_each_module():
    summary = GetAdminSummaryUseCase(FakePlatformStats()).execute()

    assert summary.users == Counts(total=5, active=4)
    assert summary.alerts == Counts(total=3, active=2)
    assert summary.products == 40
    assert summary.stores == Counts(total=6, active=5)
