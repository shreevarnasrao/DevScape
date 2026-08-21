"""NotificationService — orchestrates the creation of a notification request.

Responsibilities:
* validate the request (user exists, type registered),
* respect the user's channel preferences,
* render the content through the notification type,
* compute the schedule,
* persist the notification + one PENDING delivery row per channel.

Actual sending is done asynchronously by the worker through ``Dispatcher`` —
creation and delivery are deliberately decoupled so scheduling "for later"
is trivial.
"""

import json
import logging

from sqlalchemy.orm import Session

from app.config import settings
from app.domain.models import Notification, NotificationDelivery
from app.registries import channel_registry, type_registry
from app.repositories import NotificationRepository, UserRepository
from app.services.errors import (
    NoChannelsEnabledError,
    UnknownNotificationTypeError,
    UserNotFoundError,
)
from app.services.scheduling import InvalidScheduleError, compute_scheduled_at

logger = logging.getLogger("notification.service")


class NotificationService:
    def __init__(self) -> None:
        self.users = UserRepository()
        self.notifications = NotificationRepository()

    def create(
        self,
        db: Session,
        user_id: str,
        type_key: str,
        context: dict | None,
        recipient: dict,
        schedule: dict,
    ) -> Notification:
        # --- validate user & type ----------------------------------------
        if not self.users.get(db, user_id):
            raise UserNotFoundError(user_id)
        if type_key not in type_registry.keys():
            raise UnknownNotificationTypeError(type_key, type_registry.keys())
        ntype = type_registry.get(type_key)

        # --- resolve channels through the user's preferences --------------
        enabled = [
            c.key for c in channel_registry.all()
            if c.key in self._enabled_channels(db, user_id, type_key)
        ]
        if not enabled:
            raise NoChannelsEnabledError(ntype.label)

        # --- render content (template method on the type) ------------------
        context = context or ntype.default_context()
        subject, body = ntype.build_content(context)

        # --- compute schedule ------------------------------------------------
        try:
            scheduled_at = compute_scheduled_at(
                schedule.get("mode", "now"),
                schedule.get("delay_seconds"),
                schedule.get("at"),
            )
        except InvalidScheduleError as exc:
            from fastapi import HTTPException

            raise HTTPException(status_code=400, detail=str(exc)) from exc

        # --- persist -----------------------------------------------------------
        notification = Notification(
            user_id=user_id,
            notification_type=type_key,
            subject=subject,
            body=body,
            context_json=json.dumps(context),
            recipient_email=recipient.get("email") or None,
            recipient_phone=recipient.get("phone") or None,
            recipient_device_token=recipient.get("device_token") or None,
            channels_json=json.dumps(enabled),
            scheduled_at=scheduled_at,
            next_attempt_at=scheduled_at,
            status="PENDING",
        )
        notification.deliveries = [
            NotificationDelivery(notification_id=notification.id, channel=c, status="PENDING")
            for c in enabled
        ]
        notification = self.notifications.create(db, notification)
        logger.info(
            "Notification %s queued: type=%s channels=%s scheduled_at=%s",
            notification.id, type_key, enabled, scheduled_at.isoformat(),
        )
        return notification

    def _enabled_channels(self, db: Session, user_id: str, type_key: str) -> list[str]:
        from app.services.preference_service import PreferenceService

        return PreferenceService().enabled_channels(db, user_id, type_key)

    # --- read side --------------------------------------------------------

    def list(self, db: Session) -> list[Notification]:
        return self.notifications.list_all(db)

    def get(self, db: Session, notification_id: str) -> Notification | None:
        return self.notifications.get(db, notification_id)
