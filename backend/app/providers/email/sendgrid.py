"""SendGrid email provider (simulated in this demo)."""

from app.providers.base import SimulatedProvider


class SendGridProvider(SimulatedProvider):
    """Sends email through SendGrid.

    Real integration: ``pip install sendgrid`` and call
    ``sendgrid.SendGridAPIClient(api_key=os.environ["SENDGRID_API_KEY"])``
    inside ``_deliver_via_api``. The API key would live in the ``.env`` file,
    never in the image.
    """

    name = "sendgrid"
    channel = "email"
    label = "SendGrid"
