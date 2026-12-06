"""Builds alerts use cases from a database session.

Alerts' own controller and catalog's controllers call these factories with
the request's database session, so they never see alerts' adapters
(listings, stores, owners, mailer, keyword searches). The alert e-mail goes
through ``alert_mailer()``, the one place that picks the e-mail sender.
"""

from sqlalchemy.orm import Session

from src.app.accounts import wiring as accounts_wiring
from src.app.alerts.http.validators import PriceAlertValidator
from src.app.alerts.persistence.book_finder import CatalogBookFinder
from src.app.alerts.persistence.keyword_searches import SearchConfigKeywordSearches
from src.app.alerts.persistence.listings import CatalogListings
from src.app.alerts.persistence.mailer import EmailSenderMailer
from src.app.alerts.persistence.owners import UserAccountOwners
from src.app.alerts.persistence.plan_limits import BillingAlertLimits
from src.app.alerts.persistence.repositories import (
    NotificationLogRepository,
    PriceAlertRepository,
)
from src.app.alerts.persistence.stores import StoreReaderOverStores
from src.app.alerts.ports import (
    AlertMailer,
    BookFinder,
    PriceAlertRepositoryInterface,
)
from src.app.alerts.use_cases import (
    CheckAlertLimitsUseCase,
    CountAlertsByUserUseCase,
    CountPriceAlertsUseCase,
    CreatePriceAlertUseCase,
    DeletePriceAlertUseCase,
    EvaluateBookAlertsUseCase,
    EvaluateProductAlertsUseCase,
    NotifyAlertOpportunitiesUseCase,
    OpportunityNotifier,
    SendPriceAlertNotificationUseCase,
    UpdatePriceAlertUseCase,
)
from src.app.billing import wiring as billing_wiring
from src.app.catalog.entities import AlertEvaluation
from src.app.catalog.ports import PriceAlertChecks
from src.app.infrastructure.services.email_service import get_email_sender
from src.app.searches import wiring as searches_wiring
from src.app.stores import wiring as stores_wiring
from src.config import settings


def alert_mailer() -> AlertMailer:
    """The mailer that sends alert e-mails over the EMAIL_BACKEND sender."""
    return EmailSenderMailer(
        get_email_sender(),
        rate_limit_minutes=settings.NOTIFICATION_RATE_LIMIT_MINUTES,
    )


def price_alerts(db: Session) -> PriceAlertRepositoryInterface:
    """Alerts' repository port, for the modules that read who uses a search."""
    return PriceAlertRepository(db)


def _stores(db: Session) -> StoreReaderOverStores:
    return StoreReaderOverStores(stores_wiring.store_by_id(db))


def _owners(db: Session) -> UserAccountOwners:
    return UserAccountOwners(accounts_wiring.user_by_id(db))


def _searches(db: Session) -> SearchConfigKeywordSearches:
    return SearchConfigKeywordSearches(
        create=searches_wiring.create_saved_search(db),
        get=searches_wiring.saved_search_by_id(db),
        find_by_term=searches_wiring.saved_search_by_term(db),
        update=searches_wiring.update_saved_search(db),
    )


def book_finder(db: Session) -> BookFinder:
    """Finds the catalog's book for an alert's ISBN."""
    return CatalogBookFinder(db)


def price_alert_validator(db: Session) -> PriceAlertValidator:
    """Checks create and update requests against stores and books."""
    return PriceAlertValidator(PriceAlertRepository(db), _stores(db), book_finder(db))


def check_alert_limits(db: Session) -> CheckAlertLimitsUseCase:
    """Checks an alert against the limits of its owner's plan (in billing)."""
    return CheckAlertLimitsUseCase(
        BillingAlertLimits(billing_wiring.user_plan_limits(db)),
        PriceAlertRepository(db),
    )


def create_price_alert(db: Session) -> CreatePriceAlertUseCase:
    return CreatePriceAlertUseCase(PriceAlertRepository(db), _searches(db))


def update_price_alert(db: Session) -> UpdatePriceAlertUseCase:
    return UpdatePriceAlertUseCase(PriceAlertRepository(db), _searches(db))


def delete_price_alert(db: Session) -> DeletePriceAlertUseCase:
    return DeletePriceAlertUseCase(PriceAlertRepository(db), _searches(db))


def alert_opportunities(db: Session) -> NotifyAlertOpportunitiesUseCase:
    """Collected listings checked right after an alert is created or changed."""
    return NotifyAlertOpportunitiesUseCase(
        listings=CatalogListings(db),
        price_alert_repo=PriceAlertRepository(db),
        notification_log_repo=NotificationLogRepository(db),
        owners=_owners(db),
        stores=_stores(db),
        mailer=alert_mailer(),
    )


def send_price_alert_notification(db: Session) -> SendPriceAlertNotificationUseCase:
    """The best match for one alert, e-mailed to its owner (staff endpoint)."""
    return SendPriceAlertNotificationUseCase(
        price_alert_repo=PriceAlertRepository(db),
        listings=CatalogListings(db),
        owners=_owners(db),
        stores=_stores(db),
        notification_log_repo=NotificationLogRepository(db),
        mailer=alert_mailer(),
    )


def evaluate_book_alerts(db: Session) -> EvaluateBookAlertsUseCase:
    """Book alerts, checked right after an offer for the book comes in."""
    alerts = PriceAlertRepository(db)
    return EvaluateBookAlertsUseCase(
        listings=CatalogListings(db),
        price_alert_repo=alerts,
        stores=_stores(db),
        notifier=OpportunityNotifier(
            NotificationLogRepository(db),
            _owners(db),
            alerts,
            alert_mailer(),
        ),
    )


def evaluate_product_alerts(db: Session) -> EvaluateProductAlertsUseCase:
    """Active alerts checked against one product (staff endpoint)."""
    return EvaluateProductAlertsUseCase(
        listings=CatalogListings(db),
        price_alert_repo=PriceAlertRepository(db),
        notification_log_repo=NotificationLogRepository(db),
        owners=_owners(db),
        stores=_stores(db),
        mailer=alert_mailer(),
    )


class CatalogAlertChecks(PriceAlertChecks):
    """Catalog's PriceAlertChecks port over alerts' evaluation use cases."""

    def __init__(self, db: Session):
        self.db = db

    def check_book(self, canonical_product_id: int) -> None:
        evaluate_book_alerts(self.db).execute(canonical_product_id)

    def check_product(self, product_id: int) -> AlertEvaluation:
        sent, skipped, stop_reason = evaluate_product_alerts(self.db).execute(
            product_id
        )
        return AlertEvaluation(sent=len(sent), skipped=skipped, stop_reason=stop_reason)


def count_price_alerts(db: Session) -> CountPriceAlertsUseCase:
    """How many alerts there are (the admin summary)."""
    return CountPriceAlertsUseCase(price_alerts(db))


def count_alerts_by_user(db: Session) -> CountAlertsByUserUseCase:
    """How many alerts each user keeps (the admin's user list)."""
    return CountAlertsByUserUseCase(price_alerts(db))
