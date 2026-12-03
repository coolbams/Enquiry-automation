from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)
from datetime import datetime, UTC
from typing import Annotated

import uuid


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)

UTCDateTime = Annotated[datetime, AfterValidator(_ensure_utc)]

class EnquiryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=100)
    message: str = Field(min_length=1, max_length=500)
    website: str | None = None

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).lower()


class EnquiryResponse(BaseModel):
    message: str

class EnquiryLogResponse(BaseModel):
    status: str
    sent_confirmation_email: bool
    is_human: bool
    error_message: str | None = None
    created_at: UTCDateTime

    model_config = {"from_attributes": True}

class EnquiryDetailsResponse(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    message: str
    received_at: UTCDateTime
    logs: list[EnquiryLogResponse] = []

    model_config = {"from_attributes": True}

class AdminStatsResponse(BaseModel):
    total_enquiries: int
    emails_sent: int
    emails_failed: int
    bots_blocked: int


class AdminLoginRequest(BaseModel):
    username: str
    password: str

