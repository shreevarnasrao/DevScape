"""Tests for channel behaviour: recipient handling and provider fallback."""

from app.channels.email_channel import EmailChannel
from app.channels.sms_channel import SmsChannel
from app.domain.models import Notification
from tests.fakes import FakeFailureProvider, FakeSuccessProvider


def make_notification(**kwargs) -> Notification:
    defaults = dict(
        id="n1",
        user_id="u1",
        notification_type="order_confirmation",
        subject="Hello",
        body="World",
        recipient_email="alex@example.com",
    )
    defaults.update(kwargs)
    return Notification(**defaults)


# ------------------------------------------------------------------ recipients


def test_email_channel_reads_email_recipient():
    n = make_notification()
    assert EmailChannel().recipient_for(n) == "alex@example.com"


def test_email_channel_returns_none_when_no_email():
    n = make_notification(recipient_email=None)
    assert EmailChannel().recipient_for(n) is None


def test_sms_channel_reads_phone_recipient():
    n = make_notification(recipient_phone="+919876543210")
    assert SmsChannel().recipient_for(n) == "+919876543210"


def test_invalid_email_fails_with_clear_message():
    result = EmailChannel().deliver(make_notification(recipient_email="not-an-email"), [])
    assert not result.success
    assert "not a valid email" in (result.error or "")


def test_missing_recipient_fails_with_clear_message():
    result = EmailChannel().deliver(make_notification(recipient_email=None), [FakeSuccessProvider()])
    assert not result.success
    assert "No recipient contact" in (result.error or "")


# ------------------------------------------------------------------- delivery


def test_delivery_succeeds_with_first_provider():
    result = EmailChannel().deliver(make_notification(), [FakeSuccessProvider()])
    assert result.success
    assert result.provider == "fake_ok"


def test_delivery_falls_back_to_second_provider():
    providers = [FakeFailureProvider(error="503"), FakeSuccessProvider(name="backup")]
    result = EmailChannel().deliver(make_notification(), providers)
    assert result.success
    assert result.provider == "backup"


def test_delivery_reports_error_when_all_providers_fail():
    providers = [FakeFailureProvider(error="503"), FakeFailureProvider(name="p2", error="timeout")]
    result = EmailChannel().deliver(make_notification(), providers)
    assert not result.success
    assert "p2: timeout" in (result.error or "")


def test_delivery_with_no_providers_fails_gracefully():
    result = EmailChannel().deliver(make_notification(), [])
    assert not result.success
