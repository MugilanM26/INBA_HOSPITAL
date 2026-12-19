from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ..patients.models import Patient
from ..users.models import SecurityEvent, User
from . import repository
from .models import (
    CreditNote,
    InvoiceItem,
    InvoiceStatus,
    PatientInvoice,
    Payment,
    Refund,
)
from .schemas import (
    FinancialAdjustmentRequest,
    InvoiceDraftRequest,
    InvoiceItemResponse,
    InvoiceResponse,
    PatientSummary,
    PaymentRequest,
    PaymentResponse,
    PaymentReceiptResponse,
    RefundRequest,
)

ZERO = Decimal("0.00")


class BillingNotFoundError(Exception):
    pass


class BillingConflictError(Exception):
    pass


class BillingUnavailableError(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _current_date() -> date:
    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()


def _decimal(value: object) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _calculate(
    payload: InvoiceDraftRequest,
) -> tuple[Decimal, Decimal, list[InvoiceItem]]:
    items: list[InvoiceItem] = []
    subtotal = ZERO
    for position, item in enumerate(payload.items):
        line_total = item.unit_price * item.quantity
        subtotal += line_total
        items.append(
            InvoiceItem(
                description=item.description,
                category=item.category,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=line_total,
                position=position,
            )
        )
    if payload.discount > subtotal:
        raise BillingConflictError("Discount cannot exceed subtotal")
    total = subtotal - payload.discount
    return subtotal, total, items


def _event(
    session: Session,
    *,
    actor_id: UUID,
    event_type: str,
    invoice_id: UUID,
    details: dict[str, object] | None = None,
) -> None:
    metadata: dict[str, object] = {"invoice_id": str(invoice_id)}
    if details:
        metadata.update(details)
    session.add(
        SecurityEvent(
            actor_user_id=actor_id,
            event_type=event_type,
            event_metadata=metadata,
        )
    )


def _payment_status(
    invoice: PatientInvoice,
    paid: Decimal,
    refunded: Decimal,
    credited: Decimal,
) -> tuple[str, Decimal, Decimal]:
    if invoice.status == InvoiceStatus.CANCELLED.value:
        return "CANCELLED", ZERO, ZERO
    net_paid = paid - refunded
    outstanding = max(invoice.total - net_paid - credited, ZERO)
    if net_paid <= ZERO:
        status_value = "UNPAID"
    elif outstanding == ZERO:
        status_value = "PAID"
    else:
        status_value = "PARTIALLY_PAID"
    return status_value, net_paid, outstanding


def _to_response(session: Session, invoice: PatientInvoice) -> InvoiceResponse:
    patient = session.get(Patient, invoice.patient_id)
    if patient is None:
        raise BillingUnavailableError
    paid_value, refunded_value, credited_value = repository.invoice_payment_totals(
        session, invoice.id
    )
    payment_status, net_paid, outstanding = _payment_status(
        invoice,
        _decimal(paid_value),
        _decimal(refunded_value),
        _decimal(credited_value),
    )
    payments = [_payment_response(session, payment) for payment in repository.list_payments(session, invoice.id)]
    return InvoiceResponse(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        invoice_date=invoice.invoice_date,
        status=invoice.status,
        payment_status=payment_status,
        patient=PatientSummary(
            id=patient.id,
            registration_number=patient.registration_number,
            name=patient.name,
            mobile_number=patient.mobile_number,
        ),
        items=[
            InvoiceItemResponse.model_validate(item) for item in invoice.items
        ],
        subtotal=invoice.subtotal,
        discount=invoice.discount,
        tax_amount=invoice.tax_amount,
        total=invoice.total,
        paid_amount=net_paid,
        outstanding_balance=outstanding,
        payments=payments,
        created_at=invoice.created_at,
        finalized_at=invoice.finalized_at,
    )


def _payment_response(session: Session, payment: Payment) -> PaymentResponse:
    collector = session.get(User, payment.collected_by)
    return PaymentResponse(
        id=payment.id,
        receipt_number=payment.receipt_number,
        amount=payment.amount,
        method=payment.method,
        reference_number=payment.reference_number,
        collected_by=payment.collected_by,
        collector_username=collector.username if collector is not None else None,
        collected_at=payment.collected_at,
    )


def create_draft(
    session: Session, *, actor: User, payload: InvoiceDraftRequest
) -> InvoiceResponse:
    try:
        if repository.get_patient(session, payload.patient_id) is None:
            raise BillingNotFoundError
        subtotal, total, items = _calculate(payload)
        invoice = PatientInvoice(
            patient_id=payload.patient_id,
            invoice_date=_current_date(),
            status=InvoiceStatus.DRAFT.value,
            subtotal=subtotal,
            discount=payload.discount,
            tax_amount=ZERO,
            total=total,
            created_by=actor.id,
            items=items,
        )
        repository.add_invoice(session, invoice)
        session.flush()
        _event(
            session,
            actor_id=actor.id,
            event_type="billing.invoice_draft_created",
            invoice_id=invoice.id,
        )
        session.commit()
        return _to_response(session, invoice)
    except (BillingNotFoundError, BillingConflictError):
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def update_draft(
    session: Session,
    *,
    actor: User,
    invoice_id: UUID,
    payload: InvoiceDraftRequest,
) -> InvoiceResponse:
    try:
        invoice = repository.get_invoice(session, invoice_id, lock=True)
        if invoice is None:
            raise BillingNotFoundError
        if invoice.status != InvoiceStatus.DRAFT.value:
            raise BillingConflictError("Only draft invoices can be changed")
        if invoice.patient_id != payload.patient_id and repository.get_patient(
            session, payload.patient_id
        ) is None:
            raise BillingNotFoundError
        subtotal, total, items = _calculate(payload)
        invoice.patient_id = payload.patient_id
        invoice.items = items
        invoice.subtotal = subtotal
        invoice.discount = payload.discount
        invoice.total = total
        invoice.updated_at = _now()
        _event(
            session,
            actor_id=actor.id,
            event_type="billing.invoice_draft_updated",
            invoice_id=invoice.id,
        )
        session.commit()
        return _to_response(session, invoice)
    except (BillingNotFoundError, BillingConflictError):
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def finalize_invoice(
    session: Session, *, actor: User, invoice_id: UUID
) -> InvoiceResponse:
    try:
        invoice = repository.get_invoice(session, invoice_id, lock=True)
        if invoice is None:
            raise BillingNotFoundError
        if invoice.status != InvoiceStatus.DRAFT.value:
            raise BillingConflictError("Only draft invoices can be finalized")
        invoice.invoice_number = repository.next_invoice_number(
            session, invoice.invoice_date
        )
        invoice.status = InvoiceStatus.FINALIZED.value
        invoice.finalized_by = actor.id
        invoice.finalized_at = _now()
        invoice.updated_at = invoice.finalized_at
        _event(
            session,
            actor_id=actor.id,
            event_type="billing.invoice_finalized",
            invoice_id=invoice.id,
            details={"invoice_number": invoice.invoice_number},
        )
        session.commit()
        return _to_response(session, invoice)
    except (BillingNotFoundError, BillingConflictError):
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def get_invoice(
    session: Session, invoice_id: UUID
) -> InvoiceResponse:
    try:
        invoice = repository.get_invoice(session, invoice_id)
        if invoice is None:
            raise BillingNotFoundError
        return _to_response(session, invoice)
    except BillingNotFoundError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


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
) -> tuple[list[InvoiceResponse], int]:
    try:
        invoices, total = repository.list_invoices(
            session,
            query=query,
            patient_id=patient_id,
            status=status,
            payment_status=payment_status,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
        return [_to_response(session, invoice) for invoice in invoices], total
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def collect_payment(
    session: Session,
    *,
    actor: User,
    invoice_id: UUID,
    payload: PaymentRequest,
) -> tuple[InvoiceResponse, PaymentResponse]:
    try:
        invoice = repository.get_invoice(session, invoice_id, lock=True)
        if invoice is None:
            raise BillingNotFoundError
        existing = repository.find_payment_by_key(
            session, str(payload.idempotency_key)
        )
        if existing is not None:
            same_request = (
                existing.invoice_id == invoice_id
                and existing.amount == payload.amount
                and existing.method == payload.method
                and existing.reference_number == payload.reference_number
            )
            if not same_request:
                raise BillingConflictError(
                    "Idempotency key was already used for a different payment"
                )
            session.rollback()
            return _to_response(session, invoice), _payment_response(session, existing)
        if invoice.status != InvoiceStatus.FINALIZED.value:
            raise BillingConflictError("Payments require a finalized invoice")
        paid, refunded, credited = repository.invoice_payment_totals(
            session, invoice.id
        )
        _, _, outstanding = _payment_status(
            invoice, _decimal(paid), _decimal(refunded), _decimal(credited)
        )
        if payload.amount > outstanding:
            raise BillingConflictError(
                "Payment exceeds the invoice outstanding balance"
            )
        payment = Payment(
            receipt_number=f"REC-{uuid4().hex[:20].upper()}",
            invoice_id=invoice.id,
            amount=payload.amount,
            method=payload.method,
            reference_number=payload.reference_number,
            idempotency_key=str(payload.idempotency_key),
            collected_by=actor.id,
        )
        session.add(payment)
        session.flush()
        _event(
            session,
            actor_id=actor.id,
            event_type="billing.payment_collected",
            invoice_id=invoice.id,
            details={
                "payment_id": str(payment.id),
                "amount": str(payment.amount),
                "method": payment.method,
            },
        )
        session.commit()
        return _to_response(session, invoice), _payment_response(session, payment)
    except (BillingNotFoundError, BillingConflictError):
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise BillingConflictError("Payment request could not be recorded") from None
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def add_credit_note(
    session: Session,
    *,
    actor: User,
    invoice_id: UUID,
    payload: FinancialAdjustmentRequest,
) -> InvoiceResponse:
    try:
        invoice = repository.get_invoice(session, invoice_id, lock=True)
        if invoice is None:
            raise BillingNotFoundError
        existing = repository.find_credit_by_key(
            session, str(payload.idempotency_key)
        )
        if existing is not None:
            if existing.invoice_id != invoice_id or existing.amount != payload.amount:
                raise BillingConflictError("Idempotency key was used for another request")
            session.rollback()
            return _to_response(session, invoice)
        if invoice.status != InvoiceStatus.FINALIZED.value:
            raise BillingConflictError("Credit notes require a finalized invoice")
        paid, refunded, credited = repository.invoice_payment_totals(
            session, invoice.id
        )
        _, _, outstanding = _payment_status(
            invoice, _decimal(paid), _decimal(refunded), _decimal(credited)
        )
        if payload.amount > outstanding:
            raise BillingConflictError(
                "Credit note cannot exceed the outstanding balance; use an approved refund for collected funds"
            )
        note = CreditNote(
            credit_note_number=f"CN-{uuid4().hex[:20].upper()}",
            invoice_id=invoice.id,
            amount=payload.amount,
            reason=payload.reason,
            idempotency_key=str(payload.idempotency_key),
            issued_by=actor.id,
        )
        session.add(note)
        session.flush()
        _event(
            session,
            actor_id=actor.id,
            event_type="billing.credit_note_issued",
            invoice_id=invoice.id,
            details={
                "credit_note_id": str(note.id),
                "amount": str(note.amount),
                "reason": note.reason,
            },
        )
        session.commit()
        return _to_response(session, invoice)
    except (BillingNotFoundError, BillingConflictError):
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise BillingConflictError("Credit note request could not be recorded") from None
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def refund_payment(
    session: Session,
    *,
    actor: User,
    payment_id: UUID,
    payload: RefundRequest,
) -> PaymentReceiptResponse:
    try:
        if not payload.external_refund_confirmed:
            raise BillingConflictError(
                "Confirm that the refund was processed outside this system"
            )
        initial_payment = repository.get_payment(session, payment_id)
        if initial_payment is None:
            raise BillingNotFoundError
        invoice = repository.get_invoice(
            session, initial_payment.invoice_id, lock=True
        )
        payment = repository.get_payment(session, payment_id, lock=True)
        if invoice is None or payment is None:
            raise BillingNotFoundError
        existing = repository.find_refund_by_key(
            session, str(payload.idempotency_key)
        )
        if existing is not None:
            if existing.payment_id != payment_id or existing.amount != payload.amount:
                raise BillingConflictError("Idempotency key was used for another request")
            session.rollback()
            refreshed_invoice = get_invoice(session, invoice.id)
            return _receipt_data(session, payment, refreshed_invoice)
        refunded = _decimal(repository.payment_refund_total(session, payment.id))
        if payload.amount > payment.amount - refunded:
            raise BillingConflictError("Refund exceeds the remaining amount of this payment")
        refund = Refund(
            refund_number=f"RF-{uuid4().hex[:20].upper()}",
            payment_id=payment.id,
            amount=payload.amount,
            reason=payload.reason,
            idempotency_key=str(payload.idempotency_key),
            processed_by=actor.id,
        )
        session.add(refund)
        session.flush()
        _event(
            session,
            actor_id=actor.id,
            event_type="billing.refund_recorded",
            invoice_id=invoice.id,
            details={
                "refund_id": str(refund.id),
                "payment_id": str(payment.id),
                "amount": str(refund.amount),
                "reason": refund.reason,
                "operator_confirmed_external_refund": payload.external_refund_confirmed,
            },
        )
        session.commit()
        invoice_response = _to_response(session, invoice)
        return _receipt_data(session, payment, invoice_response)
    except (BillingNotFoundError, BillingConflictError):
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise BillingConflictError("Refund request could not be recorded") from None
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def _receipt_data(
    session: Session, payment: Payment, invoice: InvoiceResponse
) -> PaymentReceiptResponse:
    return PaymentReceiptResponse(
        payment=_payment_response(session, payment),
        invoice_number=invoice.invoice_number or "",
        patient=invoice.patient,
        remaining_balance=invoice.outstanding_balance,
    )


def get_payment_receipt(
    session: Session, receipt_number: str
) -> PaymentReceiptResponse:
    try:
        payment = repository.find_payment_by_receipt(session, receipt_number)
        if payment is None:
            raise BillingNotFoundError
        invoice = repository.get_invoice(session, payment.invoice_id)
        if invoice is None:
            raise BillingNotFoundError
        return _receipt_data(session, payment, _to_response(session, invoice))
    except BillingNotFoundError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def cancel_invoice(
    session: Session,
    *,
    actor: User,
    invoice_id: UUID,
    reason: str,
) -> InvoiceResponse:
    try:
        invoice = repository.get_invoice(session, invoice_id, lock=True)
        if invoice is None:
            raise BillingNotFoundError
        if invoice.status == InvoiceStatus.CANCELLED.value:
            raise BillingConflictError("Invoice is already cancelled")
        paid, refunded, credited = repository.invoice_payment_totals(
            session, invoice.id
        )
        if _decimal(paid) != ZERO or _decimal(refunded) != ZERO or _decimal(credited) != ZERO:
            raise BillingConflictError(
                "Only invoices without payment, refund or credit records can be cancelled"
            )
        invoice.status = InvoiceStatus.CANCELLED.value
        invoice.cancelled_by = actor.id
        invoice.cancelled_at = _now()
        invoice.cancellation_reason = reason
        _event(
            session,
            actor_id=actor.id,
            event_type="billing.invoice_cancelled",
            invoice_id=invoice.id,
            details={"reason": reason},
        )
        session.commit()
        return _to_response(session, invoice)
    except (BillingNotFoundError, BillingConflictError):
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        raise BillingUnavailableError from None


def hospital_settings() -> dict[str, str | None | bool]:
    settings = get_settings()
    return {
        "name": settings.hospital_name,
        "address": settings.hospital_address or None,
        "tax_enabled": False,
    }


def patient_billing_history(
    session: Session,
    *,
    patient_id: UUID,
    limit: int,
    offset: int,
) -> tuple[list[InvoiceResponse], int]:
    if repository.get_patient(session, patient_id) is None:
        raise BillingNotFoundError
    return list_invoices(
        session,
        query=None,
        patient_id=patient_id,
        status=None,
        payment_status=None,
        date_from=None,
        date_to=None,
        limit=limit,
        offset=offset,
    )
