"""Dispatcher — the worker's engine: sends due notifications.

For every PENDING notification picked up by the worker:
* mark it PROCESSING,
* for each selected channel: resolve its providers (primary + fallbacks from
  configuration) and let the channel deliver,
* record a per-channel delivery result (provider used, attempts, error),
* retry failed channels up to ``MAX_DELIVERY_ATTEMPTS`` with a delay,
* aggregate a final status: SENT / PARTIAL / FAILED.

All failures are logged (console + file) and persisted on the delivery row,
so the UI can show exactly what happened and why.
"""

import logging
from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.domain.models import Notification, NotificationDelivery, utcnow
from app.providers.base import DeliveryResult
from app.registries import channel_registry, provider_registry
from app.repositories import NotificationRepository

logger = logging.getLogger("notification.dispatcher")


class Dispatcher:
    def __init__(self) -> None:
        self.notifications = NotificationRepository()

    def dispatch(self, db: Session, notification: Notification) -> Notification:
        notification.status = "PROCESSING"
        self.notifications.save(db, notification)
        logger.info("Dispatching %s (%s)", notification.id, notification.notification_type)

        retry_scheduled = False
        for delivery in notification.deliveries:
            if delivery.status == "SUCCESS":
                continue  # already delivered on a previous attempt
            result = self._attempt_delivery(db, notification, delivery)
            if (
                delivery.status != "SUCCESS"
                and result.retryable
                and delivery.attempts < settings.max_delivery_attempts
            ):
                retry_scheduled = True

        if retry_scheduled:
            # Some channels failed but still have attempts left — the worker
            # will pick the notification up again after the retry delay.
            notification.status = "PENDING"
            notification.next_attempt_at = utcnow() + timedelta(seconds=settings.retry_delay_seconds)
            logger.warning(
                "Notification %s partially failed — retry scheduled at %s",
                notification.id, notification.next_attempt_at.isoformat(),
            )
        else:
            notification.status = self._aggregate_status(notification)
            notification.sent_at = utcnow()
            logger.info("Notification %s finished with status %s", notification.id, notification.status)
        return self.notifications.save(db, notification)

    # -----------------------------------------------------------------------

    def _attempt_delivery(
        self, db: Session, notification: Notification, delivery: NotificationDelivery
    ) -> "DeliveryResult":
        channel = channel_registry.get(delivery.channel)
        providers = self._providers_for(channel.key)

        result = channel.deliver(notification, providers)
        delivery.attempts += 1
        delivery.provider = result.provider
        if result.success:
            delivery.status = "SUCCESS"
            delivery.last_error = None
            logger.info(
                "DELIVERED  notification=%s channel=%s provider=%s message_id=%s",
                notification.id, channel.key, result.provider, result.message_id,
            )
        else:
            delivery.status = "FAILED"
            delivery.last_error = result.error
            logger.error(
                "FAILED     notification=%s channel=%s attempt=%s error=%s",
                notification.id, channel.key, delivery.attempts, result.error,
            )
        return result

    @staticmethod
    def _providers_for(channel_key: str):
        """Ordered provider list from configuration, filtered to what's registered.

        E.g. EMAIL_PROVIDERS=sendgrid,amazon_ses -> [SendGridProvider, SesProvider].
        Unknown names are skipped with a warning, so a typo never crashes delivery.
        """
        raw = {
            "email": settings.email_providers,
            "sms": settings.sms_providers,
            "push": settings.push_providers,
        }.get(channel_key, "")

        providers = []
        for name in [n.strip() for n in raw.split(",") if n.strip()]:
            key = f"{channel_key}/{name}"
            try:
                providers.append(provider_registry.get(key))
            except KeyError:
                logger.warning("Configured provider '%s' is not registered — skipping", key)
        return providers

    @staticmethod
    def _aggregate_status(notification: Notification) -> str:
        statuses = [d.status for d in notification.deliveries]
        if statuses and all(s == "SUCCESS" for s in statuses):
            return "SENT"
        if any(s == "SUCCESS" for s in statuses):
            return "PARTIAL"
        return "FAILED"
