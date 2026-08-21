"""Domain models — the persistent entities of the platform.

These classes describe *what* we store. All database access is centralised
in ``app/repositories.py`` (Repository pattern) so the domain stays free of
query logic.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    """Timezone-aware UTC now — stored on every timestamp we write."""
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


class User(Base):
    """A person who receives notifications.

    The demo ships with one seeded user; authentication/multi-tenancy is
    deliberately out of scope (see README assumptions).
    """

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    device_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    preferences: Mapped[list["UserPreference"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserPreference(Base):
    """Per user, per notification type: is a channel enabled?

    One row per (user, notification type, channel) combination.
    """

    __tablename__ = "user_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", "notification_type", "channel", name="uq_pref_user_type_channel"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    notification_type: Mapped[str] = mapped_column(String(60))
    channel: Mapped[str] = mapped_column(String(30))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    user: Mapped[User] = relationship(back_populates="preferences")


# ---------------------------------------------------------------------------
# Notification lifecycle statuses
# ---------------------------------------------------------------------------
# Notification.status:
#   PENDING    - waiting for the worker to pick it up (immediately or later)
#   PROCESSING - the worker is currently delivering it
#   SENT       - delivered on every selected channel
#   PARTIAL    - delivered on some channels, failed on others
#   FAILED     - failed on every selected channel (after retries)
#
# NotificationDelivery.status: PENDING / SUCCESS / FAILED


class Notification(Base):
    """One notification request: a type, a recipient and the channels chosen
    (already filtered by the user's preferences) plus scheduling info."""

    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    notification_type: Mapped[str] = mapped_column(String(60))

    # Snapshot of the rendered content at request time.
    subject: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    context_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Snapshot of recipient contacts per channel family.
    recipient_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recipient_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    recipient_device_token: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Channels selected for this notification (JSON array of channel keys).
    channels_json: Mapped[str] = mapped_column(Text, default="[]")

    # --- Scheduling ---------------------------------------------------------
    # When the user wants it sent. For immediate delivery this is "now", so
    # the worker picks it up on its next poll (a couple of seconds later).
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # When the worker may next try (retries push this into the future).
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    deliveries: Mapped[list["NotificationDelivery"]] = relationship(
        back_populates="notification", cascade="all, delete-orphan"
    )


class NotificationDelivery(Base):
    """Per-channel outcome of a notification: which provider was used, how
    many attempts were made and what went wrong (failure logging)."""

    __tablename__ = "notification_deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notification_id: Mapped[str] = mapped_column(ForeignKey("notifications.id"))
    channel: Mapped[str] = mapped_column(String(30))
    provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    notification: Mapped[Notification] = relationship(back_populates="deliveries")
