"""Registries — how the platform stays extensible.

Instead of ``if channel == "email": ... elif channel == "sms": ...`` chains
spread over the codebase, every channel, notification type and provider is
*registered* in one of these registries at startup. Anything that needs to
loop over "all channels" or look up "the type with key X" asks the registry.

Adding a new channel / type / provider therefore means:
1. write one new class,
2. add one ``register(...)`` line below,
and zero changes anywhere else — the Open/Closed Principle in practice.
"""

from typing import Generic, TypeVar

from app.channels.base import NotificationChannel
from app.channels.email_channel import EmailChannel
from app.channels.push_channel import PushChannel
from app.channels.sms_channel import SmsChannel
from app.notifications.base import NotificationType
from app.notifications.types import (
    OrderConfirmationNotification,
    PasswordResetNotification,
    PromotionalCampaignNotification,
    SecurityAlertNotification,
)
from app.providers.base import Provider
from app.providers.email.amazon_ses import AmazonSesProvider
from app.providers.email.sendgrid import SendGridProvider
from app.providers.push.fcm import FcmProvider
from app.providers.sms.msg91 import Msg91Provider
from app.providers.sms.twilio import TwilioProvider

T = TypeVar("T")


class Registry(Generic[T]):
    """A tiny name -> object map with helpful error messages."""

    def __init__(self, kind: str) -> None:
        self._kind = kind
        self._items: dict[str, T] = {}

    def register(self, key: str, item: T) -> T:
        self._items[key] = item
        return item

    def get(self, key: str) -> T:
        if key not in self._items:
            raise KeyError(f"Unknown {self._kind}: '{key}'. Registered: {sorted(self._items)}")
        return self._items[key]

    def all(self) -> list[T]:
        return list(self._items.values())

    def keys(self) -> list[str]:
        return list(self._items)


# ---------------------------------------------------------------------------
# Registration — the single wiring point of the whole platform.
# ---------------------------------------------------------------------------

channel_registry: Registry[NotificationChannel] = Registry("channel")
channel_registry.register(EmailChannel.key, EmailChannel())
channel_registry.register(SmsChannel.key, SmsChannel())
channel_registry.register(PushChannel.key, PushChannel())

type_registry: Registry[NotificationType] = Registry("notification type")
type_registry.register(OrderConfirmationNotification.key, OrderConfirmationNotification())
type_registry.register(PasswordResetNotification.key, PasswordResetNotification())
type_registry.register(PromotionalCampaignNotification.key, PromotionalCampaignNotification())
type_registry.register(SecurityAlertNotification.key, SecurityAlertNotification())

# Providers are grouped per channel family so a channel can ask for "my
# providers" and try them in configured order (primary + fallbacks).
provider_registry: Registry[Provider] = Registry("provider")


def register_provider(provider: Provider) -> None:
    """Register a provider under '<channel>/<name>' (e.g. 'email/sendgrid')."""
    provider_registry.register(f"{provider.channel}/{provider.name}", provider)


register_provider(SendGridProvider())
register_provider(AmazonSesProvider())
register_provider(TwilioProvider())
register_provider(Msg91Provider())
register_provider(FcmProvider())


def providers_for_channel(channel_key: str) -> list[Provider]:
    """All registered providers willing to deliver on a channel."""
    return [p for p in provider_registry.all() if p.channel == channel_key]
