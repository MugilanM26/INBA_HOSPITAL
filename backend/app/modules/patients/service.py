from datetime import datetime, timezone
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ..users.models import SecurityEvent, User
from . import repository
from .models import Patient
from .schemas import PatientCreate, PatientUpdate


class PatientNotFoundError(Exception):
    pass


class DuplicatePatientError(Exception):
    pass


class PatientServiceUnavailableError(Exception):
    pass


def _patient_values(payload: PatientCreate | PatientUpdate) -> dict[str, object]:
    return {
        "name": payload.name,
        "normalized_name": payload.name.casefold(),
        "date_of_birth": payload.date_of_birth,
        "age_at_registration": payload.age,
        "gender": payload.gender,
        "mobile_number": payload.mobile_number,
        "address": payload.address,
        "emergency_contact": payload.emergency_contact,
    }


def create_patient(
    session: Session, *, actor: User, payload: PatientCreate
) -> Patient:
    try:
        if repository.find_duplicate(
            session, name=payload.name, mobile_number=payload.mobile_number
        ):
            raise DuplicatePatientError
        today = datetime.now(ZoneInfo(get_settings().app_timezone)).date()
        patient = Patient(
            registration_number=f"INBA-{today.year}-{uuid4().hex[:10].upper()}",
            created_by=actor.id,
            **_patient_values(payload),
        )
        repository.add_patient(session, patient)
        session.flush()
        session.add(
            SecurityEvent(
                actor_user_id=actor.id,
                event_type="patient.created",
                event_metadata={"patient_id": str(patient.id)},
            )
        )
        session.commit()
        return patient
    except DuplicatePatientError:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise DuplicatePatientError from None
    except SQLAlchemyError:
        session.rollback()
        raise PatientServiceUnavailableError from None


def list_patients(
    session: Session, *, query: str | None, limit: int, offset: int
) -> tuple[list[Patient], int]:
    try:
        return repository.list_patients(
            session, query=query, limit=limit, offset=offset
        )
    except SQLAlchemyError:
        session.rollback()
        raise PatientServiceUnavailableError from None


def get_patient(session: Session, patient_id: UUID) -> Patient:
    try:
        patient = repository.get_patient(session, patient_id)
        if patient is None:
            raise PatientNotFoundError
        return patient
    except PatientNotFoundError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise PatientServiceUnavailableError from None


def update_patient(
    session: Session, *, actor: User, patient_id: UUID, payload: PatientUpdate
) -> Patient:
    try:
        patient = repository.get_patient(session, patient_id)
        if patient is None:
            raise PatientNotFoundError
        if repository.find_duplicate(
            session,
            name=payload.name,
            mobile_number=payload.mobile_number,
            exclude_id=patient_id,
        ):
            raise DuplicatePatientError
        for field, value in _patient_values(payload).items():
            setattr(patient, field, value)
        patient.updated_at = datetime.now(timezone.utc)
        session.add(
            SecurityEvent(
                actor_user_id=actor.id,
                event_type="patient.updated",
                event_metadata={"patient_id": str(patient.id)},
            )
        )
        session.commit()
        return patient
    except PatientNotFoundError:
        session.rollback()
        raise
    except DuplicatePatientError:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise DuplicatePatientError from None
    except SQLAlchemyError:
        session.rollback()
        raise PatientServiceUnavailableError from None
