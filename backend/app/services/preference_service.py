"""PreferenceService — resolves which channels a user allows per type."""

from sqlalchemy.orm import Session

from app.registries import channel_registry, type_registry
from app.repositories import PreferenceRepository, UserRepository
from app.services.errors import (
    UnknownChannelError,
    UnknownNotificationTypeError,
    UserNotFoundError,
)


class PreferenceService:
    def __init__(self) -> None:
        self.users = UserRepository()
        self.prefs = PreferenceRepository()

    def get_matrix(self, db: Session, user_id: str) -> dict:
        """The full type x channel grid for the UI.

        Missing rows mean "never configured" — the type's default channels
        are reported so the UI shows something sensible.
        """
        user = self.users.get(db, user_id)
        if not user:
            raise UserNotFoundError(user_id)

        channel_keys = channel_registry.keys()

        matrix = {}
        for ntype in type_registry.all():
            existing = {
                p.channel: p.enabled
                for p in self.prefs.for_user_and_type(db, user_id, ntype.key)
            }
            # A type never configured falls back to its default channel set.
            enabled = (
                {k: existing.get(k, False) for k in channel_keys}
                if existing
                else {k: k in ntype.default_channels() for k in channel_keys}
            )
            matrix[ntype.key] = {
                "type_key": ntype.key,
                "type_label": ntype.label,
                "channels": enabled,
                "configured": bool(existing),
            }
        return {"user_id": user_id, "preferences": matrix}

    def enabled_channels(self, db: Session, user_id: str, type_key: str) -> list[str]:
        """Channels the user has enabled for a type (ordered by registry order).

        Falls back to the type's defaults when the user never configured it.
        """
        if not self.users.get(db, user_id):
            raise UserNotFoundError(user_id)
        ntype = type_registry.get(type_key)
        existing = {
            p.channel: p.enabled for p in self.prefs.for_user_and_type(db, user_id, type_key)
        }
        if not existing:
            return [c.key for c in channel_registry.all() if c.key in ntype.default_channels()]
        return [c.key for c in channel_registry.all() if existing.get(c.key, False)]

    def update_for_type(
        self, db: Session, user_id: str, type_key: str, channels: list[str]
    ) -> dict:
        """Replace the enabled-channel set for one (user, type)."""
        if not self.users.get(db, user_id):
            raise UserNotFoundError(user_id)
        if type_key not in type_registry.keys():
            raise UnknownNotificationTypeError(type_key, type_registry.keys())
        unknown = [c for c in channels if c not in channel_registry.keys()]
        if unknown:
            raise UnknownChannelError(unknown, channel_registry.keys())

        self.prefs.replace_for_type(
            db, user_id, type_key, channels, channel_registry.keys()
        )
        return self.get_matrix(db, user_id)["preferences"][type_key]
