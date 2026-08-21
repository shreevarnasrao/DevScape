"""Twilio SMS provider (simulated in this demo)."""

from app.providers.base import SimulatedProvider


class TwilioProvider(SimulatedProvider):
    """Sends SMS through Twilio.

    Real integration: ``pip install twilio`` and call
    ``Client(sid, token).messages.create(...)`` with TWILIO_ACCOUNT_SID /
    TWILIO_AUTH_TOKEN from the environment.
    """

    name = "twilio"
    channel = "sms"
    label = "Twilio"
