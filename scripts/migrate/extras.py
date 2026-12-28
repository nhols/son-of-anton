"""The small things: old memories, and the weekly roundup as a scheduled job."""

import json
import sqlite3

from son_of_anton.storage import memories, schedules

ROUNDUP = ("weekly-roundup", "0 22 * * 0")  # Sundays at 22:00, as the old app ran it
ROUNDUP_BRIEF = """
Write this week's roundup and send it to the group as a single message.

First read every analysis from the last seven days with `get_analyses`: set `since` to seven days
ago and `limit` to 3000. Then follow these instructions, which were written for this job:

"""
FALLBACK = """
Summarise the week concisely: lead with the overall pattern, mention the genuinely notable events,
and do not list routine activity one by one. Base it only on the analyses.
"""


def copy_memories(legacy: sqlite3.Connection, conn: sqlite3.Connection) -> int:
    known = {memory["text"] for memory in memories.current(conn)}
    old = [text.strip() for (text,) in legacy.execute("SELECT memory_text FROM agent_memories")]
    for text in old:
        if text not in known:
            memories.add(conn, text[: memories.MAX_LENGTH])
    return len(old)


def seed_roundup(legacy: sqlite3.Connection, conn: sqlite3.Connection) -> bool:
    """Adds the roundup job, with the old app's own roundup prompt, unless it already exists."""
    name, cron = ROUNDUP
    if any(job.name == name for job in schedules.every(conn)):
        return False
    latest = legacy.execute("SELECT config_json FROM config_updates ORDER BY id DESC LIMIT 1")
    config = json.loads(row[0]) if (row := latest.fetchone()) else {}
    wanted = (config.get("weekly_roundup_sys_prompt") or FALLBACK).strip()
    schedules.put(conn, name, ROUNDUP_BRIEF.strip() + "\n\n" + wanted, cron)
    return True
