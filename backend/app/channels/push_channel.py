"""Push notification channel."""

from app.channels.base import NotificationChannel
from app.domain.models import Notification


class PushChannel(NotificationChannel):
    key = "push"
    label = "Push Notification"
    icon = "🔔"

    def recipient_for(self, notification: Notification) -> str | None:
        return notification.recipient_device_token or None

    def validate_recipient(self, recipient: str) -> str | None:
        if len(recipient) < 20:
            return "device token looks too short to be a valid FCM registration token"
        return None
