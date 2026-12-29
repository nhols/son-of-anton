"""Runs the migration and reports what it did."""

import argparse
import asyncio
import os
import sqlite3
from pathlib import Path

from son_of_anton import clock, storage
from son_of_anton.config import Settings
from son_of_anton.eufy import Bridge
from son_of_anton.storage import cameras

from . import analyses, chat, export, extras, recordings


def allow_unknown_recordings(conn: sqlite3.Connection) -> None:
    """A database made before record_id became optional needs its table rebuilt."""
    columns = {row[1]: row[3] for row in conn.execute("PRAGMA table_info(analyses)")}
    if not columns["record_id"]:
        return
    conn.executescript(
        "BEGIN; ALTER TABLE analyses RENAME TO analyses_old;"
        + storage.database.ORIGINAL.split("CREATE TABLE IF NOT EXISTS members")[0]
        + "INSERT INTO analyses SELECT * FROM analyses_old; DROP TABLE analyses_old; COMMIT;"
    )


async def main() -> None:
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(prog="python -m scripts.migrate")
    parser.add_argument("--legacy", type=Path, required=True, help="a copy of the old database")
    parser.add_argument("--export", type=Path, help="a Telegram chat export folder (HTML)")
    parser.add_argument("--db", type=Path, default=settings.db_path, help="the database to fill")
    parser.add_argument("--camera", default="Doorbell", help="the camera the old app analysed")
    options = parser.parse_args()

    legacy = sqlite3.connect(f"file:{options.legacy}?mode=ro", uri=True)
    conn = storage.connect(options.db)
    clock.load(conn)
    device_sn = cameras.by_name(conn).get(options.camera)
    if not device_sn:
        parser.error(f"no camera named {options.camera!r} in {options.db}: add it first")
    if clashing := analyses.clashes(legacy, conn):
        parser.error(f"{clashing} analyses in {options.db} already use ids the old rows need")
    allow_unknown_recordings(conn)

    async with Bridge(settings.bridge_url) as bridge:
        cache = options.legacy.parent / "recordings"
        found = await recordings.by_stamp(bridge, analyses.days(legacy), device_sn, cache)
    conn.execute("BEGIN")
    total, matched = analyses.copy(legacy, conn, device_sn, found)
    print(f"analyses: {total} read, {matched} matched to a HomeBase recording")

    if options.export:
        exported = export.read(options.export)
        bot = chat.bot_name(exported)
        known = conn.execute("SELECT id FROM members WHERE is_bot").fetchone()
        bot_id = known[0] if known else int(os.environ["TELEGRAM_BOT_TOKEN"].split(":")[0])
        ids = chat.member_ids(legacy, conn, exported, bot_id)
        links = chat.alert_links(legacy, exported)
        chat.copy(conn, exported, ids, links, bot)
        alerts = sum(1 for m in exported if m.media == "video")
        print(f"messages: {len(exported)} read from {len(ids)} senders, {alerts} of them alerts")
        print(f"alerts linked to an analysis: {len(links)}")
    print(f"memories: {extras.copy_memories(legacy, conn)} read")
    print(
        f"weekly roundup job: {'added' if extras.seed_roundup(legacy, conn) else 'already there'}"
    )
    conn.execute("COMMIT")


asyncio.run(main())
