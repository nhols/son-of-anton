"""A nightly copy of the database, kept somewhere that outlives the server."""

import asyncio
import logging
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from son_of_anton import r2
from son_of_anton.storage import settings

log = logging.getLogger(__name__)

LAST_DAY = "backup_day"
AFTER_HOUR = 3


def snapshot(conn: sqlite3.Connection) -> bytes:
    """The whole database as one consistent, compacted file."""
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "copy.db"
        conn.execute("VACUUM INTO ?", (str(copy),))
        return copy.read_bytes()


@dataclass
class Backup:
    put: r2.Put

    async def run_if_due(self, conn: sqlite3.Connection, now: datetime) -> bool:
        """Once a day, after 03:00. Keeps one copy per weekday, so a week of history."""
        day = f"{now:%Y-%m-%d}"
        if now.hour < AFTER_HOUR or settings.get(conn, LAST_DAY) == day:
            return False
        try:
            await asyncio.to_thread(self.put, f"argus-{now:%a}.db".lower(), snapshot(conn))
        except Exception:
            log.exception("database backup failed")
            return False
        settings.put(conn, LAST_DAY, day)
        log.info("database backed up")
        return True
