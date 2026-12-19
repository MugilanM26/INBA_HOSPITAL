from datetime import date
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..patients.models import Patient
from .models import (
    CreditNote,
    InvoiceItem,
    InvoiceSequence,
    PatientInvoice,
    Payment,
    Refund,
)


def get_patient(session: Session, patient_id: UUID) -> Patient | None:
    return session.get(Patient, patient_id)


def get_invoice(
    session: Session, invoice_id: UUID, *, lock: bool = False
) -> PatientInvoice | None:
    statement = (
        select(PatientInvoice)
        .where(PatientInvoice.id == invoice_id)
        .options(selectinload(PatientInvoice.items))
    )
    if lock:
        statement = statement.with_for_update()
    return session.scalar(statement)


def add_invoice(session: Session, invoice: PatientInvoice) -> None:
    session.add(invoice)


def invoice_payment_totals(session: Session, invoice_id: UUID) -> tuple[object, object, object]:
    paid = session.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.invoice_id == invoice_id
        )
    )
    refunded = session.scalar(
        select(func.coalesce(func.sum(Refund.amount), 0))
        .join(Payment, Refund.payment_id == Payment.id)
        .where(Payment.invoice_id == invoice_id)
    )
    credited = session.scalar(
        select(func.coalesce(func.sum(CreditNote.amount), 0)).where(
            CreditNote.invoice_id == invoice_id
        )
    )
    return paid, refunded, credited


def list_payments(session: Session, invoice_id: UUID) -> list[Payment]:
    return list(
        session.scalars(
            select(Payment)
            .where(Payment.invoice_id == invoice_id)
            .order_by(Payment.collected_at, Payment.id)
        )
    )


def find_payment_by_key(session: Session, key: str) -> Payment | None:
    return session.scalar(
        select(Payment).where(Payment.idempotency_key == key)
    )


def find_payment_by_receipt(
    session: Session, receipt_number: str
) -> Payment | None:
    return session.scalar(
        select(Payment).where(Payment.receipt_number == receipt_number)
    )


def find_credit_by_key(session: Session, key: str) -> CreditNote | None:
    return session.scalar(
        select(CreditNote).where(CreditNote.idempotency_key == key)
    )


def find_refund_by_key(session: Session, key: str) -> Refund | None:
    return session.scalar(select(Refund).where(Refund.idempotency_key == key))


def get_payment(session: Session, payment_id: UUID, *, lock: bool = False) -> Payment | None:
    statement = select(Payment).where(Payment.id == payment_id)
    if lock:
        statement = statement.with_for_update()
    return session.scalar(statement)


def payment_refund_total(session: Session, payment_id: UUID) -> object:
    return session.scalar(
        select(func.coalesce(func.sum(Refund.amount), 0)).where(
            Refund.payment_id == payment_id
        )
    )


def list_invoices(
    session: Session,
    *,
    query: str | None,
    patient_id: UUID | None,
    status: str | None,
    payment_status: str | None,
    date_from: date | None,
    date_to: date | None,
    limit: int,
    offset: int,
) -> tuple[list[PatientInvoice], int]:
    statement = select(PatientInvoice).options(
        selectinload(PatientInvoice.items)
    )
    count_statement = select(func.count()).select_from(PatientInvoice)
    conditions = []
    if patient_id is not None:
        conditions.append(PatientInvoice.patient_id == patient_id)
    if status is not None:
        conditions.append(PatientInvoice.status == status)
    if date_from is not None:
        conditions.append(PatientInvoice.invoice_date >= date_from)
    if date_to is not None:
        conditions.append(PatientInvoice.invoice_date <= date_to)
    if query:
        pattern = f"%{query}%"
        patient_matches = select(Patient.id).where(
            or_(
                Patient.registration_number.ilike(pattern),
                Patient.name.ilike(pattern),
                Patient.mobile_number.ilike(pattern),
            )
        )
        conditions.append(
            or_(
                PatientInvoice.invoice_number.ilike(pattern),
                PatientInvoice.patient_id.in_(patient_matches),
            )
        )
    if payment_status is not None:
        paid_sum = (
            select(func.coalesce(func.sum(Payment.amount), 0))
            .where(Payment.invoice_id == PatientInvoice.id)
            .scalar_subquery()
        )
        refunded_sum = (
            select(func.coalesce(func.sum(Refund.amount), 0))
            .join(Payment, Refund.payment_id == Payment.id)
            .where(Payment.invoice_id == PatientInvoice.id)
            .scalar_subquery()
        )
        credited_sum = (
            select(func.coalesce(func.sum(CreditNote.amount), 0))
            .where(CreditNote.invoice_id == PatientInvoice.id)
            .scalar_subquery()
        )
        net_paid = paid_sum - refunded_sum
        due_after_credit = PatientInvoice.total - credited_sum
        conditions.append(PatientInvoice.status == "FINALIZED")
        if payment_status == "UNPAID":
            conditions.append(net_paid <= 0)
        elif payment_status == "PAID":
            conditions.append(due_after_credit <= net_paid)
        else:
            conditions.append(net_paid > 0)
            conditions.append(net_paid < due_after_credit)
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)
    invoices = list(
        session.scalars(
            statement.order_by(PatientInvoice.invoice_date.desc(), PatientInvoice.id)
            .limit(limit)
            .offset(offset)
        )
    )
    return invoices, int(session.scalar(count_statement) or 0)


def next_invoice_number(session: Session, invoice_date: date) -> str:
    fiscal_start = invoice_date.year if invoice_date.month >= 4 else invoice_date.year - 1
    fiscal_period = f"{fiscal_start}-{(fiscal_start + 1) % 100:02d}"
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:
        raise RuntimeError("Unsupported database dialect for invoice numbering")
    statement = (
        insert(InvoiceSequence)
        .values(period_key=fiscal_period, last_number=1)
        .on_conflict_do_update(
            index_elements=[InvoiceSequence.period_key],
            set_={"last_number": InvoiceSequence.last_number + 1},
        )
        .returning(InvoiceSequence.last_number)
    )
    sequence_number = session.scalar(statement)
    if sequence_number is None:
        raise RuntimeError("Invoice number allocation failed")
    return f"INB/{fiscal_period}/{sequence_number:06d}"
