from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.app.accounts.entities import User as UserEntity
from src.app.accounts.http.auth import (
    can_access_owned_resource,
    get_current_active_user,
    is_staff_or_superuser,
)
from src.app.alerts import wiring
from src.app.alerts.entities import PriceAlert as PriceAlertEntity
from src.app.alerts.http.limits import limit_error
from src.app.alerts.http.price_alert_presenter import (
    PriceAlertPresenter,
)
from src.app.alerts.http.price_alert_schema import (
    PriceAlertCreateRequest,
    PriceAlertReadResponse,
    PriceAlertsCollectionResponse,
    PriceAlertUpdateRequest,
)
from src.app.alerts.http.validators import PriceAlertValidator
from src.app.alerts.persistence.repositories import PriceAlertRepository
from src.app.alerts.use_cases import (
    GetPriceAlertByIdUseCase,
    GetPriceAlertsByUserIdUseCase,
    ListPriceAlertsUseCase,
    NotifyAlertOpportunitiesUseCase,
)
from src.app.infrastructure.database_config import get_db
from src.config.logging_config import get_logger

router = APIRouter(tags=["price_alerts"], prefix="/price-alerts")

BOOK_ALERT_FREQUENCY = 1440  # minutes

logger = get_logger(__name__)


def get_price_alert_repository(db=Depends(get_db)) -> PriceAlertRepository:
    """Dependency injection for PriceAlertRepository."""
    return PriceAlertRepository(db)


def get_alert_opportunities_use_case(
    db=Depends(get_db),
) -> NotifyAlertOpportunitiesUseCase:
    """The use case that checks collected listings when an alert changes."""
    return wiring.alert_opportunities(db)


def get_price_alert_validator(db=Depends(get_db)) -> PriceAlertValidator:
    """Dependency injection for PriceAlertValidator."""
    return wiring.price_alert_validator(db)


@router.post("/", response_model=PriceAlertReadResponse, status_code=201)
def create_price_alert(
    price_alert_in: PriceAlertCreateRequest,
    price_alert_validator: PriceAlertValidator = Depends(get_price_alert_validator),
    current_user: UserEntity = Depends(get_current_active_user),
    opportunities: NotifyAlertOpportunitiesUseCase = Depends(
        get_alert_opportunities_use_case
    ),
    db: Session = Depends(get_db),
):
    """
    Create a new price alert. Regular users can only access their own alerts; staff can access all.

    Every alert is on a book (6g-2): the request sends its ``isbn``, and the
    alert takes the book's title.

    Returns:
        - 201: Price alert created successfully
        - 400: Validation errors (invalid type)
        - 403: Permission denied
        - 404: Book or referenced source website not found
        - 409: Alert already exists on this book and condition
        - 422: Invalid field values, or no isbn
    """
    logger.info(
        f"Creating new price alert: '{price_alert_in.data.attributes.isbn}'",
        extra={"action": "create_price_alert", "user_id": current_user.id},
    )

    validation_errors = price_alert_validator.validate_create_request(price_alert_in)
    if validation_errors:
        logger.warning(
            f"Price alert creation validation failed: {len(validation_errors)} errors",
            extra={
                "action": "price_alert_validation_failed",
                "user_id": current_user.id,
            },
        )
        return PriceAlertPresenter.handle_validation_errors(validation_errors)

    attrs = price_alert_in.data.attributes

    # A book alert is checked whenever an offer for the book comes in, and
    # books are collected once a day: its frequency is always a day.
    frequency_minutes = BOOK_ALERT_FREQUENCY
    violation = wiring.check_alert_limits(db).for_new_alert(
        current_user.id, frequency_minutes, len(attrs.source_website_ids)
    )
    if violation:
        return PriceAlertPresenter.handle_validation_errors([limit_error(violation)])

    book = wiring.book_finder(db).find_by_isbn(attrs.isbn)
    price_alert_entity = PriceAlertEntity(
        search_term=book.title[:255],
        canonical_product_id=book.id,
        condition=attrs.condition or "any",
        max_price=attrs.max_price,
        is_active=attrs.is_active,
        frequency_minutes=frequency_minutes,
        # Regular users always own the alerts they create; staff may create
        # alerts on behalf of another user.
        user_id=attrs.user_id
        if is_staff_or_superuser(current_user)
        else current_user.id,
        source_website_ids=attrs.source_website_ids,
    )

    created = wiring.create_price_alert(db).execute(price_alert_entity)
    opportunities.execute(created)

    logger.info(
        f"Price alert created: '{created.search_term}' (ID: {created.id})",
        extra={
            "action": "price_alert_created",
            "price_alert_id": created.id,
            "user_id": current_user.id,
        },
    )
    return PriceAlertPresenter.handle_success(created)


