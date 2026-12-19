"""Import ORM model modules here so Alembic discovers their shared metadata."""

from ..base import Base
from ...modules.billing.models import (
    CreditNote,
    InvoiceItem,
    InvoiceSequence,
    PatientInvoice,
    Payment,
    Refund,
)
from ...modules.patients.models import Patient
from ...modules.users.models import (
    AuthSession,
    Permission,
    SecurityEvent,
    User,
    UserPermission,
    UserRole,
)

metadata = Base.metadata

__all__ = [
    "AuthSession",
    "Base",
    "CreditNote",
    "InvoiceItem",
    "InvoiceSequence",
    "Patient",
    "PatientInvoice",
    "Payment",
    "Permission",
    "Refund",
    "SecurityEvent",
    "User",
    "UserPermission",
    "UserRole",
    "metadata",
]
