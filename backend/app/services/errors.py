"""Domain errors the API layer translates into meaningful HTTP responses."""

from fastapi import HTTPException, status


class DomainError(HTTPException):
    """Base class for expected, user-facing failures."""


class UserNotFoundError(DomainError):
    def __init__(self, user_id: str):
        super().__init__(status.HTTP_404_NOT_FOUND, f"User '{user_id}' not found")


class UnknownNotificationTypeError(DomainError):
    def __init__(self, key: str, available: list[str]):
        super().__init__(
            status.HTTP_400_BAD_REQUEST,
            f"Unknown notification type '{key}'. Available: {', '.join(available)}",
        )


class UnknownChannelError(DomainError):
    def __init__(self, keys: list[str], available: list[str]):
        super().__init__(
            status.HTTP_400_BAD_REQUEST,
            f"Unknown channel(s) {keys}. Available: {', '.join(available)}",
        )


class NoChannelsEnabledError(DomainError):
    def __init__(self, type_label: str):
        super().__init__(
            status.HTTP_400_BAD_REQUEST,
            f"All channels are disabled for '{type_label}' in the user's preferences — "
            "enable at least one channel before sending.",
        )
