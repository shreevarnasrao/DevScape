"""SMS channel."""

import re

from app.channels.base import NotificationChannel
from app.domain.models import Notification

PHONE_RE = re.compile(r"^\+?[0-9][0-9\s-]{6,19}$")


class SmsChannel(NotificationChannel):
    key = "sms"
    label = "SMS"
    icon = "📱"

    def recipient_for(self, notification: Notification) -> str | None:
        return notification.recipient_phone or None

    def validate_recipient(self, recipient: str) -> str | None:
        if not PHONE_RE.match(recipient):
            return f"'{recipient}' is not a valid phone number (expected e.g. +919876543210)"
        return None
