"""Editable system prompts. Each agent supplies its own default."""

import sqlite3


def get(conn: sqlite3.Connection, name: str, default: str) -> str:
    row = conn.execute("SELECT text FROM prompts WHERE name = ?", (name,)).fetchone()
    return row[0] if row else default


def put(conn: sqlite3.Connection, name: str, text: str) -> None:
    conn.execute(
        "INSERT INTO prompts (name, text) VALUES (?, ?) "
        "ON CONFLICT (name) DO UPDATE SET text = excluded.text",
        (name, text),
    )
