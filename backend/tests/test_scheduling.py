"""Unit tests for the pure scheduling logic."""

from datetime import datetime, timedelta, timezone

import pytest

from app.services.scheduling import InvalidScheduleError, compute_scheduled_at


def test_mode_now_returns_present_moment():
    before = datetime.now(timezone.utc)
    result = compute_scheduled_at("now")
    after = datetime.now(timezone.utc)
    assert before <= result <= after


def test_mode_delay_adds_seconds():
    result = compute_scheduled_at("delay", delay_seconds=90)
    expected = datetime.now(timezone.utc) + timedelta(seconds=90)
    assert abs((result - expected).total_seconds()) < 1


def test_mode_delay_rejects_missing_seconds():
    with pytest.raises(InvalidScheduleError):
        compute_scheduled_at("delay")


def test_mode_delay_rejects_negative_seconds():
    with pytest.raises(InvalidScheduleError):
        compute_scheduled_at("delay", delay_seconds=-5)


def test_mode_at_accepts_utc_datetime():
    target = datetime(2030, 1, 15, 10, 30, tzinfo=timezone.utc)
    assert compute_scheduled_at("at", at=target) == target


def test_mode_at_treats_naive_as_utc():
    target = datetime(2030, 1, 15, 10, 30)
    result = compute_scheduled_at("at", at=target)
    assert result.tzinfo == timezone.utc
    assert result.hour == 10


def test_mode_at_converts_other_timezone():
    ist = timezone(timedelta(hours=5, minutes=30))
    target = datetime(2030, 1, 15, 16, 0, tzinfo=ist)  # 16:00 IST == 10:30 UTC
    result = compute_scheduled_at("at", at=target)
    assert (result.hour, result.minute) == (10, 30)


def test_unknown_mode_rejected():
    with pytest.raises(InvalidScheduleError):
        compute_scheduled_at("sometime")
