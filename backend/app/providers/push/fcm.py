"""Firebase Cloud Messaging push provider (simulated in this demo)."""

from app.providers.base import SimulatedProvider


class FcmProvider(SimulatedProvider):
    """Sends push notifications through Firebase Cloud Messaging.

    Real integration: ``pip install firebase-admin`` and initialise with a
    service-account JSON referenced by the FCM_CREDENTIALS_FILE environment
    variable, then call ``messaging.send(...)``.
    """

    name = "fcm"
    channel = "push"
    label = "Firebase Cloud Messaging"
