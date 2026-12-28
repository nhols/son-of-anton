"""The household's time zone. Stored times are UTC; people and schedules think in local time."""

import sqlite3
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from son_of_anton.storage import settings

TIMEZONE = "timezone"  # a setting in the database, such as "Europe/Paris"; UTC until set
LOCAL: ZoneInfo = ZoneInfo("UTC")


def load(conn: sqlite3.Connection) -> None:
    """Take the time zone from the database. Call once at startup."""
    global LOCAL  # noqa: PLW0603
    LOCAL = ZoneInfo(settings.get(conn, TIMEZONE, "UTC"))


def now() -> datetime:
    return datetime.now(LOCAL)


def aware(value: datetime) -> datetime:
    """A time given without an offset is taken as local time."""
    return value if value.tzinfo else value.replace(tzinfo=LOCAL)


def short(value: datetime) -> str:
    return f"{value.astimezone(LOCAL):%a %d %b %Y %H:%M}"


def utc_clock(value: datetime) -> str:
    return f"{value.astimezone(UTC):%H:%M}"
