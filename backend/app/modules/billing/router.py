from datetime import date
from typing import Annotated, Literal, TypeAlias
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from ...core.database import get_db_session
from ...core.dependencies import require_permission
from ..users.models import User
from .schemas import (
    CancellationRequest,
    FinancialAdjustmentRequest,
    HospitalSettings,
    InvoiceDraftRequest,
    InvoicePage,
    InvoiceResponse,
    PaymentCollectionResponse,
    PaymentReceiptResponse,
    PaymentRequest,
    RefundRequest,
)
from .service import (
    BillingConflictError,
    BillingNotFoundError,
    BillingUnavailableError,
    add_credit_note,
    cancel_invoice,
    collect_payment,
    create_draft,
    finalize_invoice,
    get_invoice,
    get_payment_receipt,
    hospital_settings,
    list_invoices,
    patient_billing_history,
    refund_payment,
    update_draft,
)

router = APIRouter(prefix="/api/v1/billing", tags=["billing"])
DatabaseSession: TypeAlias = Annotated[Session, Depends(get_db_session)]


def _raise(error: Exception) -> None:
    if isinstance(error, BillingNotFoundError):
        raise HTTPException(status_code=404, detail="Billing record not found") from None
    if isinstance(error, BillingConflictError):
        raise HTTPException(status_code=409, detail=str(error)) from None
    if isinstance(error, BillingUnavailableError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Billing service is temporarily unavailable",
        ) from None
    raise error


@router.get(
    "/settings",
    response_model=HospitalSettings,
    dependencies=[Depends(require_permission("BILLING_VIEW"))],
)
def get_hospital_settings() -> HospitalSettings:
    return HospitalSettings(**hospital_settings())


@router.post(
    "/invoices",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_invoice_draft(
    payload: InvoiceDraftRequest,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("BILLING_CREATE"))],
) -> InvoiceResponse:
    try:
        return create_draft(session, actor=actor, payload=payload)
    except (BillingNotFoundError, BillingConflictError, BillingUnavailableError) as error:
        _raise(error)


@router.get(
    "/invoices",
    response_model=InvoicePage,
    dependencies=[Depends(require_permission("BILLING_VIEW"))],
)
def search_invoices(
    session: DatabaseSession,
    query: Annotated[str | None, Query(max_length=120)] = None,
    patient_id: UUID | None = None,
    status_filter: Annotated[
        Literal["DRAFT", "FINALIZED", "CANCELLED"] | None, Query(alias="status")
    ] = None,
    payment_status: Literal["UNPAID", "PARTIALLY_PAID", "PAID"] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvoicePage:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="Invalid invoice date range")
    try:
        items, total = list_invoices(
            session,
            query=query.strip() if query else None,
            patient_id=patient_id,
            status=status_filter,
            payment_status=payment_status,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
        return InvoicePage(items=items, total=total, limit=limit, offset=offset)
    except BillingUnavailableError as error:
        _raise(error)


@router.get(
    "/patients/{patient_id}/invoices",
    response_model=InvoicePage,
    dependencies=[Depends(require_permission("BILLING_VIEW"))],
)
def get_patient_billing_history(
    patient_id: UUID,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvoicePage:
    try:
        items, total = patient_billing_history(
            session, patient_id=patient_id, limit=limit, offset=offset
        )
        return InvoicePage(items=items, total=total, limit=limit, offset=offset)
    except (BillingNotFoundError, BillingUnavailableError) as error:
        _raise(error)


@router.get(
    "/invoices/{invoice_id}",
    response_model=InvoiceResponse,
    dependencies=[Depends(require_permission("BILLING_VIEW"))],
)
def read_invoice(invoice_id: UUID, session: DatabaseSession) -> InvoiceResponse:
    try:
        return get_invoice(session, invoice_id)
    except (BillingNotFoundError, BillingUnavailableError) as error:
        _raise(error)


@router.patch("/invoices/{invoice_id}", response_model=InvoiceResponse)
def edit_invoice_draft(
    invoice_id: UUID,
    payload: InvoiceDraftRequest,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("BILLING_UPDATE"))],
) -> InvoiceResponse:
    try:
        return update_draft(
            session, actor=actor, invoice_id=invoice_id, payload=payload
        )
    except (BillingNotFoundError, BillingConflictError, BillingUnavailableError) as error:
        _raise(error)


@router.post(
    "/invoices/{invoice_id}/finalize",
    response_model=InvoiceResponse,
)
def finalize_draft_invoice(
    invoice_id: UUID,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("BILLING_CREATE"))],
) -> InvoiceResponse:
    try:
        return finalize_invoice(session, actor=actor, invoice_id=invoice_id)
    except (BillingNotFoundError, BillingConflictError, BillingUnavailableError) as error:
        _raise(error)


@router.post(
    "/invoices/{invoice_id}/payments",
    response_model=PaymentCollectionResponse,
)
def record_payment(
    invoice_id: UUID,
    payload: PaymentRequest,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("PAYMENT_COLLECT"))],
) -> PaymentCollectionResponse:
    try:
        invoice, payment = collect_payment(
            session, actor=actor, invoice_id=invoice_id, payload=payload
        )
        return PaymentCollectionResponse(
            invoice=invoice,
            receipt=PaymentReceiptResponse(
                payment=payment,
                invoice_number=invoice.invoice_number or "",
                patient=invoice.patient,
                remaining_balance=invoice.outstanding_balance,
            ),
        )
    except (BillingNotFoundError, BillingConflictError, BillingUnavailableError) as error:
        _raise(error)


@router.get(
    "/receipts/{receipt_number}",
    response_model=PaymentReceiptResponse,
    dependencies=[Depends(require_permission("BILLING_VIEW"))],
)
def read_payment_receipt(
    receipt_number: Annotated[str, Path(min_length=8, max_length=36)],
    session: DatabaseSession,
) -> PaymentReceiptResponse:
    try:
        return get_payment_receipt(session, receipt_number)
    except (BillingNotFoundError, BillingUnavailableError) as error:
        _raise(error)


@router.post(
    "/invoices/{invoice_id}/credit-notes",
    response_model=InvoiceResponse,
)
def issue_credit_note(
    invoice_id: UUID,
    payload: FinancialAdjustmentRequest,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("FINANCIAL_APPROVAL"))],
) -> InvoiceResponse:
    try:
        return add_credit_note(
            session, actor=actor, invoice_id=invoice_id, payload=payload
        )
    except (BillingNotFoundError, BillingConflictError, BillingUnavailableError) as error:
        _raise(error)


@router.post(
    "/payments/{payment_id}/refunds",
    response_model=PaymentReceiptResponse,
)
def issue_refund(
    payment_id: UUID,
    payload: RefundRequest,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("FINANCIAL_APPROVAL"))],
) -> PaymentReceiptResponse:
    try:
        return refund_payment(
            session, actor=actor, payment_id=payment_id, payload=payload
        )
    except (BillingNotFoundError, BillingConflictError, BillingUnavailableError) as error:
        _raise(error)


@router.post(
    "/invoices/{invoice_id}/cancel",
    response_model=InvoiceResponse,
)
def cancel_finalized_invoice(
    invoice_id: UUID,
    payload: CancellationRequest,
    session: DatabaseSession,
    actor: Annotated[User, Depends(require_permission("FINANCIAL_APPROVAL"))],
) -> InvoiceResponse:
    try:
        return cancel_invoice(
            session,
            actor=actor,
            invoice_id=invoice_id,
            reason=payload.reason,
        )
    except (BillingNotFoundError, BillingConflictError, BillingUnavailableError) as error:
        _raise(error)
