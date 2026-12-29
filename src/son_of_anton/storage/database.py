"""Opens the database and brings its tables up to date."""

import sqlite3
from pathlib import Path

ORIGINAL = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompts (
    name TEXT PRIMARY KEY,
    text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cameras (
    device_sn TEXT PRIMARY KEY,              -- only clips from cameras listed here are analysed
    name      TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS zones (
    id           INTEGER PRIMARY KEY,
    device_sn    TEXT NOT NULL,
    label        TEXT NOT NULL,
    color        TEXT NOT NULL,
    polygon      TEXT NOT NULL,              -- JSON list of [x, y], each 0..1 of the frame
    parking_spot INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS analyses (
    id         INTEGER PRIMARY KEY,
    record_id  INTEGER,                      -- the HomeBase's id; unknown for some old clips
    device_sn  TEXT NOT NULL,
    started_at TEXT NOT NULL,
    result     TEXT NOT NULL,                -- JSON of pipeline.analysis.Analysis
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS members (
    id       INTEGER PRIMARY KEY,            -- Telegram user id, learned from updates
    name     TEXT NOT NULL,
    username TEXT,
    is_bot   INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY,         -- Telegram message_id
    sent_at     TEXT NOT NULL,
    author_id   INTEGER NOT NULL REFERENCES members (id),
    origin      TEXT,                        -- for the bot's own: chat | camera | schedule
    text        TEXT,                        -- message text or media caption
    reply_to    INTEGER,
    media_kind  TEXT,
    file_id     TEXT,
    file_name   TEXT,
    mime_type   TEXT,
    analysis_id INTEGER REFERENCES analyses (id),
    schedule_id INTEGER,
    edited_at   TEXT
);
CREATE TABLE IF NOT EXISTS reactions (
    message_id INTEGER NOT NULL,
    author_id  INTEGER NOT NULL REFERENCES members (id),
    emoji      TEXT NOT NULL,
    PRIMARY KEY (message_id, author_id, emoji)
);
CREATE TABLE IF NOT EXISTS memories (
    id         INTEGER PRIMARY KEY,
    text       TEXT NOT NULL,
    expires_at TEXT,                         -- UTC; empty for a memory kept until forgotten
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS schedules (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    prompt      TEXT NOT NULL,               -- what the chat agent is told when the job runs
    cron        TEXT NOT NULL,               -- five fields, local time
    last_run_at TEXT,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pushes (
    id          INTEGER PRIMARY KEY,
    received_at TEXT NOT NULL,               -- UTC, when the bridge got it
    device_sn   TEXT,
    event_type  INTEGER,
    event_name  TEXT,
    record_id   INTEGER,                     -- the recording it announces, if any
    payload     TEXT NOT NULL                -- JSON, as Eufy sent it
);
"""

# Applied in order, once each; the database remembers how many it has had. Only ever add to the end.
MIGRATIONS = [
    ORIGINAL,
    """
    CREATE TABLE eval_flags (
        id          INTEGER PRIMARY KEY,
        analysis_id INTEGER NOT NULL REFERENCES analyses (id),
        note        TEXT NOT NULL,           -- what was wrong, or what it should have been
        created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """,
    # Why the notifier sent nothing about the clip; empty if it alerted.
    "ALTER TABLE analyses ADD COLUMN no_alert_reason TEXT;",
]


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None)
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, migration in enumerate(MIGRATIONS[version:], version + 1):
        conn.executescript(migration)
        conn.execute(f"PRAGMA user_version = {number}")
    return conn


def where(filters: list[tuple[str, object]]) -> tuple[str, list[object]]:
    """A WHERE clause from (condition, value) pairs, leaving out those whose value is None."""
    used = [(condition, value) for condition, value in filters if value is not None]
    return " AND ".join(c for c, _ in used) or "1", [value for _, value in used]
