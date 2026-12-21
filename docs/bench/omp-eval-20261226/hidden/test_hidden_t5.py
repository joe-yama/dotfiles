from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from cronx import next_run

UTC = timezone.utc
NY = ZoneInfo("America/New_York")


def runs(expr, start, n, tz=UTC):
    t = datetime(*start, tzinfo=tz)
    out = []
    for _ in range(n):
        t = next_run(expr, t)
        if t is None:
            out.append(None)
            break
        assert t.tzinfo is tz and t.second == 0 and t.microsecond == 0
        out.append(t.strftime("%Y-%m-%d %H:%M"))
    return out


def instant(t):
    return t.astimezone(UTC)


def test_strictly_later_and_seconds():
    assert next_run("5 * * * *", datetime(2026, 1, 1, 0, 5, tzinfo=UTC)) == datetime(2026, 1, 1, 1, 5, tzinfo=UTC)
    assert next_run("5 * * * *", datetime(2026, 1, 1, 0, 4, 59, 999, tzinfo=UTC)) == datetime(2026, 1, 1, 0, 5, tzinfo=UTC)
    assert next_run("5 * * * *", datetime(2026, 1, 1, 0, 5, 1, tzinfo=UTC)) == datetime(2026, 1, 1, 1, 5, tzinfo=UTC)


def test_wrapped_ranges_and_steps():
    assert runs("0 22-4/2 * * *", (2026, 1, 1, 12), 5) == [
        "2026-01-01 22:00", "2026-01-02 00:00", "2026-01-02 02:00", "2026-01-02 04:00", "2026-01-02 22:00"]
    assert runs("0 0 1 NOV-feb/2 *", (2026, 1, 15), 3) == ["2026-11-01 00:00", "2027-01-01 00:00", "2027-11-01 00:00"]


def test_step_forms():
    assert runs("50/4 3 1 1 *", (2026, 1, 1), 4) == ["2026-01-01 03:50", "2026-01-01 03:54", "2026-01-01 03:58", "2027-01-01 03:50"]
    assert runs("10-20/99 0 * * *", (2026, 1, 1), 2) == ["2026-01-01 00:10", "2026-01-02 00:10"]


def test_dow_seven_and_names():
    # 2026-01-04 is a Sunday
    assert runs("0 0 * * 5-7", (2026, 1, 1), 4) == ["2026-01-02 00:00", "2026-01-03 00:00", "2026-01-04 00:00", "2026-01-09 00:00"]
    assert runs("0 0 * * 7", (2026, 1, 1), 2) == ["2026-01-04 00:00", "2026-01-11 00:00"]
    assert runs("0 0 * * fri-Mon", (2026, 1, 5), 4) == ["2026-01-09 00:00", "2026-01-10 00:00", "2026-01-11 00:00", "2026-01-12 00:00"]
    assert runs("0 0 * * 4/2", (2026, 1, 1), 3) == ["2026-01-03 00:00", "2026-01-08 00:00", "2026-01-10 00:00"]


def test_either_day_field_is_enough():
    assert runs("0 0 13 * FRI", (2026, 1, 1), 4) == ["2026-01-02 00:00", "2026-01-09 00:00", "2026-01-13 00:00", "2026-01-16 00:00"]


def test_star_step_means_both():
    # */10 in day of month begins with "*": 1, 11, 21, 31 and a Sunday
    assert runs("0 0 */10 * SUN", (2026, 1, 1), 3) == ["2026-01-11 00:00", "2026-02-01 00:00", "2026-03-01 00:00"]
    assert runs("0 0 13 * */5", (2026, 1, 1), 2) == ["2026-02-13 00:00", "2026-03-13 00:00"]


def test_last_day_and_offset():
    assert runs("0 0 L * *", (2028, 1, 31), 2) == ["2028-02-29 00:00", "2028-03-31 00:00"]
    assert runs("0 0 L-3 * *", (2026, 2, 1), 2) == ["2026-02-25 00:00", "2026-03-28 00:00"]
    assert runs("0 0 l-30 * *", (2026, 1, 2), 2) == ["2026-03-01 00:00", "2026-05-01 00:00"]


def test_nearest_weekday():
    # 2026-08-01 is a Saturday, 2026-08-15 a Saturday, 2026-05-31 a Sunday, 2026-11-15 a Sunday
    assert runs("0 0 1W 8 *", (2026, 1, 1), 1) == ["2026-08-03 00:00"]
    assert runs("0 0 15w 8 *", (2026, 1, 1), 1) == ["2026-08-14 00:00"]
    assert runs("0 0 31W 5 *", (2026, 1, 1), 1) == ["2026-05-29 00:00"]
    assert runs("0 0 15W 11 *", (2026, 1, 1), 1) == ["2026-11-16 00:00"]
    assert runs("0 0 31W * *", (2026, 1, 31), 1) == ["2026-03-31 00:00"]
    assert runs("0 0 28W 2 *", (2026, 1, 1), 1) == ["2026-02-27 00:00"]


