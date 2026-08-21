"""The four concrete notification types required by the brief.

Adding a new type: subclass ``NotificationType`` here and add one
``type_registry.register(...)`` line in ``app/registries.py`` — nothing else
in the system changes.
"""

from app.notifications.base import NotificationType


class OrderConfirmationNotification(NotificationType):
    key = "order_confirmation"
    label = "Order Confirmation"
    description = "Sent after a customer successfully places an order."

    def default_context(self) -> dict:
        return {"order_id": "ORD-10248", "customer_name": "Alex", "total": "₹1,499.00"}

    def build_content(self, context: dict) -> tuple[str, str]:
        subject = f"Order {context.get('order_id', 'unknown')} confirmed 🎉"
        body = (
            f"Hi {context.get('customer_name', 'customer')},\n\n"
            f"Your order {context.get('order_id', 'unknown')} has been confirmed "
            f"for a total of {context.get('total', '—')}.\n"
            "We will let you know as soon as it ships.\n\n"
            "Thanks for shopping with us!"
        )
        return subject, body

    def default_channels(self) -> list[str]:
        return ["email", "push"]


class PasswordResetNotification(NotificationType):
    key = "password_reset"
    label = "Password Reset"
    description = "Sent when a user requests a password reset link."

    def default_context(self) -> dict:
        return {"user_name": "Alex", "reset_link": "https://app.example.com/reset/abc123", "expiry_minutes": "30"}

    def build_content(self, context: dict) -> tuple[str, str]:
        subject = "Reset your password"
        body = (
            f"Hi {context.get('user_name', 'there')},\n\n"
            f"We received a request to reset your password. Use the link below "
            f"(valid for {context.get('expiry_minutes', '30')} minutes):\n\n"
            f"{context.get('reset_link', '<missing link>')}\n\n"
            "If you did not request this, you can safely ignore this email."
        )
        return subject, body

    def default_channels(self) -> list[str]:
        return ["email"]


class PromotionalCampaignNotification(NotificationType):
    key = "promotional_campaign"
    label = "Promotional Campaign"
    description = "Marketing message broadcast to opted-in users."

    def default_context(self) -> dict:
        return {"campaign_name": "Monsoon Sale", "discount": "25%", "promo_code": "RAIN25", "valid_until": "31 August"}

    def build_content(self, context: dict) -> tuple[str, str]:
        subject = f"{context.get('campaign_name', 'Sale')} — {context.get('discount', 'save')} off! 🛍️"
        body = (
            f"Exciting news! Our {context.get('campaign_name', 'sale')} is live.\n\n"
            f"Enjoy {context.get('discount', 'great')} off with code "
            f"{context.get('promo_code', 'PROMO')} — valid until "
            f"{context.get('valid_until', 'stock lasts')}.\n\n"
            "Shop now before it's gone!"
        )
        return subject, body

    def default_channels(self) -> list[str]:
        return ["email", "sms", "push"]


class SecurityAlertNotification(NotificationType):
    key = "security_alert"
    label = "Security Alert"
    description = "Critical account security notice (new device login, password change...)."

    def default_context(self) -> dict:
        return {"event": "New device sign-in", "device": "Chrome on Windows", "location": "Bengaluru, India", "time": "today 14:02"}

    def build_content(self, context: dict) -> tuple[str, str]:
        subject = f"Security alert: {context.get('event', 'account activity')}"
        body = (
            f"We detected: {context.get('event', 'unusual account activity')}.\n\n"
            f"Device: {context.get('device', 'unknown device')}\n"
            f"Location: {context.get('location', 'unknown location')}\n"
            f"When: {context.get('time', 'recently')}\n\n"
            "If this wasn't you, reset your password immediately."
        )
        return subject, body

    def default_channels(self) -> list[str]:
        # Security alerts reach the user on every channel by default.
        return ["email", "sms", "push"]
