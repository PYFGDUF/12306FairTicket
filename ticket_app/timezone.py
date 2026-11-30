"""Railway schedules use Beijing time on every host platform."""

from datetime import datetime, timedelta, timezone

BEIJING = timezone(timedelta(hours=8), name="UTC+08:00")


def now() -> datetime:
    return datetime.now(BEIJING)

