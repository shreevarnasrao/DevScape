"""Channel abstraction — the Strategy pattern of the platform.

A *channel* is a delivery medium: email, SMS, push. Each channel knows how
to extract its own recipient from a notification and how to attempt delivery
through an ordered list of providers (primary first, then fallbacks).

``deliver`` is a Template Method: the invariants — refusing to send without
a valid recipient, trying providers in order, stopping at the first success,
reporting a meaningful error — live here once; subclasses only supply the
medium-specific details.
"""

from abc import ABC, abstractmethod

from app.domain.models import Notification
from app.providers.base import DeliveryResult, Provider


class NotificationChannel(ABC):
    """Interface for a delivery medium (email, SMS, push, ...)."""

    #: unique channel key, e.g. "email"
    key: str = "channel"
    #: human friendly label shown in the UI
    label: str = "Channel"
    #: icon (emoji) used by the frontend
    icon: str = "📣"

    @abstractmethod
    def recipient_for(self, notification: Notification) -> str | None:
        """Return this channel's recipient contact, or None if missing.

        Returning None is a failure we can report precisely ("no phone number
        provided for SMS") instead of crashing deep inside a provider.
        """

    @abstractmethod
    def validate_recipient(self, recipient: str) -> str | None:
        """Return an error message if the contact looks malformed, else None."""

    def deliver(self, notification: Notification, providers: list[Provider]) -> DeliveryResult:
        """Attempt delivery through ``providers`` in order; first success wins."""
        recipient = self.recipient_for(notification)
        if recipient is None:
            return DeliveryResult(
                success=False,
                provider=None,
                error=f"No recipient contact provided for the {self.label} channel",
                retryable=False,  # retrying without a contact can never help
            )
        invalid = self.validate_recipient(recipient)
        if invalid:
            return DeliveryResult(success=False, provider=None, error=invalid, retryable=False)

        last_error = "no provider available for this channel"
        for provider in providers:
            result = provider.send(recipient=recipient, subject=notification.subject, body=notification.body)
            if result.success:
                return result
            last_error = f"{provider.name}: {result.error or 'unknown error'}"
        return DeliveryResult(
            success=False, provider=providers[-1].name if providers else None, error=last_error
        )
