"""Tests for the registries — the extensibility mechanism."""

import pytest

from app.registries import (
    Registry,
    channel_registry,
    provider_registry,
    providers_for_channel,
    type_registry,
)


def test_all_three_channels_registered():
    assert set(channel_registry.keys()) == {"email", "sms", "push"}


def test_all_four_types_registered():
    assert set(type_registry.keys()) == {
        "order_confirmation",
        "password_reset",
        "promotional_campaign",
        "security_alert",
    }


def test_email_providers_registered():
    names = {p.name for p in providers_for_channel("email")}
    assert names == {"sendgrid", "amazon_ses"}


def test_sms_providers_registered():
    names = {p.name for p in providers_for_channel("sms")}
    assert names == {"twilio", "msg91"}


def test_push_providers_registered():
    names = {p.name for p in providers_for_channel("push")}
    assert names == {"fcm"}


def test_unknown_key_raises_helpful_error():
    with pytest.raises(KeyError, match="Unknown channel"):
        channel_registry.get("pigeon")


def test_registering_new_item_requires_no_other_changes():
    reg: Registry = Registry("demo")
    reg.register("a", object())
    assert len(reg.all()) == 1
    reg.register("b", object())
    assert reg.keys() == ["a", "b"]
