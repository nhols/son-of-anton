"""Key/value switches. The only one so far pauses video analysis."""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime

VIDEO_PAUSED = "video_paused"  # "0": running; "1": until resumed; otherwise the time to resume at
PAUSE_REASON = "video_pause_reason"


@dataclass(frozen=True)
class Pause:
    until: datetime | None  # None: until someone resumes it
    reason: str | None


def get(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def put(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def pause(conn: sqlite3.Connection, now: datetime | None = None) -> Pause | None:
    """The pause in force, if any. A timed pause ends by itself once its time has passed."""
    value = get(conn, VIDEO_PAUSED, "0")
    if value == "0":
        return None
    until = None if value == "1" else datetime.fromisoformat(value)
    if until and until <= (now or datetime.now(UTC)):
        return None
    return Pause(until, get(conn, PAUSE_REASON) or None)


def video_paused(conn: sqlite3.Connection) -> bool:
    return pause(conn) is not None


def set_video_paused(
    conn: sqlite3.Connection,
    paused: bool,
    *,
    until: datetime | None = None,
    reason: str | None = None,
) -> None:
    put(conn, VIDEO_PAUSED, (until.isoformat() if until else "1") if paused else "0")
    put(conn, PAUSE_REASON, reason or "" if paused else "")
