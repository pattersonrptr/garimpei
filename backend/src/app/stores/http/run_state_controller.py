"""Each store's collection state (Phase 6, slice 6f-2a, decision 16).

The daily collection remembers, per store, the last run, blocks, the
one-week pause, failed attempts, and the last run's offer count and error.
The backend keeps it; the scrapers (a staff account) read it before a run and
replace it after, and the admin's Stores screen (6f-2c) reads it.
"""

from dataclasses import asdict

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from src.app.accounts.entities import User as UserEntity
from src.app.accounts.http.auth import get_current_staff_user
from src.app.infrastructure.database_config import get_db
from src.app.stores import wiring
from src.app.stores.entities import StoreRunState
from src.app.stores.http.store_presenter import StorePresenter
from src.app.stores.http.store_schema import StoreRunStateRequest
from src.app.stores.use_cases import (
    GetStoreRunStateUseCase,
    SaveStoreRunStateUseCase,
    StoreNotFoundError,
)
from src.common.jsonapi import JsonApiError

router = APIRouter(tags=["source-websites"], prefix="/source-websites")

JSONAPI = "application/vnd.api+json"
RESOURCE_TYPE = "store_run_states"


def get_store_run_state(db=Depends(get_db)) -> GetStoreRunStateUseCase:
    return wiring.store_run_state(db)


def get_save_store_run_state(db=Depends(get_db)) -> SaveStoreRunStateUseCase:
    return wiring.save_store_run_state(db)


def _resource(name: str, state: StoreRunState) -> JSONResponse:
    attributes = {
        key: value.isoformat() if hasattr(value, "isoformat") else value
        for key, value in asdict(state).items()
    }
    return JSONResponse(
        content={"data": {"type": RESOURCE_TYPE, "id": name, "attributes": attributes}},
        media_type=JSONAPI,
    )


def _not_found(name: str) -> JSONResponse:
    return StorePresenter.handle_not_found(f"name '{name}'", "/name")


@router.get("/name/{name}/run-state")
def get_run_state(
    name: str,
    run_state: GetStoreRunStateUseCase = Depends(get_store_run_state),
    current_user: UserEntity = Depends(get_current_staff_user),
):
    """The store's collection state; a blank one if it never ran.

    Returns 200, or 404 for an unknown store. Staff only.
    """
    try:
        return _resource(name, run_state.execute(name))
    except StoreNotFoundError:
        return _not_found(name)


@router.put("/name/{name}/run-state")
def replace_run_state(
    name: str,
    body: StoreRunStateRequest,
    save: SaveStoreRunStateUseCase = Depends(get_save_store_run_state),
    current_user: UserEntity = Depends(get_current_staff_user),
):
    """Replace the store's collection state with the one sent.

    Returns 200 with the saved state, 400 for a wrong resource type, 404 for
    an unknown store, 422 for invalid values. Staff only.
    """
    if body.data.type != RESOURCE_TYPE:
        return StorePresenter.handle_validation_errors(
            [
                JsonApiError(
                    status="400",
                    code="INVALID_TYPE",
                    title="Invalid resource type",
                    detail=f"Expected type '{RESOURCE_TYPE}', got '{body.data.type}'",
                    source={"pointer": "/data/type"},
                )
            ]
        )
    state = StoreRunState(**body.data.attributes.model_dump())
    try:
        return _resource(name, save.execute(name, state))
    except StoreNotFoundError:
        return _not_found(name)
