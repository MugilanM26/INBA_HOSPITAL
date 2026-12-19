from typing import Annotated, TypeAlias
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...core.database import get_db_session
from ...core.dependencies import require_permission
from ..users.models import User
from .schemas import PatientCreate, PatientPage, PatientResponse, PatientUpdate
from .service import (
    DuplicatePatientError,
    PatientNotFoundError,
    PatientServiceUnavailableError,
    create_patient,
    get_patient,
    list_patients,
    update_patient,
)

router = APIRouter(prefix="/api/v1/patients", tags=["patients"])
DatabaseSession: TypeAlias = Annotated[Session, Depends(get_db_session)]


def _unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Patient service is temporarily unavailable",
    )


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Patient not found")


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("PATIENT_CREATE"))],
)
def register_patient(
    payload: PatientCreate,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("PATIENT_CREATE"))],
) -> PatientResponse:
    try:
        return PatientResponse.model_validate(
            create_patient(session, actor=actor, payload=payload)
        )
    except PatientServiceUnavailableError:
        raise _unavailable() from None
    except DuplicatePatientError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A patient with this name and mobile number already exists",
        ) from None


@router.get(
    "",
    response_model=PatientPage,
    dependencies=[Depends(require_permission("PATIENT_VIEW"))],
)
def search_patients(
    session: DatabaseSession,
    query: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PatientPage:
    try:
        items, total = list_patients(
            session, query=query.strip() if query else None, limit=limit, offset=offset
        )
        return PatientPage(
            items=[PatientResponse.model_validate(item) for item in items],
            total=total,
            limit=limit,
            offset=offset,
        )
    except PatientServiceUnavailableError:
        raise _unavailable() from None


@router.get(
    "/{patient_id}",
    response_model=PatientResponse,
    dependencies=[Depends(require_permission("PATIENT_VIEW"))],
)
def read_patient(patient_id: UUID, session: DatabaseSession) -> PatientResponse:
    try:
        return PatientResponse.model_validate(get_patient(session, patient_id))
    except PatientNotFoundError:
        raise _not_found() from None
    except PatientServiceUnavailableError:
        raise _unavailable() from None


@router.patch(
    "/{patient_id}",
    response_model=PatientResponse,
    dependencies=[Depends(require_permission("PATIENT_UPDATE"))],
)
def edit_patient(
    patient_id: UUID,
    payload: PatientUpdate,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("PATIENT_UPDATE"))],
) -> PatientResponse:
    try:
        patient = update_patient(
            session, actor=actor, patient_id=patient_id, payload=payload
        )
        return PatientResponse.model_validate(patient)
    except PatientNotFoundError:
        raise _not_found() from None
    except DuplicatePatientError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A patient with this name and mobile number already exists",
        ) from None
    except PatientServiceUnavailableError:
        raise _unavailable() from None
