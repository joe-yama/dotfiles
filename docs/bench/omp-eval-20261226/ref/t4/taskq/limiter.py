"""Token bucket.

A bucket holds at most `burst` tokens and starts full. Tokens are added continuously at
`rate` per second.

- `try_take(now, n=1)` first refills for the time since the last call, then takes `n` tokens
  if at least `n` are available. A failed call takes nothing.
- `wait_time(now, n=1)` is the number of seconds until `n` tokens will be available: 0.0 if
  they already are, None if `n` is larger than `burst`. It is a pure query.
- Time never runs backwards: a `now` earlier than the latest one seen counts as the latest
  one seen.
"""


class TokenBucket:
    def __init__(self, rate: float, burst: float, now: float = 0.0):
        self.rate = rate
        self.burst = burst
        self.tokens = burst
        self.last = now

    def _refill(self, now: float) -> None:
        elapsed = max(0.0, now - self.last)
        self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
        self.last = max(self.last, now)

    def try_take(self, now: float, n: float = 1) -> bool:
        self._refill(now)
        if self.tokens >= n:
            self.tokens -= n
            return True
        return False

    def wait_time(self, now: float, n: float = 1) -> float | None:
        if n > self.burst:
            return None
        tokens = min(self.burst, self.tokens + max(0.0, now - self.last) * self.rate)
        now = max(now, self.last)
        if tokens >= n:
            return 0.0
        return (n - tokens) / self.rate
