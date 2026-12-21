"""Retry delays.

`delay(attempt)` is how long to wait after the given failed attempt. Attempts are numbered
from 1: the first failure waits `base` seconds and every further failure multiplies the
previous wait by `factor`. The result never exceeds `cap`.
"""


def delay(attempt: int, base: float = 1.0, factor: float = 2.0, cap: float = 60.0) -> float:
    return min(cap, base * factor ** (attempt - 1))
