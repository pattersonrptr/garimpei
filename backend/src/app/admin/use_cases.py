from src.app.admin.entities import AdminSummary
from src.app.admin.ports import PlatformStats


class GetAdminSummaryUseCase:
    def __init__(self, stats: PlatformStats):
        self.stats = stats

    def execute(self) -> AdminSummary:
        """The platform's counts."""
        return AdminSummary(
            users=self.stats.users(),
            alerts=self.stats.alerts(),
            products=self.stats.products(),
            stores=self.stats.stores(),
        )
