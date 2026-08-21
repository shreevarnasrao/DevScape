"""Tests for NotificationService — the orchestration of a send request."""

import json
from datetime import timedelta, timezone

import pytest

from app.domain.models import utcnow
from app.repositories import PreferenceRepository, UserRepository
from app.registries import channel_registry
from app.services.errors import NoChannelsEnabledError, UnknownNotificationTypeError
from app.services.notification_service import NotificationService


@pytest.fixture
def user(db):
    return UserRepository().create(
        db,
        name="Alex Demo",
        email="alex@example.com",
        phone="+919876543210",
        device_token="fcm-demo-device-token-abcdefghijklmnop",
    )


def seed_preferences(db, user, type_key, channels):
    PreferenceRepository().replace_for_type(
        db, user.id, type_key, channels, channel_registry.keys()
    )


def recipient():
    return {
        "email": "alex@example.com",
        "phone": "+919876543210",
        "device_token": "fcm-demo-device-token-abcdefghijklmnop",
    }


def test_create_selects_only_channels_enabled_in_preferences(db, user):
    seed_preferences(db, user, "promotional_campaign", ["email"])  # sms+push disabled
    n = NotificationService().create(
        db, user.id, "promotional_campaign", None, recipient(), {"mode": "now"}
    )
    assert json.loads(n.channels_json) == ["email"]
    assert [d.channel for d in n.deliveries] == ["email"]


def test_create_uses_type_defaults_when_user_never_configured(db, user):
    n = NotificationService().create(
        db, user.id, "password_reset", None, recipient(), {"mode": "now"}
    )
    assert json.loads(n.channels_json) == ["email"]  # password reset default


def test_create_rejects_when_all_channels_disabled(db, user):
    seed_preferences(db, user, "password_reset", [])
    with pytest.raises(NoChannelsEnabledError):
        NotificationService().create(
            db, user.id, "password_reset", None, recipient(), {"mode": "now"}
        )


def test_create_rejects_unknown_type(db, user):
    with pytest.raises(UnknownNotificationTypeError):
        NotificationService().create(
            db, user.id, "carrier_pigeon", None, recipient(), {"mode": "now"}
        )


def test_create_schedules_delay_in_the_future(db, user):
    before = utcnow()
    n = NotificationService().create(
        db, user.id, "security_alert", None, recipient(),
        {"mode": "delay", "delay_seconds": 120},
    )
    # SQLite returns naive datetimes; Postgres keeps the tz — handle both.
    scheduled = n.scheduled_at
    if scheduled.tzinfo is None:
        scheduled = scheduled.replace(tzinfo=timezone.utc)
    lower = before + timedelta(seconds=119)
    upper = before + timedelta(seconds=121)
    assert lower <= scheduled <= upper
    assert n.status == "PENDING"


def test_create_renders_content_from_context(db, user):
    n = NotificationService().create(
        db, user.id, "order_confirmation",
        {"order_id": "ORD-42", "customer_name": "Riya", "total": "₹10"},
        recipient(), {"mode": "now"},
    )
    assert "ORD-42" in n.subject
    assert "Riya" in n.body
