from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

InvoiceCategoryValue = Literal[
    "Consultation",
    "Doctor Fee",
    "Laboratory",
    "Pharmacy",
    "Other Services",
]
PaymentMethodValue = Literal["Cash", "UPI", "Card"]


class InvoiceItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=240)
    category: InvoiceCategoryValue
    quantity: int = Field(ge=1, le=10000)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)

    @field_validator("description")
    @classmethod
    def trim_description(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Description cannot be empty")
        return normalized


class InvoiceDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: UUID
    items: list[InvoiceItemInput] = Field(min_length=1, max_length=100)
    discount: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)


class PaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    method: PaymentMethodValue
    reference_number: str | None = Field(default=None, max_length=120)
    idempotency_key: UUID

    @field_validator("reference_number")
    @classmethod
    def normalize_reference(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class FinancialAdjustmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=3, max_length=500)
    idempotency_key: UUID

    @field_validator("reason")
    @classmethod
    def trim_reason(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("Provide a reason")
        return normalized


class RefundRequest(FinancialAdjustmentRequest):
    external_refund_confirmed: Literal[True]


class CancellationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def trim_reason(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("Provide a reason")
        return normalized


class HospitalSettings(BaseModel):
    name: str
    address: str | None
    tax_enabled: Literal[False] = False


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    receipt_number: str
    amount: Decimal
    method: PaymentMethodValue
    reference_number: str | None
    collected_by: UUID
    collector_username: str | None = None
    collected_at: datetime


class InvoiceItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    description: str
    category: InvoiceCategoryValue
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class PatientSummary(BaseModel):
    id: UUID
    registration_number: str
    name: str
    mobile_number: str


class InvoiceResponse(BaseModel):
    id: UUID
    invoice_number: str | None
    invoice_date: date
    status: Literal["DRAFT", "FINALIZED", "CANCELLED"]
    payment_status: Literal["UNPAID", "PARTIALLY_PAID", "PAID", "CANCELLED"]
    patient: PatientSummary
    items: list[InvoiceItemResponse]
    subtotal: Decimal
    discount: Decimal
    tax_amount: Decimal
    total: Decimal
    paid_amount: Decimal
    outstanding_balance: Decimal
    payments: list[PaymentResponse]
    created_at: datetime
    finalized_at: datetime | None


class InvoicePage(BaseModel):
    items: list[InvoiceResponse]
    total: int
    limit: int
    offset: int


class PaymentReceiptResponse(BaseModel):
    payment: PaymentResponse
    invoice_number: str
    patient: PatientSummary
    remaining_balance: Decimal


class PaymentCollectionResponse(BaseModel):
    invoice: InvoiceResponse
    receipt: PaymentReceiptResponse
