"""Tests for notification type templates and defaults."""

from app.registries import type_registry


def test_order_confirmation_renders_context():
    t = type_registry.get("order_confirmation")
    subject, body = t.build_content({"order_id": "ORD-7", "customer_name": "Sam", "total": "$9"})
    assert "ORD-7" in subject
    assert "Sam" in body
    assert "$9" in body


def test_types_render_their_own_defaults():
    for t in type_registry.all():
        subject, body = t.build_content(t.default_context())
        assert subject.strip()
        assert body.strip()


def test_default_channels_are_known_channel_keys():
    from app.registries import channel_registry

    for t in type_registry.all():
        assert set(t.default_channels()) <= set(channel_registry.keys())


def test_security_alert_defaults_to_every_channel():
    assert set(type_registry.get("security_alert").default_channels()) == {"email", "sms", "push"}


def test_password_reset_is_email_only_by_default():
    assert type_registry.get("password_reset").default_channels() == ["email"]
