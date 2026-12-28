"""Emoji reactions. Telegram sends a person's whole set for a message each time it changes."""

import sqlite3


def replace(conn: sqlite3.Connection, message_id: int, author_id: int, emojis: list[str]) -> None:
    conn.execute(
        "DELETE FROM reactions WHERE message_id = ? AND author_id = ?", (message_id, author_id)
    )
    conn.executemany(
        "INSERT OR IGNORE INTO reactions (message_id, author_id, emoji) VALUES (?, ?, ?)",
        [(message_id, author_id, emoji) for emoji in emojis],
    )


def on(conn: sqlite3.Connection, message_id: int) -> list[dict[str, str]]:
    rows = conn.execute(
        "SELECT a.name, r.emoji FROM reactions r JOIN members a ON a.id = r.author_id "
        "WHERE r.message_id = ? ORDER BY r.rowid",
        (message_id,),
    )
    return [{"from": name, "emoji": emoji} for name, emoji in rows]
