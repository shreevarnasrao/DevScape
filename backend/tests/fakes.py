"""Deterministic fake providers for tests (no randomness, no sleeping)."""

from app.providers.base import DeliveryResult, Provider


class FakeSuccessProvider(Provider):
    def __init__(self, name: str = "fake_ok", channel: str = "email"):
        self.name = name
        self.channel = channel

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        return DeliveryResult(success=True, provider=self.name, message_id=f"{self.name}-123")


class FakeFailureProvider(Provider):
    def __init__(self, name: str = "fake_fail", channel: str = "email", error: str = "SMTP timeout"):
        self.name = name
        self.channel = channel
        self.error = error

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        return DeliveryResult(success=False, provider=self.name, error=self.error)
