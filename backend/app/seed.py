"""Idempotent seed data, run at API startup.

Creates the demo user (with contacts for every channel) and seeds their
preferences from each notification type's default channels. Safe to run on
every boot: it does nothing when the data already exists.
"""

import logging

from sqlalchemy.orm import Session

from app.registries import channel_registry, type_registry
from app.repositories import PreferenceRepository, UserRepository
from app.domain.models import User

logger = logging.getLogger("notification.seed")

DEMO_USER = {
    "name": "Alex Demo",
    "email": "alex.demo@example.com",
    "phone": "+919876543210",
    "device_token": "fcm-demo-device-token-abcdefghijklmnop",
}


def seed(db: Session) -> User:
    users = UserRepository()
    user = users.first(db)
    if user:
        logger.info("Seed skipped — data already present (user %s)", user.id)
        return user

    user = users.create(db, **DEMO_USER)
    logger.info("Seeded demo user %s (%s)", user.name, user.id)

    prefs = PreferenceRepository()
    all_channel_keys = channel_registry.keys()
    for ntype in type_registry.all():
        prefs.replace_for_type(db, user.id, ntype.key, ntype.default_channels(), all_channel_keys)
    logger.info("Seeded preferences for %d notification types", len(type_registry.all()))
    return user