@router.get("/", response_model=PriceAlertsCollectionResponse)
def list_price_alerts(
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: str | None = Query(default=None),
    sort_order: str | None = Query(default="desc", pattern="^(asc|desc)$"),
    scope: str = Query(default="mine", pattern="^(mine|all)$"),
    price_alert_repo: PriceAlertRepository = Depends(get_price_alert_repository),
    current_user: UserEntity = Depends(get_current_active_user),
):
    """
    List price alerts with pagination.

    Everyone gets their own alerts by default ("My alerts"). Staff can ask
    for every user's alerts with ``scope=all``: the Celery service user does
    this to find the active alerts to check. ``scope=all`` is ignored for
    regular users.

    Returns:
        - 200: Collection of price alerts with pagination meta
        - 403: Permission denied
    """
    logger.debug(
        f"Listing price alerts: limit={limit}, offset={offset}",
        extra={"action": "list_price_alerts", "user_id": current_user.id},
    )

    use_case = ListPriceAlertsUseCase(price_alert_repo)
    price_alerts, total = use_case.execute(
        limit=limit,
        offset=offset,
        sort_by=sort_by,
        sort_order=sort_order,
        user_id=None
        if scope == "all" and is_staff_or_superuser(current_user)
        else current_user.id,
    )
    return PriceAlertPresenter.handle_collection_success(price_alerts, total)


@router.get("/user/{user_id}", response_model=PriceAlertsCollectionResponse)
def get_price_alerts_by_user(
    user_id: int,
    price_alert_repo: PriceAlertRepository = Depends(get_price_alert_repository),
    current_user: UserEntity = Depends(get_current_active_user),
):
    """
    Get all price alerts for a specific user. Regular users can only access their own alerts; staff can access all.

    Returns:
        - 200: Collection of price alerts for the user
        - 403: Permission denied
    """
    logger.debug(
        f"Getting price alerts for user_id: {user_id}",
        extra={
            "action": "get_price_alerts_by_user",
            "target_user_id": user_id,
            "user_id": current_user.id,
        },
    )

    if not can_access_owned_resource(user_id, current_user):
        raise HTTPException(
            status_code=403,
            detail="You can only list your own price alerts.",
        )

    use_case = GetPriceAlertsByUserIdUseCase(price_alert_repo)
    price_alerts = use_case.execute(user_id)
    return PriceAlertPresenter.handle_collection_success(
        price_alerts, len(price_alerts)
    )


@router.get("/{price_alert_id}", response_model=PriceAlertReadResponse)
def get_price_alert(
    price_alert_id: int,
    price_alert_repo: PriceAlertRepository = Depends(get_price_alert_repository),
    current_user: UserEntity = Depends(get_current_active_user),
):
    """
    Get a single price alert by ID. Regular users can only access their own alerts; staff can access all.

    Returns:
        - 200: Price alert found
        - 403: Permission denied
        - 404: Price alert not found
    """
    logger.debug(
        f"Getting price alert ID: {price_alert_id}",
        extra={
            "action": "get_price_alert",
            "price_alert_id": price_alert_id,
            "user_id": current_user.id,
        },
    )

    use_case = GetPriceAlertByIdUseCase(price_alert_repo)
    price_alert = use_case.execute(price_alert_id)

    if not price_alert or not can_access_owned_resource(
        price_alert.user_id, current_user
    ):
        return PriceAlertPresenter.handle_not_found(f"id {price_alert_id}", "/data/id")

    return PriceAlertPresenter.handle_success(price_alert)


