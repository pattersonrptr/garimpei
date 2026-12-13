from datetime import UTC, datetime

from src.app.alerts.entities import (
    AlertLimits,
    LimitViolation,
    Listing,
    MyAlert,
    NoticeHistory,
)
from src.app.alerts.entities import NotificationLog as NotificationLogEntity
from src.app.alerts.entities import PriceAlert as PriceAlertEntity
from src.app.alerts.notification_text import alert_subject
from src.app.alerts.ports import (
    AlertLimitsReader,
    AlertMailer,
    AlertOwnerReader,
    Listings,
    NotificationLogRepositoryInterface,
    PriceAlertRepositoryInterface,
    ProductSnapshotReader,
    StoreReader,
)
from src.config.logging_config import get_logger

logger = get_logger(__name__)


class CreatePriceAlertUseCase:
    """Create a new price alert for a user. Every alert is on a book (6g-2):
    none is linked to a SearchConfig."""

    def __init__(self, price_alert_repo: PriceAlertRepositoryInterface):
        self.price_alert_repo = price_alert_repo

    def execute(self, price_alert: PriceAlertEntity) -> PriceAlertEntity:
        price_alert.search_config_id = None
        return self.price_alert_repo.create(price_alert)


class GetPriceAlertByIdUseCase:
    """Retrieve a single price alert by its id."""

    def __init__(self, price_alert_repo: PriceAlertRepositoryInterface):
        self.price_alert_repo = price_alert_repo

    def execute(self, price_alert_id: int) -> PriceAlertEntity | None:
        return self.price_alert_repo.get_by_id(price_alert_id)


class GetPriceAlertsByUserIdUseCase:
    """Retrieve all price alerts for a given user."""

    def __init__(self, price_alert_repo: PriceAlertRepositoryInterface):
        self.price_alert_repo = price_alert_repo

    def execute(self, user_id: int) -> list[PriceAlertEntity]:
        return self.price_alert_repo.get_by_user_id(user_id)


class ListPriceAlertsUseCase:
    """List all price alerts with pagination and sorting."""

    def __init__(self, price_alert_repo: PriceAlertRepositoryInterface):
        self.price_alert_repo = price_alert_repo

    def execute(
        self,
        limit: int = 10,
        offset: int = 0,
        sort_by: str | None = None,
        sort_order: str | None = None,
        user_id: int | None = None,
    ) -> tuple[list[PriceAlertEntity], int]:
        return self.price_alert_repo.get_all(
            limit=limit,
            offset=offset,
            sort_by=sort_by,
            sort_order=sort_order,
            user_id=user_id,
        )


class CountPriceAlertsUseCase:
    def __init__(self, alerts: PriceAlertRepositoryInterface):
        self.alerts = alerts

    def execute(self, active_only: bool = False) -> int:
        """How many alerts there are, soft-deleted ones left out; only the
        active ones with ``active_only``."""
        return self.alerts.count(active_only=active_only)


class CountAlertsByUserUseCase:
    def __init__(self, alerts: PriceAlertRepositoryInterface):
        self.alerts = alerts

    def execute(self, user_ids: list[int]) -> dict[int, int]:
        """How many alerts each user keeps (active or paused, soft-deleted
        ones left out), keyed by id; 0 for a user without alerts."""
        counts = self.alerts.count_by_user_ids(user_ids)
        return {user_id: counts.get(user_id, 0) for user_id in user_ids}


class UpdatePriceAlertUseCase:
    """Update an existing price alert. Only book alerts are updated since
    6g-2 (the API refuses the others), so none is linked to a SearchConfig."""

    def __init__(self, price_alert_repo: PriceAlertRepositoryInterface):
        self.price_alert_repo = price_alert_repo

    def execute(
        self, price_alert_id: int, price_alert: PriceAlertEntity
    ) -> PriceAlertEntity | None:
        if not self.price_alert_repo.get_by_id(price_alert_id):
            return None
        price_alert.search_config_id = None
        return self.price_alert_repo.update(price_alert_id, price_alert)


class DeletePriceAlertUseCase:
    """Soft-delete a price alert."""

    def __init__(self, price_alert_repo: PriceAlertRepositoryInterface):
        self.price_alert_repo = price_alert_repo

    def execute(self, price_alert_id: int) -> bool:
        if not self.price_alert_repo.get_by_id(price_alert_id):
            return False
        return self.price_alert_repo.delete(price_alert_id)


