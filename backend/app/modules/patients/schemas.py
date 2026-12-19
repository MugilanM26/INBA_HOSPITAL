from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PatientCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    date_of_birth: date | None = None
    age: int | None = Field(default=None, ge=0, le=130)
    gender: str = Field(min_length=1, max_length=32)
    mobile_number: str = Field(min_length=7, max_length=24)
    address: str = Field(min_length=1, max_length=2000)
    emergency_contact: str | None = Field(default=None, max_length=24)

    @field_validator("name", "address", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, value: str) -> str:
        if value not in {"Female", "Male", "Other", "Prefer not to say"}:
            raise ValueError("Select a valid gender")
        return value

    @field_validator("mobile_number", "emergency_contact")
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized or any(char not in "+-() 0123456789" for char in normalized):
            raise ValueError("Enter a valid phone number")
        if sum(char.isdigit() for char in normalized) < 7:
            raise ValueError("Enter a valid phone number")
        return normalized

    @model_validator(mode="after")
    def require_age_or_birth_date(self) -> "PatientCreate":
        if (self.age is None) == (self.date_of_birth is None):
            raise ValueError("Provide either age or date of birth")
        if self.date_of_birth is not None and self.date_of_birth > date.today():
            raise ValueError("Date of birth cannot be in the future")
        return self


class PatientUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    date_of_birth: date | None = None
    age: int | None = Field(default=None, ge=0, le=130)
    gender: str = Field(min_length=1, max_length=32)
    mobile_number: str = Field(min_length=7, max_length=24)
    address: str = Field(min_length=1, max_length=2000)
    emergency_contact: str | None = Field(default=None, max_length=24)

    @field_validator("name", "address", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, value: str) -> str:
        if value not in {"Female", "Male", "Other", "Prefer not to say"}:
            raise ValueError("Select a valid gender")
        return value

    @field_validator("mobile_number", "emergency_contact")
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized or any(char not in "+-() 0123456789" for char in normalized):
            raise ValueError("Enter a valid phone number")
        if sum(char.isdigit() for char in normalized) < 7:
            raise ValueError("Enter a valid phone number")
        return normalized

    @model_validator(mode="after")
    def require_age_or_birth_date(self) -> "PatientUpdate":
        if (self.age is None) == (self.date_of_birth is None):
            raise ValueError("Provide either age or date of birth")
        if self.date_of_birth is not None and self.date_of_birth > date.today():
            raise ValueError("Date of birth cannot be in the future")
        return self


class PatientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    registration_number: str
    name: str
    date_of_birth: date | None
    age_at_registration: int | None
    gender: str
    mobile_number: str
    address: str
    emergency_contact: str | None
    created_at: datetime
    updated_at: datetime


class PatientPage(BaseModel):
    items: list[PatientResponse]
    total: int
    limit: int
    offset: int
