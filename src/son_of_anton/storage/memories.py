"""Things the household has asked the agent to keep in mind, some only for a while."""

import sqlite3
from datetime import UTC, datetime
from typing import Any

from son_of_anton import clock

MAX_LENGTH = 300
MAX_COUNT = 30


def _stamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="seconds")


def current(conn: sqlite3.Connection, now: datetime | None = None) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, text, expires_at FROM memories "
        "WHERE expires_at IS NULL OR expires_at > ? ORDER BY id",
        (_stamp(now or clock.now()),),
    )
    return [{"id": row_id, "text": text, "until": until} for row_id, text, until in rows]


def add(
    conn: sqlite3.Connection,
    text: str,
    until: datetime | None = None,
    now: datetime | None = None,
) -> int:
    """Raises ValueError if the memory is too long or there are already too many."""
    text = text.strip()
    if not text or len(text) > MAX_LENGTH:
        raise ValueError(f"A memory must be 1 to {MAX_LENGTH} characters; this is {len(text)}.")
    if len(current(conn, now)) >= MAX_COUNT:
        raise ValueError(f"There are already {MAX_COUNT} memories. Forget one first.")
    row = conn.execute(
        "INSERT INTO memories (text, expires_at) VALUES (?, ?) RETURNING id",
        (text, _stamp(until) if until else None),
    ).fetchone()
    return row[0]


def remove(conn: sqlite3.Connection, memory_id: int) -> bool:
    return conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,)).rowcount > 0


def described(conn: sqlite3.Connection, now: datetime | None = None) -> str | None:
    """What the agents are told on every run."""
    lines = [
        f"- [{m['id']}] {m['text']}"
        + (f" (until {clock.short(datetime.fromisoformat(m['until']))})" if m["until"] else "")
        for m in current(conn, now)
    ]
    if not lines:
        return None
    return "Things the household has asked you to keep in mind:\n" + "\n".join(lines)
