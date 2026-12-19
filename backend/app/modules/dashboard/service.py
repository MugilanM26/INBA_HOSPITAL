from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..billing.models import InvoiceStatus, PatientInvoice, Payment
from ..patients.models import Patient
from .schemas import (
    BillingTrend,
    BillingTrendPoint,
    PatientTrend,
    PatientTrendPoint,
)

INDIA_TIMEZONE = timezone(timedelta(hours=5, minutes=30))
ZERO = Decimal("0.00")


class DashboardUnavailableError(Exception):
    pass


def _india_today() -> date:
    return datetime.now(INDIA_TIMEZONE).date()


def _as_india_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(INDIA_TIMEZONE)


def _utc_bounds(start_day: date, end_day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(start_day, time.min, tzinfo=INDIA_TIMEZONE)
    end = datetime.combine(end_day, time.min, tzinfo=INDIA_TIMEZONE)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def get_billing_trend(session: Session) -> BillingTrend:
    today = _india_today()
    first_day = today - timedelta(days=6)
    end_day = today + timedelta(days=1)
    start_utc, end_utc = _utc_bounds(first_day, end_day)
    invoiced_totals = {
        first_day + timedelta(days=offset): ZERO for offset in range(7)
    }
    collected_totals = dict(invoiced_totals)

    try:
        invoices = session.execute(
            select(PatientInvoice.finalized_at, PatientInvoice.total).where(
                PatientInvoice.status == InvoiceStatus.FINALIZED.value,
                PatientInvoice.finalized_at >= start_utc,
                PatientInvoice.finalized_at < end_utc,
            )
        )
        for finalized_at, total in invoices:
            day = _as_india_datetime(finalized_at).date()
            invoiced_totals[day] += total

        payments = session.execute(
            select(Payment.collected_at, Payment.amount).where(
                Payment.collected_at >= start_utc,
                Payment.collected_at < end_utc,
            )
        )
        for collected_at, amount in payments:
            day = _as_india_datetime(collected_at).date()
            collected_totals[day] += amount
    except SQLAlchemyError:
        session.rollback()
        raise DashboardUnavailableError from None

    return BillingTrend(
        days=[
            BillingTrendPoint(
                day=day,
                invoiced_total=f"{invoiced_totals[day]:.2f}",
                collected_total=f"{collected_totals[day]:.2f}",
            )
            for day in invoiced_totals
        ]
    )


def get_patient_trend(session: Session) -> PatientTrend:
    today = _india_today()
    current_week = today - timedelta(days=today.weekday())
    first_week = current_week - timedelta(weeks=7)
    end_week = current_week + timedelta(weeks=1)
    start_utc, end_utc = _utc_bounds(first_week, end_week)
    registrations = {
        first_week + timedelta(weeks=offset): 0 for offset in range(8)
    }

    try:
        patients = session.execute(
            select(Patient.created_at).where(
                Patient.created_at >= start_utc,
                Patient.created_at < end_utc,
            )
        )
        for (created_at,) in patients:
            local_date = _as_india_datetime(created_at).date()
            week_start = local_date - timedelta(days=local_date.weekday())
            registrations[week_start] += 1
    except SQLAlchemyError:
        session.rollback()
        raise DashboardUnavailableError from None

    return PatientTrend(
        weeks=[
            PatientTrendPoint(week_start=week, registrations=count)
            for week, count in registrations.items()
        ]
    )
