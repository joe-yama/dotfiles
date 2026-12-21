"""Cron expressions with extensions. See SPEC.md."""
from datetime import datetime


def next_run(expr: str, after: datetime) -> datetime | None:
    raise NotImplementedError
