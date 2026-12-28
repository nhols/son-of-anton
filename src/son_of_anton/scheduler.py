"""Once a minute: hand any due job to the chat agent, and take the nightly backup."""

import asyncio
import logging
import sqlite3
from collections.abc import Awaitable, Callable

from son_of_anton import clock
from son_of_anton.storage import schedules
from son_of_anton.storage.backup import Backup
from son_of_anton.storage.schedules import Schedule

log = logging.getLogger(__name__)


async def tick(
    conn: sqlite3.Connection,
    on_job: Callable[[Schedule], None] | None,
    backup: Backup | None,
) -> None:
    now = clock.now()
    if on_job:
        for job in schedules.take_due(conn, now):
            log.info("scheduled job %s is due", job.name)
            on_job(job)
    if backup:
        await backup.run_if_due(conn, now)


async def run(
    conn: sqlite3.Connection,
    on_job: Callable[[Schedule], None] | None,
    backup: Backup | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    while True:
        try:
            await tick(conn, on_job, backup)
        except Exception:
            log.exception("scheduler tick failed")
        await sleep(60 - clock.now().second)
