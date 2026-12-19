from datetime import date

from pydantic import BaseModel


class BillingTrendPoint(BaseModel):
    day: date
    invoiced_total: str
    collected_total: str


class BillingTrend(BaseModel):
    days: list[BillingTrendPoint]


class PatientTrendPoint(BaseModel):
    week_start: date
    registrations: int


class PatientTrend(BaseModel):
    weeks: list[PatientTrendPoint]
