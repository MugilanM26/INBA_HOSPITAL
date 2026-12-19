from __future__ import annotations

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from ...db.base import Base


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint(
            "(date_of_birth IS NOT NULL AND age_at_registration IS NULL) OR "
            "(date_of_birth IS NULL AND age_at_registration IS NOT NULL)",
            name="ck_patients_age_or_birth_date",
        ),
        CheckConstraint(
            "age_at_registration IS NULL OR age_at_registration BETWEEN 0 AND 130",
            name="ck_patients_age_range",
        ),
        CheckConstraint(
            "gender IN ('Female', 'Male', 'Other', 'Prefer not to say')",
            name="ck_patients_gender",
        ),
        UniqueConstraint(
            "normalized_name",
            "mobile_number",
            name="uq_patients_normalized_name_mobile",
        ),
        Index("ix_patients_name", "name"),
        Index("ix_patients_mobile", "mobile_number"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    registration_number: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(160), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    age_at_registration: Mapped[int | None] = mapped_column()
    gender: Mapped[str] = mapped_column(String(32), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(24), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    emergency_contact: Mapped[str | None] = mapped_column(String(24))
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
