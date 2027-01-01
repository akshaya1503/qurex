from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class UserCreate(APIModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def bcrypt_password_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class UserLogin(APIModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def bcrypt_password_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class UserPublic(BaseModel):
    id: str
    name: str
    email: str
    role: str
    center_id: str | None = None
    counter_ids: list[str] = Field(default_factory=list)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class CenterCreate(APIModel):
    name: str = Field(min_length=2, max_length=120)
    address: str = Field(min_length=3, max_length=300)
    description: str = Field(default="", max_length=1000)
    opening_hours: str = Field(default="09:00 - 17:00", max_length=100)


class ServiceCreate(APIModel):
    center_id: str
    name: str = Field(min_length=2, max_length=100)
    average_duration_minutes: int = Field(default=10, ge=1, le=240)
    description: str = Field(default="", max_length=500)


class CounterCreate(APIModel):
    center_id: str
    name: str = Field(min_length=1, max_length=80)
    service_ids: list[str] = Field(default_factory=list)


class QueueTokenCreate(APIModel):
    center_id: str
    service_id: str


class QueueToken(BaseModel):
    id: str
    token_number: str
    center_id: str
    service_id: str
    customer_id: str
    status: str
    estimated_wait_minutes: float
    created_at: datetime
    counter_id: str | None = None


class PredictionInput(APIModel):
    people_waiting: int = Field(ge=0, le=10000)
    active_counters: int = Field(ge=0, le=1000)
    average_service_duration: float = Field(gt=0, le=1440)
    current_hour: int = Field(ge=0, le=23)
    day_of_week: int = Field(ge=0, le=6)
    customers_being_served: int = Field(ge=0, le=10000)
    historical_waiting_time: float = Field(ge=0, le=10000)
    service_category: str = Field(min_length=1, max_length=100)


class PredictionResponse(BaseModel):
    estimated_wait_minutes: float
    model_name: str
    data_source: str


class StatusUpdate(APIModel):
    status: str


class CounterStateUpdate(APIModel):
    paused: bool


class Notification(BaseModel):
    id: str
    title: str
    message: str
    read: bool
    created_at: datetime


def serialize_document(document: dict[str, Any]) -> dict[str, Any]:
    return {**{key: value for key, value in document.items() if key != "_id"}, "id": str(document.get("_id", document.get("id", "")))}
