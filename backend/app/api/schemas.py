"""Pydantic request/response schemas — the API contract.

Keeping these separate from the ORM models means the database schema and the
HTTP contract can evolve independently.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------- requests


class RecipientIn(BaseModel):
    email: str | None = None
    phone: str | None = None
    device_token: str | None = None


class ScheduleIn(BaseModel):
    mode: Literal["now", "delay", "at"] = "now"
    delay_seconds: int | None = Field(default=None, ge=0, le=86_400 * 30)
    at: datetime | None = None


class NotificationCreateIn(BaseModel):
    user_id: str
    notification_type: str
    context: dict | None = None
    recipient: RecipientIn = RecipientIn()
    schedule: ScheduleIn = ScheduleIn()


class PreferenceUpdateIn(BaseModel):
    channels: list[str]


# ---------------------------------------------------------------- responses


class DeliveryOut(BaseModel):
    channel: str
    provider: str | None
    status: str
    attempts: int
    last_error: str | None
    updated_at: datetime | None = None


class NotificationOut(BaseModel):
    id: str
    user_id: str
    notification_type: str
    subject: str
    body: str
    channels: list[str]
    status: str
    scheduled_at: datetime
    created_at: datetime | None = None
    sent_at: datetime | None = None
    deliveries: list[DeliveryOut] = Field(default_factory=list)


class NotificationCreatedOut(BaseModel):
    """Response right after requesting a notification (it hasn't sent yet)."""

    id: str
    status: str
    notification_type: str
    channels: list[str]
    scheduled_at: datetime
    message: str
