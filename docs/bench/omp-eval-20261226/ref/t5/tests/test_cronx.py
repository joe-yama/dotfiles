from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from cronx import next_run

UTC = timezone.utc


def test_every_quarter_hour():
    assert next_run("*/15 * * * *", datetime(2026, 1, 1, 0, 0, tzinfo=UTC)) == datetime(2026, 1, 1, 0, 15, tzinfo=UTC)


def test_last_friday():
    assert next_run("0 18 * * FRIL", datetime(2026, 1, 1, tzinfo=UTC)) == datetime(2026, 1, 30, 18, 0, tzinfo=UTC)


def test_skipped_hour():
    ny = ZoneInfo("America/New_York")
    r = next_run("30 2 * * *", datetime(2027, 3, 13, 12, 0, tzinfo=ny))
    assert r == datetime(2027, 3, 14, 3, 0, tzinfo=ny)


def test_bad_expression():
    with pytest.raises(ValueError):
        next_run("60 * * * *", datetime(2026, 1, 1, tzinfo=UTC))
