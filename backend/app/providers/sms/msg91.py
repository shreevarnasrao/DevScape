"""MSG91 SMS provider (simulated in this demo)."""

from app.providers.base import SimulatedProvider


class Msg91Provider(SimulatedProvider):
    """Sends SMS through MSG91.

    Real integration: POST to ``https://api.msg91.com/api/v2/sendsms`` with
    the MSG91_AUTH_KEY environment variable.
    """

    name = "msg91"
    channel = "sms"
    label = "MSG91"
