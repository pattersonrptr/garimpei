"""The UserActivityReader the admin's user list reads plans and alert counts from.

Accounts does not know which modules implement its ``UserActivityReader``
port; the composition root (``src/app/composition.py``) registers a factory
at start-up, and each request gets a reader bound to its database session.
"""

from collections.abc import Callable

from fastapi import Depends
from sqlalchemy.orm import Session

from src.app.accounts.ports import UserActivityReader
from src.app.infrastructure.database_config import get_db

UserActivityFactory = Callable[[Session], UserActivityReader]

_factory: UserActivityFactory | None = None


def use_user_activity(factory: UserActivityFactory) -> None:
    """Register the factory (called once by the composition root)."""
    global _factory
    _factory = factory


def get_user_activity(db: Session = Depends(get_db)) -> UserActivityReader:
    """FastAPI dependency: the registered reader for this request."""
    if _factory is None:
        raise RuntimeError(
            "No UserActivityReader registered; src/app/composition.py compose() "
            "must run at start-up"
        )
    return _factory(db)
