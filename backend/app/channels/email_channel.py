"""Email channel."""

import re

from app.channels.base import NotificationChannel
from app.domain.models import Notification

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EmailChannel(NotificationChannel):
    key = "email"
    label = "Email"
    icon = "✉️"

    def recipient_for(self, notification: Notification) -> str | None:
        return notification.recipient_email or None

    def validate_recipient(self, recipient: str) -> str | None:
        if not EMAIL_RE.match(recipient):
            return f"'{recipient}' is not a valid email address"
        return None
