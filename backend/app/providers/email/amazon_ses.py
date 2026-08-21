"""Amazon SES email provider (simulated in this demo)."""

from app.providers.base import SimulatedProvider


class AmazonSesProvider(SimulatedProvider):
    """Sends email through Amazon Simple Email Service.

    Real integration: ``pip install boto3`` and call ``ses.send_email`` with
    credentials from environment variables (AWS_ACCESS_KEY_ID /
    AWS_SECRET_ACCESS_KEY) inside ``_deliver_via_api``.
    """

    name = "amazon_ses"
    channel = "email"
    label = "Amazon SES"
