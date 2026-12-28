import sqlite3
from datetime import timedelta

from son_of_anton import clock, scheduler
from son_of_anton.storage import schedules
from son_of_anton.storage.backup import Backup
from son_of_anton.storage.schedules import Schedule


async def test_a_tick_hands_over_due_jobs_once_and_takes_the_backup(
    conn: sqlite3.Connection,
) -> None:
    long_ago = clock.now() - timedelta(hours=3)
    schedules.put(conn, "hourly", "Check the spot.", "0 * * * *", long_ago)
    schedules.put(conn, "yearly", "Happy new year.", "0 0 1 1 *", long_ago)
    ran: list[Schedule] = []
    written: dict[str, bytes] = {}

    await scheduler.tick(conn, ran.append, Backup(written.__setitem__))
    await scheduler.tick(conn, ran.append, Backup(written.__setitem__))

    assert [job.name for job in ran] == ["hourly"]
    assert len(written) == (1 if clock.now().hour >= 3 else 0)