@router.put("/{price_alert_id}", response_model=PriceAlertReadResponse)
def update_price_alert(
    price_alert_id: int,
    price_alert_in: PriceAlertUpdateRequest,
    price_alert_repo: PriceAlertRepository = Depends(get_price_alert_repository),
    price_alert_validator: PriceAlertValidator = Depends(get_price_alert_validator),
    opportunities: NotifyAlertOpportunitiesUseCase = Depends(
        get_alert_opportunities_use_case
    ),
    db: Session = Depends(get_db),
    current_user: UserEntity = Depends(get_current_active_user),
):
    """
    Update an existing price alert. Regular users can only access their own alerts; staff can access all.

    Only book alerts are updated (6g-2): an alert without a book can only be
    deleted, and the title (search_term) comes from the book.

    Returns:
        - 200: Price alert updated successfully
        - 400: Validation errors (invalid type)
        - 403: Permission denied
        - 404: Price alert not found
        - 422: Invalid field values, search_term sent, or an alert without a book
    """
    logger.info(
        f"Updating price alert ID: {price_alert_id}",
        extra={
            "action": "update_price_alert",
            "price_alert_id": price_alert_id,
            "user_id": current_user.id,
        },
    )

    get_uc = GetPriceAlertByIdUseCase(price_alert_repo)
    existing = get_uc.execute(price_alert_id)

    if not existing or not can_access_owned_resource(existing.user_id, current_user):
        return PriceAlertPresenter.handle_not_found(f"id {price_alert_id}", "/data/id")

    validation_errors = price_alert_validator.validate_update_request(
        price_alert_id, price_alert_in
    )
    if validation_errors:
        logger.warning(
            f"Price alert update validation failed: {len(validation_errors)} errors",
            extra={
                "action": "price_alert_update_validation_failed",
                "price_alert_id": price_alert_id,
            },
        )
        return PriceAlertPresenter.handle_validation_errors(validation_errors)

    attrs = price_alert_in.data.attributes
    updated_entity = PriceAlertEntity(
        id=price_alert_id,
        search_term=existing.search_term,
        max_price=attrs.max_price
        if attrs.max_price is not None
        else existing.max_price,
        is_active=attrs.is_active
        if attrs.is_active is not None
        else existing.is_active,
        frequency_minutes=attrs.frequency_minutes
        if attrs.frequency_minutes is not None
        else existing.frequency_minutes,
        last_triggered_at=existing.last_triggered_at,
        user_id=existing.user_id,
        search_config_id=existing.search_config_id,
        source_website_ids=attrs.source_website_ids
        if attrs.source_website_ids is not None
        else existing.source_website_ids,
        canonical_product_id=existing.canonical_product_id,
        condition=attrs.condition
        if attrs.condition is not None
        else existing.condition,
    )

    if not is_staff_or_superuser(current_user):
        violation = wiring.check_alert_limits(db).for_changes(existing, updated_entity)
        if violation:
            return PriceAlertPresenter.handle_validation_errors(
                [limit_error(violation)]
            )

    updated = wiring.update_price_alert(db).execute(price_alert_id, updated_entity)
    opportunities.execute(updated)

    logger.info(
        f"Price alert updated: '{updated.search_term}' (ID: {price_alert_id})",
        extra={
            "action": "price_alert_updated",
            "price_alert_id": price_alert_id,
            "user_id": current_user.id,
        },
    )
    return PriceAlertPresenter.handle_success(updated)


@router.delete("/{price_alert_id}", status_code=204)
def delete_price_alert(
    price_alert_id: int,
    price_alert_repo: PriceAlertRepository = Depends(get_price_alert_repository),
    db: Session = Depends(get_db),
    current_user: UserEntity = Depends(get_current_active_user),
):
    """
    Delete a price alert. Regular users can only access their own alerts; staff can access all.

    If the associated SearchConfig is no longer used by any other active
    alert, it will be deactivated automatically.

    Returns:
        - 204: Deleted successfully (no content)
        - 403: Permission denied
        - 404: Price alert not found
    """
    logger.warning(
        f"Deleting price alert ID: {price_alert_id}",
        extra={
            "action": "delete_price_alert",
            "price_alert_id": price_alert_id,
            "user_id": current_user.id,
        },
    )

    get_uc = GetPriceAlertByIdUseCase(price_alert_repo)
    price_alert = get_uc.execute(price_alert_id)

    if not price_alert or not can_access_owned_resource(
        price_alert.user_id, current_user
    ):
        return PriceAlertPresenter.handle_not_found(f"id {price_alert_id}", "/data/id")

    deleted = wiring.delete_price_alert(db).execute(price_alert_id)

    if not deleted:
        return PriceAlertPresenter.handle_not_found(f"id {price_alert_id}", "/data/id")

    logger.warning(
        f"Price alert deleted (ID: {price_alert_id})",
        extra={
            "action": "price_alert_deleted",
            "price_alert_id": price_alert_id,
            "user_id": current_user.id,
        },
    )
    return None
