from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .models import Patient


def list_patients(
    session: Session, *, query: str | None, limit: int, offset: int
) -> tuple[list[Patient], int]:
    statement = select(Patient)
    count_statement = select(func.count()).select_from(Patient)
    if query:
        pattern = f"%{query}%"
        condition = or_(
            Patient.registration_number.ilike(pattern),
            Patient.name.ilike(pattern),
            Patient.mobile_number.ilike(pattern),
        )
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)
    items = list(
        session.scalars(
            statement.order_by(Patient.created_at.desc(), Patient.id)
            .limit(limit)
            .offset(offset)
        )
    )
    return items, int(session.scalar(count_statement) or 0)


def get_patient(session: Session, patient_id: UUID) -> Patient | None:
    return session.get(Patient, patient_id)


def find_duplicate(
    session: Session,
    *,
    name: str,
    mobile_number: str,
    exclude_id: UUID | None = None,
) -> Patient | None:
    statement = select(Patient).where(
        Patient.normalized_name == name.casefold(),
        Patient.mobile_number == mobile_number,
    )
    if exclude_id is not None:
        statement = statement.where(Patient.id != exclude_id)
    return session.scalar(statement.limit(1))


def add_patient(session: Session, patient: Patient) -> None:
    session.add(patient)