class CreateNotificationLogUseCase:
    """Record a new notification log entry."""

    def __init__(self, notification_log_repo: NotificationLogRepositoryInterface):
        self.notification_log_repo = notification_log_repo

    def execute(self, notification_log: NotificationLogEntity) -> NotificationLogEntity:
        return self.notification_log_repo.create(notification_log)


class GetNotificationLogByIdUseCase:
    """Retrieve a single notification log by its id."""

    def __init__(self, notification_log_repo: NotificationLogRepositoryInterface):
        self.notification_log_repo = notification_log_repo

    def execute(self, notification_log_id: int) -> NotificationLogEntity | None:
        return self.notification_log_repo.get_by_id(notification_log_id)


class GetNotificationLogsByPriceAlertIdUseCase:
    """Retrieve all notification logs for a given price alert."""

    def __init__(self, notification_log_repo: NotificationLogRepositoryInterface):
        self.notification_log_repo = notification_log_repo

    def execute(self, price_alert_id: int) -> list[NotificationLogEntity]:
        return self.notification_log_repo.get_by_price_alert_id(price_alert_id)


class ListNotificationLogsUseCase:
    """List all notification logs with pagination and sorting."""

    def __init__(self, notification_log_repo: NotificationLogRepositoryInterface):
        self.notification_log_repo = notification_log_repo

    def execute(
        self,
        limit: int = 10,
        offset: int = 0,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> tuple[list[NotificationLogEntity], int]:
        return self.notification_log_repo.get_all(
            limit=limit, offset=offset, sort_by=sort_by, sort_order=sort_order
        )


class DeleteNotificationLogUseCase:
    """Delete a notification log by id."""

    def __init__(self, notification_log_repo: NotificationLogRepositoryInterface):
        self.notification_log_repo = notification_log_repo

    def execute(self, notification_log_id: int) -> bool:
        return self.notification_log_repo.delete(notification_log_id)


class OpportunityNotifier:
    """Tell one alert's owner about one listing under their max price.

    Shared by the "a product was scraped" flow and the "an alert changed"
    flow. Each alert and product pair is notified at most once (dedup).
    """

    def __init__(
        self,
        notification_log_repo: NotificationLogRepositoryInterface,
        owners: AlertOwnerReader,
        price_alert_repo: PriceAlertRepositoryInterface,
        mailer: AlertMailer,
    ):
        self.notification_log_repo = notification_log_repo
        self.owners = owners
        self.price_alert_repo = price_alert_repo
        self.mailer = mailer

    def notify(
        self,
        alert: PriceAlertEntity,
        product: Listing,
        current_price: float,
        source_website_name: str,
    ) -> NotificationLogEntity | None:
        """Send the email and log it. Returns None when skipped."""
        alert_id = alert.id
        product_id = product.id
        if alert_id is None or alert.user_id is None or product_id is None:
            return None

        if self.notification_log_repo.exists_for_alert_and_product(
            price_alert_id=alert_id,
            product_id=product_id,
        ):
            logger.debug(
                "Skipping alert %s for product %s: already notified",
                alert_id,
                product_id,
            )
            return None

        user = self.owners.get_by_id(alert.user_id)
        if not user:
            logger.warning(
                "User %s not found for alert %s, skipping", alert.user_id, alert_id
            )
            return None
        if not user.is_active:
            logger.info(
                "User %s is deactivated, skipping alert %s", alert.user_id, alert_id
            )
            return None

        result = self.mailer.send_price_alert_email(
            to_email=user.email,
            search_term=alert.search_term,
            product_title=product.title,
            product_price=current_price,
            max_price=alert.max_price,
            product_url=product.url,
            source_website_name=source_website_name,
        )

        subject = alert_subject(alert.search_term, current_price, source_website_name)
        created_log = self.notification_log_repo.create(
            NotificationLogEntity(
                price_alert_id=alert_id,
                user_id=alert.user_id,
                product_id=product_id,
                email_to=user.email,
                subject=subject,
                status="sent" if result.success else "failed",
                error_message=result.error_message,
            )
        )

        if result.success:
            alert.last_triggered_at = datetime.now(UTC)
            self.price_alert_repo.update(alert_id, alert)
            logger.info(
                "Notification sent for alert %s -> product %s (user: %s)",
                alert_id,
                product_id,
                user.email,
            )
        else:
            logger.warning(
                "Email failed for alert %s -> product %s: %s",
                alert_id,
                product_id,
                result.error_message,
            )
        return created_log


class NotifyAlertOpportunitiesUseCase:
    """When an alert is created or changed, check the offers already collected.

    Without this, raising an alert's max price (or creating an alert on a book
    already in the catalog) found nothing until the next collection. Paused
    alerts, and the keyword alerts left until 6g-6, send nothing.
    """

    def __init__(
        self,
        listings: Listings,
        price_alert_repo: PriceAlertRepositoryInterface,
        notification_log_repo: NotificationLogRepositoryInterface,
        owners: AlertOwnerReader,
        stores: StoreReader,
        mailer: AlertMailer,
    ):
        notifier = OpportunityNotifier(
            notification_log_repo, owners, price_alert_repo, mailer
        )
        self.book_alerts = EvaluateBookAlertsUseCase(
            listings, price_alert_repo, stores, notifier
        )

    def execute(self, alert: PriceAlertEntity) -> list[NotificationLogEntity]:
        if not alert.is_active or alert.id is None or not alert.is_book_alert:
            return []
        log = self.book_alerts.evaluate_alert(alert)
        return [log] if log is not None and log.status == "sent" else []


class EvaluateBookAlertsUseCase:
    """Check a book's alerts against the book's offers (Phase 4c).

    For each active alert on the book: the cheapest offer in stock, in a
    condition the alert wants, at or under its max price, is sent to the
    owner. One e-mail per alert per check; an alert and offer pair is never
    sent twice (``OpportunityNotifier``), so a further drop on the same offer
    sends nothing (known MVP limit).
    """

    MAX_OFFERS = 200

    def __init__(
        self,
        listings: Listings,
        price_alert_repo: PriceAlertRepositoryInterface,
        stores: StoreReader,
        notifier: OpportunityNotifier,
    ):
        self.listings = listings
        self.price_alert_repo = price_alert_repo
        self.stores = stores
        self.notifier = notifier

    def execute(self, canonical_product_id: int) -> list[NotificationLogEntity]:
        """Every active alert on the book. Returns the e-mails sent."""
        alerts = self.price_alert_repo.get_active_by_book(canonical_product_id)
        if not alerts:
            return []
        offers = self._offers(canonical_product_id)
        sent = []
        for alert in alerts:
            log = self._notify_best(alert, offers)
            if log is not None and log.status == "sent":
                sent.append(log)
        return sent

    def evaluate_alert(self, alert: PriceAlertEntity) -> NotificationLogEntity | None:
        """One alert (just created or changed)."""
        if not alert.is_active or alert.canonical_product_id is None:
            return None
        return self._notify_best(alert, self._offers(alert.canonical_product_id))

    def _offers(self, canonical_product_id: int) -> list[Listing]:
        return self.listings.available_offers_for_book(
            canonical_product_id, limit=self.MAX_OFFERS
        )

    def _notify_best(
        self, alert: PriceAlertEntity, offers: list[Listing]
    ) -> NotificationLogEntity | None:
        wanted = [
            (offer.price, offer)
            for offer in offers
            if offer.price is not None
            and offer.price <= alert.max_price
            and offer.is_available is not False
            and alert.accepts_condition(offer.condition)
        ]
        if not wanted:
            return None
        price, best = min(wanted, key=lambda priced: priced[0])
        site = self.stores.get_by_id(best.store_id)
        return self.notifier.notify(
            alert, best, price, site.name if site else "Unknown"
        )


class ListMyAlertsUseCase:
    """A user's product alerts with each product today and the e-mails sent.

    Keyword alerts are left out: they no longer show on the user's screens
    (Phase 5). Active alerts first, then the newest.
    """

    def __init__(
        self,
        price_alert_repo: PriceAlertRepositoryInterface,
        products: ProductSnapshotReader,
        notification_log_repo: NotificationLogRepositoryInterface,
    ):
        self.price_alert_repo = price_alert_repo
        self.products = products
        self.notification_log_repo = notification_log_repo

    def execute(self, user_id: int) -> list[MyAlert]:
        alerts = [
            a for a in self.price_alert_repo.get_by_user_id(user_id) if a.is_book_alert
        ]
        if not alerts:
            return []
        alerts.sort(key=lambda a: (not a.is_active, -a.created_at.timestamp()))
        snapshots = self.products.snapshots(
            sorted({a.canonical_product_id for a in alerts if a.canonical_product_id})
        )
        history = self.notification_log_repo.sent_history(
            [a.id for a in alerts if a.id is not None]
        )
        return [
            MyAlert(
                alert=alert,
                product=snapshots.get(alert.canonical_product_id or 0),
                notices=history.get(alert.id or 0, NoticeHistory()),
            )
            for alert in alerts
        ]


def _active_alert_violation(
    active_alerts: int, limits: AlertLimits
) -> LimitViolation | None:
    if limits.max_active_alerts is None or active_alerts < limits.max_active_alerts:
        return None
    return LimitViolation(
        title="Alert limit reached",
        detail=(
            f"Your {limits.plan_name} plan allows up to "
            f"{limits.max_active_alerts} active alerts. "
            f"Upgrade your plan for more."
        ),
        pointer="/data/attributes/is_active",
        meta={
            "limit": "max_active_alerts",
            "value": limits.max_active_alerts,
            "plan": limits.plan_name,
        },
    )


def _frequency_violation(
    frequency_minutes: int, limits: AlertLimits
) -> LimitViolation | None:
    if frequency_minutes >= limits.min_frequency_minutes:
        return None
    return LimitViolation(
        title="Frequency too high for your plan",
        detail=(
            f"Your {limits.plan_name} plan allows minimum frequency of "
            f"{limits.min_frequency_minutes} minutes. "
            f"Upgrade your plan for faster checks."
        ),
        pointer="/data/attributes/frequency_minutes",
        meta={
            "limit": "min_frequency_minutes",
            "value": limits.min_frequency_minutes,
            "plan": limits.plan_name,
        },
    )


def _source_violation(source_count: int, limits: AlertLimits) -> LimitViolation | None:
    if limits.max_sources is None or source_count <= limits.max_sources:
        return None
    return LimitViolation(
        title="Source limit reached",
        detail=(
            f"Your {limits.plan_name} plan allows up to "
            f"{limits.max_sources} sources per alert. "
            f"Upgrade your plan for more."
        ),
        pointer="/data/attributes/source_website_ids",
        meta={
            "limit": "max_sources",
            "value": limits.max_sources,
            "plan": limits.plan_name,
        },
    )


class CheckAlertLimitsUseCase:
    """Does an alert fit the user's plan? The first broken limit is reported:
    active alerts, then frequency, then stores."""

    def __init__(
        self, limits: AlertLimitsReader, alerts: PriceAlertRepositoryInterface
    ):
        self.limits = limits
        self.alerts = alerts

    def for_new_alert(
        self, user_id: int, frequency_minutes: int, source_count: int
    ) -> LimitViolation | None:
        limits = self.limits.for_user(user_id)
        return (
            _active_alert_violation(self._active_alerts(user_id, limits), limits)
            or _frequency_violation(frequency_minutes, limits)
            or _source_violation(source_count, limits)
        )

    def for_changes(
        self, before: PriceAlertEntity, after: PriceAlertEntity
    ) -> LimitViolation | None:
        """Only what changed is checked: a paused alert turned on, a new
        frequency, a different set of stores."""
        if before.user_id is None:
            return None
        limits = self.limits.for_user(before.user_id)
        if after.is_active and not before.is_active:
            violation = _active_alert_violation(
                self._active_alerts(before.user_id, limits), limits
            )
            if violation:
                return violation
        if after.frequency_minutes != before.frequency_minutes:
            violation = _frequency_violation(after.frequency_minutes, limits)
            if violation:
                return violation
        if set(after.source_website_ids) != set(before.source_website_ids):
            return _source_violation(len(after.source_website_ids), limits)
        return None

    def _active_alerts(self, user_id: int, limits: AlertLimits) -> int:
        if limits.max_active_alerts is None:
            return 0  # unlimited: no need to count
        return self.alerts.count_active_by_user_id(user_id)
