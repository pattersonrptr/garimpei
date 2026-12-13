"""Admin's PlatformStats over the use cases of accounts, alerts, catalog,
and stores."""

from src.app.accounts.use_cases import CountUsersUseCase
from src.app.admin.entities import Counts
from src.app.admin.ports import PlatformStats
from src.app.alerts.use_cases import CountPriceAlertsUseCase
from src.app.catalog.use_cases import CountProductsUseCase
from src.app.stores.use_cases import CountStoresUseCase


class PlatformStatsOverModules(PlatformStats):
    def __init__(
        self,
        *,
        users: CountUsersUseCase,
        alerts: CountPriceAlertsUseCase,
        products: CountProductsUseCase,
        stores: CountStoresUseCase,
    ):
        self._users = users
        self._alerts = alerts
        self._products = products
        self._stores = stores

    def users(self) -> Counts:
        return Counts(
            total=self._users.execute(),
            active=self._users.execute(active_only=True),
        )

    def alerts(self) -> Counts:
        return Counts(
            total=self._alerts.execute(),
            active=self._alerts.execute(active_only=True),
        )

    def products(self) -> int:
        return self._products.execute()

    def stores(self) -> Counts:
        return Counts(
            total=self._stores.execute(),
            active=self._stores.execute(active_only=True),
        )
