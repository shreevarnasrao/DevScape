"""End-to-end dispatcher tests on an in-memory database.

These exercise the full send path — status transitions, retries, per-channel
results — with deterministic fake providers instead of the simulated ones.
"""

import pytest

from app.config import settings
from app.domain.models import Notification, NotificationDelivery, utcnow
from app.repositories import NotificationRepository
from app.services.dispatcher import Dispatcher
from tests.fakes import FakeFailureProvider, FakeSuccessProvider


def make_pending_notification(channels: list[str]) -> Notification:
    n = Notification(
        id=f"n-{channels[0]}",
        user_id="u1",
        notification_type="security_alert",
        subject="Test",
        body="Test body",
        recipient_email="alex@example.com",
        recipient_phone="+919876543210",
        recipient_device_token="fcm-demo-device-token-abcdefghijklmnop",
        channels_json=__import__("json").dumps(channels),
        scheduled_at=utcnow(),
        next_attempt_at=utcnow(),
        status="PENDING",
    )
    n.deliveries = [NotificationDelivery(channel=c, status="PENDING") for c in channels]
    return n


def use_providers(monkeypatch, providers):
    monkeypatch.setattr(
        Dispatcher, "_providers_for", staticmethod(lambda channel_key: list(providers))
    )


def test_all_channels_success(db, monkeypatch):
    use_providers(monkeypatch, [FakeSuccessProvider()])
    n = make_pending_notification(["email", "sms", "push"])
    db.add(n)
    db.commit()

    Dispatcher().dispatch(db, n)

    assert n.status == "SENT"
    assert n.sent_at is not None
    assert all(d.status == "SUCCESS" for d in n.deliveries)


def test_all_channels_fail_is_failed_after_exhausting_retries(db, monkeypatch):
    monkeypatch.setattr(settings, "max_delivery_attempts", 1)
    monkeypatch.setattr(settings, "retry_delay_seconds", 0)
    use_providers(monkeypatch, [FakeFailureProvider(error="503 down")])
    n = make_pending_notification(["email"])
    db.add(n)
    db.commit()

    Dispatcher().dispatch(db, n)
    assert n.status == "FAILED"
    assert n.deliveries[0].status == "FAILED"
    assert "503 down" in (n.deliveries[0].last_error or "")


def test_partial_success_is_partial(db, monkeypatch):
    monkeypatch.setattr(settings, "max_delivery_attempts", 1)
    monkeypatch.setattr(settings, "retry_delay_seconds", 0)

    def providers_for(channel_key):
        # email works, sms always fails
        return [FakeSuccessProvider()] if channel_key == "email" else [FakeFailureProvider()]

    monkeypatch.setattr(Dispatcher, "_providers_for", staticmethod(providers_for))
    n = make_pending_notification(["email", "sms"])
    db.add(n)
    db.commit()

    Dispatcher().dispatch(db, n)
    assert n.status == "PARTIAL"


def test_failed_channel_is_retried_on_next_dispatch(db, monkeypatch):
    monkeypatch.setattr(settings, "max_delivery_attempts", 2)
    monkeypatch.setattr(settings, "retry_delay_seconds", 0)
    use_providers(monkeypatch, [FakeFailureProvider(error="temporary hiccup")])
    n = make_pending_notification(["email"])
    db.add(n)
    db.commit()

    Dispatcher().dispatch(db, n)
    assert n.status == "PENDING"  # retry scheduled
    assert n.deliveries[0].attempts == 1

    # The problem is fixed — the retry now succeeds.
    use_providers(monkeypatch, [FakeSuccessProvider()])
    Dispatcher().dispatch(db, n)
    assert n.status == "SENT"
    assert n.deliveries[0].attempts == 2


def test_missing_recipient_is_not_retried(db, monkeypatch):
    # A permanently broken delivery (no contact) must fail fast instead of
    # burning retry attempts that can never succeed.
    monkeypatch.setattr(settings, "max_delivery_attempts", 3)
    monkeypatch.setattr(settings, "retry_delay_seconds", 0)
    use_providers(monkeypatch, [FakeSuccessProvider()])
    n = make_pending_notification(["push"])
    n.recipient_device_token = None  # push has no contact
    db.add(n)
    db.commit()

    Dispatcher().dispatch(db, n)
    assert n.status == "FAILED"  # not PENDING-for-retry
    assert n.deliveries[0].attempts == 1


def test_find_due_returns_only_notifications_whose_time_came(db):
    from datetime import timedelta

    due = make_pending_notification(["email"])
    due.next_attempt_at = utcnow() - timedelta(seconds=5)
    not_yet = make_pending_notification(["sms"])
    not_yet.id = "n-future"
    not_yet.next_attempt_at = utcnow() + timedelta(hours=1)
    db.add_all([due, not_yet])
    db.commit()

    found = NotificationRepository().find_due(db)
    assert [n.id for n in found] == [due.id]
