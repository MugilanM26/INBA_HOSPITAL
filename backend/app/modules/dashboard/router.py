from typing import Annotated, TypeAlias

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.database import get_db_session
from ...core.dependencies import require_permission
from ..users.models import User
from .schemas import BillingTrend, PatientTrend
from .service import (
    DashboardUnavailableError,
    get_billing_trend,
    get_patient_trend,
)

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])
DatabaseSession: TypeAlias = Annotated[Session, Depends(get_db_session)]


def _dashboard_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Dashboard data is temporarily unavailable",
    )


@router.get(
    "/billing-trend",
    response_model=BillingTrend,
)
def billing_trend(
    session: DatabaseSession,
    _: Annotated[User, Depends(require_permission("BILLING_VIEW"))],
) -> BillingTrend:
    try:
        return get_billing_trend(session)
    except DashboardUnavailableError:
        raise _dashboard_unavailable() from None


@router.get(
    "/patient-trend",
    response_model=PatientTrend,
)
def patient_trend(
    session: DatabaseSession,
    _: Annotated[User, Depends(require_permission("PATIENT_VIEW"))],
) -> PatientTrend:
    try:
        return get_patient_trend(session)
    except DashboardUnavailableError:
        raise _dashboard_unavailable() from None
