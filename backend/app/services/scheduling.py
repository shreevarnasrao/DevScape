"""Pure scheduling logic — no database, no HTTP, easy to unit test.

Three scheduling modes (per the brief):
* ``now``            -> deliver immediately
* ``delay``          -> deliver after N seconds
* ``at``             -> deliver at a specific date and time
"""

from datetime import datetime, timedelta, timezone


class InvalidScheduleError(ValueError):
    """Raised when the schedule request cannot be understood."""


def compute_scheduled_at(mode: str, delay_seconds: int | None = None, at: datetime | None = None) -> datetime:
    """Translate a schedule request into the UTC moment the worker fires."""
    if mode == "now":
        return datetime.now(timezone.utc)

    if mode == "delay":
        if delay_seconds is None or delay_seconds < 0:
            raise InvalidScheduleError("delay mode requires delay_seconds >= 0")
        return datetime.now(timezone.utc) + timedelta(seconds=delay_seconds)

    if mode == "at":
        if at is None:
            raise InvalidScheduleError("at mode requires a date-time")
        if at.tzinfo is None:  # treat naive timestamps as UTC
            at = at.replace(tzinfo=timezone.utc)
        return at.astimezone(timezone.utc)

    raise InvalidScheduleError(f"unknown schedule mode '{mode}' (expected now|delay|at)")
