"""Accounts' UserActivityReader over the use cases of billing and alerts."""

from src.app.accounts.entities import UserActivity
from src.app.accounts.ports import UserActivityReader
from src.app.alerts.use_cases import CountAlertsByUserUseCase
from src.app.billing.use_cases import GetPlanNamesUseCase


class UserActivityOverModules(UserActivityReader):
    def __init__(
        self,
        *,
        plan_names: GetPlanNamesUseCase,
        alert_counts: CountAlertsByUserUseCase,
    ):
        self._plan_names = plan_names
        self._alert_counts = alert_counts

    def for_users(self, user_ids: list[int]) -> dict[int, UserActivity]:
        plans = self._plan_names.execute(user_ids)
        alerts = self._alert_counts.execute(user_ids)
        return {
            user_id: UserActivity(plan=plans[user_id], alert_count=alerts[user_id])
            for user_id in user_ids
        }