def test_last_weekday():
    assert runs("0 0 LW * *", (2026, 1, 1), 5) == [
        "2026-01-30 00:00", "2026-02-27 00:00", "2026-03-31 00:00", "2026-04-30 00:00", "2026-05-29 00:00"]


def test_nth_weekday():
    assert runs("0 0 * * MON#5", (2026, 1, 1), 2) == ["2026-03-30 00:00", "2026-06-29 00:00"]
    assert runs("0 0 * * 7#1,2#2", (2026, 1, 1), 3) == ["2026-01-04 00:00", "2026-01-13 00:00", "2026-02-01 00:00"]


def test_specials_in_lists():
    assert runs("0 0 1,15W,L * *", (2026, 8, 1), 3) == ["2026-08-14 00:00", "2026-08-31 00:00", "2026-09-01 00:00"]
    assert runs("0 0 L * 5L", (2026, 1, 1), 3) == ["2026-01-30 00:00", "2026-01-31 00:00", "2026-02-27 00:00"]


def test_never_and_rare():
    assert next_run("0 0 30 2 *", datetime(2026, 1, 1, tzinfo=UTC)) is None
    assert next_run("0 0 31W 2,4 *", datetime(2026, 1, 1, tzinfo=UTC)) is None
    assert runs("0 0 29 2 *", (2026, 1, 1), 2) == ["2028-02-29 00:00", "2032-02-29 00:00"]
    assert runs("0 0 29 2 *", (2096, 3, 1), 1) == ["2104-02-29 00:00"]


@pytest.mark.parametrize("expr", [
    "", "* * * *", "* * * * * *", "60 * * * *", "* 24 * * *", "* * 0 * *", "* * 32 * *", "* * * 13 *", "* * * 0 *", "* * * * 8",
    "*/0 * * * *", "5/ * * * *", "1,,2 * * * *", ",1 * * * *", "* * 10-5 * *", "* * L-0 * *", "* * L-31 * *", "* * 32W * *",
    "* * * * 1#0", "* * * * 1#6", "* * * * L", "L * * * *", "* * 5L * *", "* * 1-5W * *", "* * L/2 * *", "* * * * 5L/2",
    "* * * FRI *", "* * * * JAN", "-5 * * * *", "1-2-3 * * * *", "a * * * *", "* * W * *", "1.5 * * * *", "* * * * 1#2#3",
])
def test_invalid(expr):
    with pytest.raises(ValueError):
        next_run(expr, datetime(2026, 1, 1, tzinfo=UTC))


def test_naive_after():
    with pytest.raises(ValueError):
        next_run("* * * * *", datetime(2026, 1, 1))


def test_gap_moves_to_first_instant_after():
    # New York, 2027-03-14: 02:00 -> 03:00
    assert runs("30 2 * * *", (2027, 3, 13, 12), 2, NY) == ["2027-03-14 03:00", "2027-03-15 02:30"]
    lh = ZoneInfo("Australia/Lord_Howe")  # 2026-10-04: 02:00 -> 02:30
    assert runs("15 2 * * *", (2026, 10, 3, 12), 2, lh) == ["2026-10-04 02:30", "2026-10-05 02:15"]


def test_gap_fires_once():
    assert runs("0,20,40 1-3 * * *", (2027, 3, 14, 1, 30), 4, NY) == [
        "2027-03-14 01:40", "2027-03-14 03:00", "2027-03-14 03:20", "2027-03-14 03:40"]
    assert runs("10,50 2 * * *", (2027, 3, 13, 12), 2, NY) == ["2027-03-14 03:00", "2027-03-15 02:10"]


def test_gap_at_midnight():
    cairo = ZoneInfo("Africa/Cairo")  # 2026-04-24: 00:00 -> 01:00
    assert runs("0 0 * * *", (2026, 4, 23, 12), 2, cairo) == ["2026-04-24 01:00", "2026-04-25 00:00"]


def test_fold_fires_first_time_only():
    # New York, 2026-11-01: 02:00 -> 01:00
    a = datetime(2026, 11, 1, 0, 45, tzinfo=NY)
    r1 = next_run("30 1 * * *", a)
    assert instant(r1) == datetime(2026, 11, 1, 5, 30, tzinfo=UTC)
    r2 = next_run("30 1 * * *", r1)
    assert instant(r2) == datetime(2026, 11, 2, 6, 30, tzinfo=UTC)
    r = next_run("*/30 * * * *", r1)
    assert instant(r) == datetime(2026, 11, 1, 7, 0, tzinfo=UTC)


def test_after_in_second_occurrence():
    a = datetime(2026, 11, 1, 1, 10, tzinfo=NY, fold=1)
    assert instant(next_run("45 1 * * *", a)) == datetime(2026, 11, 2, 6, 45, tzinfo=UTC)
    assert instant(next_run("0 * * * *", a)) == datetime(2026, 11, 1, 7, 0, tzinfo=UTC)


def test_fixed_offset():
    tz = timezone(timedelta(hours=5, minutes=30))
    assert runs("0 9 * * MON-FRI", (2026, 1, 2, 10), 1, tz) == ["2026-01-05 09:00"]
