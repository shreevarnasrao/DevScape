"""Repository layer — every SQL query in the app lives here.

Services never touch SQLAlchemy directly; they talk to these small, focused
classes. Swapping PostgreSQL for another database (or adding a cache) would
only affect this file.
"""

import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Notification, NotificationDelivery, User, UserPreference, utcnow


class UserRepository:
    def get(self, db: Session, user_id: str) -> User | None:
        return db.get(User, user_id)

    def first(self, db: Session) -> User | None:
        return db.scalar(select(User).limit(1))

    def list_all(self, db: Session) -> list[User]:
        return list(db.scalars(select(User).order_by(User.created_at)).all())

    def create(self, db: Session, **kwargs) -> User:
        user = User(**kwargs)
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


class PreferenceRepository:
    def for_user(self, db: Session, user_id: str) -> list[UserPreference]:
        return list(
            db.scalars(select(UserPreference).where(UserPreference.user_id == user_id)).all()
        )

    def for_user_and_type(self, db: Session, user_id: str, ntype: str) -> list[UserPreference]:
        return list(
            db.scalars(
                select(UserPreference).where(
                    UserPreference.user_id == user_id,
                    UserPreference.notification_type == ntype,
                )
            ).all()
        )

    def replace_for_type(
        self, db: Session, user_id: str, ntype: str, channels: list[str], all_channel_keys: list[str]
    ) -> list[UserPreference]:
        """Set the enabled channel list for one (user, type) — replace semantics."""
        existing = {
            p.channel: p
            for p in self.for_user_and_type(db, user_id, ntype)
        }
        for key in all_channel_keys:
            enabled = key in channels
            if key in existing:
                existing[key].enabled = enabled
            else:
                db.add(
                    UserPreference(
                        user_id=user_id, notification_type=ntype, channel=key, enabled=enabled
                    )
                )
        db.commit()
        return self.for_user_and_type(db, user_id, ntype)


class NotificationRepository:
    def create(self, db: Session, notification: Notification) -> Notification:
        db.add(notification)
        db.add_all(notification.deliveries)
        db.commit()
        db.refresh(notification)
        return notification

    def get(self, db: Session, notification_id: str) -> Notification | None:
        return db.get(Notification, notification_id)

    def list_all(self, db: Session, limit: int = 100) -> list[Notification]:
        return list(
            db.scalars(
                select(Notification).order_by(Notification.created_at.desc()).limit(limit)
            ).all()
        )

    def find_due(self, db: Session, now: datetime | None = None) -> list[Notification]:
        """PENDING notifications whose scheduled time has arrived."""
        now = now or utcnow()
        return list(
            db.scalars(
                select(Notification).where(
                    Notification.status == "PENDING",
                    Notification.next_attempt_at <= now,
                )
            ).all()
        )

    def save(self, db: Session, notification: Notification) -> Notification:
        db.commit()
        db.refresh(notification)
        return notification

    # -- convenience accessors used by the API layer -------------------------

    @staticmethod
    def channels_of(notification: Notification) -> list[str]:
        return json.loads(notification.channels_json)

    @staticmethod
    def context_of(notification: Notification) -> dict:
        return json.loads(notification.context_json) if notification.context_json else {}
