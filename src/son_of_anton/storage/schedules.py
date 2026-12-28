"""Recurring jobs for the chat agent, each a cron expression in local time and a prompt."""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from cronsim import CronSim, CronSimError

from son_of_anton import clock

MIN_GAP = timedelta(minutes=15)  # a job may not run more often than this
TOO_LATE = timedelta(days=1)  # a run missed by more than this is skipped, not caught up


@dataclass(frozen=True)
class Schedule:
    id: int
    name: str
    prompt: str
    cron: str
    last_run_at: datetime | None
    created_at: datetime

    def next_run(self, after: datetime) -> datetime:
        return next(CronSim(self.cron, after.astimezone(clock.LOCAL)))


def check(cron: str, now: datetime) -> datetime:
    """The next time a cron expression fires. Raises ValueError if it is invalid or too frequent."""
    try:
        fires = CronSim(cron, now.astimezone(clock.LOCAL))
        first, second = next(fires), next(fires)
    except (CronSimError, StopIteration) as error:
        raise ValueError(f"{cron!r} is not a valid five-field cron expression: {error}") from error
    if second - first < MIN_GAP:
        raise ValueError("A job may run at most every 15 minutes.")
    return first


def _stamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="seconds")


def put(
    conn: sqlite3.Connection, name: str, prompt: str, cron: str, now: datetime | None = None
) -> tuple[int, datetime]:
    """Create a job, or replace the one with this name. Returns its id and next run."""
    now = now or clock.now()
    following = check(cron, now)
    row = conn.execute(
        "INSERT INTO schedules (name, prompt, cron, created_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (name) DO UPDATE SET prompt = excluded.prompt, cron = excluded.cron, "
        "last_run_at = NULL, created_at = excluded.created_at RETURNING id",
        (name.strip(), prompt.strip(), cron.strip(), _stamp(now)),
    ).fetchone()
    return row[0], following


def remove(conn: sqlite3.Connection, schedule_id: int) -> bool:
    return conn.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,)).rowcount > 0


def every(conn: sqlite3.Connection) -> list[Schedule]:
    rows = conn.execute(
        "SELECT id, name, prompt, cron, last_run_at, created_at FROM schedules ORDER BY id"
    )
    return [
        Schedule(
            row_id,
            name,
            prompt,
            cron,
            datetime.fromisoformat(last) if last else None,
            datetime.fromisoformat(created),
        )
        for row_id, name, prompt, cron, last, created in rows
    ]


def take_due(conn: sqlite3.Connection, now: datetime | None = None) -> list[Schedule]:
    """The jobs whose time has come, each marked as run so it is handed out only once.

    Several missed runs count as one, and a run more than a day late is dropped.
    """
    now = now or clock.now()
    due = []
    for job in every(conn):
        slot = job.next_run(job.last_run_at or job.created_at)
        if slot > now:
            continue
        conn.execute("UPDATE schedules SET last_run_at = ? WHERE id = ?", (_stamp(now), job.id))
        if now - slot <= TOO_LATE:
            due.append(job)
    return due
