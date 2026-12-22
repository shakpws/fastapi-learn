"""Pydantic request and response schemas with input validation."""

from datetime import date as Date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class EventInput(BaseModel):
    """Fields required when creating or fully updating an event."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=1, max_length=200, examples=["Python Workshop"])
    description: str = Field(
        min_length=1, max_length=2000, examples=["Hands-on FastAPI session"]
    )
    date: Date = Field(examples=["2027-02-20"])
    location: str = Field(min_length=1, max_length=200, examples=["Lahore"])
    max_capacity: int = Field(gt=0, strict=True, examples=[50])


class EventCreate(EventInput):
    """Required body for POST /events."""


class EventUpdate(EventInput):
    """Required body for PUT /events/{event_id} (full replacement)."""


class EventResponse(EventInput):
    """Event returned by the API, including the database ID."""

    model_config = ConfigDict(from_attributes=True)
    id: int


class RegistrationCreate(BaseModel):
    """Validate attendee details and normalize the email for duplicate checks."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=120, examples=["Ali Khan"])
    email: EmailStr = Field(examples=["ali@example.com"])

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Treat email addresses differing only by case as duplicates."""
        value = value.lower()
        if len(value) > 254:
            raise ValueError("Email must not exceed 254 characters")
        return value


class RegistrationResponse(RegistrationCreate):
    """Attendee details saved by PostgreSQL."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    event_id: int
    registered_at: datetime


class LoginRequest(BaseModel):
    """Administrator credentials."""

    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=120, examples=["admin"])
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    """Bearer access token returned after successful login."""

    access_token: str
    token_type: str = "bearer"


class ErrorResponse(BaseModel):
    """Standard readable error for expected business and auth failures."""

    detail: str
