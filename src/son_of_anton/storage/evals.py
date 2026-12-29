"""Clips someone has marked as worth turning into an eval case."""

import sqlite3


def flag(conn: sqlite3.Connection, analysis_id: int, note: str) -> int:
    row = conn.execute(
        "INSERT INTO eval_flags (analysis_id, note) VALUES (?, ?) RETURNING id",
        (analysis_id, note.strip()),
    ).fetchone()
    return row[0]
