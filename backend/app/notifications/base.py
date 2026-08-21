"""Notification type abstraction.

A *notification type* is the business event that triggers a message — order
confirmation, password reset, promotional campaign, security alert. Each type
owns its subject/body templates and a sensible default channel set (used when
seeding user preferences).

Types are rendered from a ``context`` dictionary (e.g. the order id), which
the frontend lets the caller customise per request.
"""

from abc import ABC, abstractmethod


class NotificationType(ABC):
    """Interface for a business notification event."""

    #: unique type key, e.g. "order_confirmation"
    key: str = "type"
    #: human friendly label shown in the UI
    label: str = "Notification"
    #: one-line explanation shown in the UI
    description: str = ""

    @abstractmethod
    def default_context(self) -> dict:
        """Sensible placeholder values so the UI can pre-fill the form."""

    @abstractmethod
    def build_content(self, context: dict) -> tuple[str, str]:
        """Render (subject, body) from the given context."""

    @abstractmethod
    def default_channels(self) -> list[str]:
        """Channels enabled by default for this type (seed data)."""

    def context_fields(self) -> list[str]:
        """Context keys the templates understand — drives the UI form."""
        return list(self.default_context())
