# cronx

`cronx.next_run(expr, after)` returns the first time strictly later than `after` at which `expr` fires,
or `None` if it does not fire within 10 years of `after`. `after` is a timezone-aware `datetime`
(`zoneinfo.ZoneInfo` or fixed offset) and the result is in the same `tzinfo`, with seconds and
microseconds 0. A naive `after` raises `ValueError`. Any invalid expression raises `ValueError`.

## Expression

Five fields separated by whitespace: minute, hour, day of month, month, day of week.

| field | values | names |
|---|---|---|
| minute | 0-59 | |
| hour | 0-23 | |
| day of month | 1-31 | |
| month | 1-12 | JAN-DEC |
| day of week | 0-7 (0 and 7 are Sunday) | SUN-SAT |

Names are case-insensitive and can be used wherever a number of that field can, except as a step.

A field is a comma-separated list of items. A field matches if any of its items does.

- `*` - every value.
- `a` - one value.
- `a-b` - from a to b, both included. If a is greater than b the range wraps around the end of the field
  (`22-2` in hour is 22, 23, 0, 1, 2; `FRI-MON` is Friday to Monday). In day of month wrapping is an error.
  In day of week a 7 at the end of a range means the Sunday after Saturday: `5-7` is Friday, Saturday, Sunday.
- `*/n`, `a-b/n` - every n-th value of the range, starting with its first value and following the range
  in order, wrapped or not (`22-4/2` in hour is 22, 0, 2, 4).
- `a/n` - the same as `a-max/n`, where max is the largest value of the field (6 for day of week).
- n must be at least 1. It may be larger than the range; then only the first value matches.

Only in day of month:

- `L` - the last day of the month. `L-n` - n days before the last day (n from 1 to 30); in a month where that
  day does not exist it does not match.
- `nW` - the weekday (Monday to Friday) nearest to day n of the month, never leaving the month: if day n is a
  Saturday it is the Friday before, or Monday the 3rd if n is 1; if day n is a Sunday it is the Monday after,
  or the Friday before if day n is the last day of the month. In a month without a day n it does not match.
- `LW` - the last weekday (Monday to Friday) of the month.

Only in day of week:

- `d#k` - the k-th (1 to 5) such day of the month; if there is none it does not match in that month.
- `dL` - the last such day of the month (`5L`, `FRIL`).

`L`, `W` and `LW` are case-insensitive as well. The special items cannot be combined with ranges or steps, but
can be items of a list (`1,15W,L`).

## Which days

If the day of month field or the day of week field begins with `*`, a day has to match both fields. If neither
does, a day that matches either of them is enough.

## Daylight saving time

The fields are matched against local wall-clock time.

- A local time that is skipped when the clocks go forward fires at the first instant after the gap instead. If
  several skipped times, or a skipped time and a regular one, end up at the same instant, it fires once.
- A local time that happens twice when the clocks go back fires only the first time.
- "Strictly later" compares instants, not wall-clock times.
