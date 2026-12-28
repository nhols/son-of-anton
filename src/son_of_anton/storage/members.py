"""People and bots seen in the group. Nothing is configured: Telegram tells us who they are."""

import sqlite3


def remember(
    conn: sqlite3.Connection, member_id: int, name: str, username: str | None, is_bot: bool
) -> None:
    conn.execute(
        "INSERT INTO members (id, name, username, is_bot) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (id) DO UPDATE SET name = excluded.name, username = excluded.username",
        (member_id, name, username, is_bot),
    )
