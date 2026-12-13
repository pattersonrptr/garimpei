from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.app.accounts.entities import User as UserEntity
from src.app.accounts.http.auth import get_current_superuser
from src.app.admin import wiring
from src.app.admin.http.presenter import present_summary
from src.app.infrastructure.database_config import get_db

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/summary")
def get_admin_summary(
    db: Session = Depends(get_db),
    current_user: UserEntity = Depends(get_current_superuser),
):
    return present_summary(wiring.admin_summary(db).execute())
