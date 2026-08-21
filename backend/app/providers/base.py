"""Provider abstraction — one interface behind every delivery vendor.

A *provider* is the concrete service that physically delivers a message on a
channel (SendGrid and Amazon SES for email, Twilio and MSG91 for SMS, FCM for
push). Channels depend only on this ``Provider`` interface, so adding a new
vendor means writing one small subclass and registering it — no existing code
changes (Open/Closed Principle).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.config import settings


@dataclass
class DeliveryResult:
    """Outcome of one provider attempt, used for logging and persistence."""

    success: bool
    provider: str
    message_id: str | None = None
    error: str | None = None
    retryable: bool = True  # False for permanent errors (bad/missing recipient)


class SimulatedDeliveryError(Exception):
    """Raised by the demo providers to mimic a vendor API failure."""


class Provider(ABC):
    """Interface every delivery vendor must implement."""

    #: unique provider key, e.g. "sendgrid"
    name: str = "provider"
    #: channel family this provider serves: "email" | "sms" | "push"
    channel: str = ""
    #: human friendly label shown in the UI
    label: str = "Provider"

    @abstractmethod
    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        """Deliver a message to ``recipient`` and report the outcome.

        Never raises for delivery failures — a failed delivery is a *result*
        (``DeliveryResult.success=False``), not an exception. Only truly
        unexpected bugs should propagate.
        """


class SimulatedProvider(Provider):
    """Base class for the demo providers used by this project.

    It behaves like a real vendor client: latency, a configurable failure
    probability and a provider message id. To integrate a real vendor you
    would subclass it (or ``Provider`` directly) and replace
    ``_deliver_via_api`` with the actual HTTP call, reading credentials from
    environment variables — see README "Plugging in real providers".
    """

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        try:
            message_id = self._deliver_via_api(recipient, subject, body)
        except SimulatedDeliveryError as exc:
            return DeliveryResult(success=False, provider=self.name, error=str(exc))
        return DeliveryResult(success=True, provider=self.name, message_id=message_id)

    def _deliver_via_api(self, recipient: str, subject: str, body: str) -> str:
        """Simulated vendor call. Override this method for a real vendor."""
        import random
        import time
        import uuid

        time.sleep(settings.simulated_latency_seconds)
        if random.random() < settings.simulated_failure_rate:
            raise SimulatedDeliveryError(
                f"{self.name} API responded 503 Service Unavailable (simulated failure)"
            )
        return f"{self.name}-{uuid.uuid4().hex[:12]}"
