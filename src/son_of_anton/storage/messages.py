"""Group chat history. Telegram keeps none for bots, so every message is stored here."""

import sqlite3
from typing import Any

from pydantic import BaseModel

from son_of_anton.storage import reactions
from son_of_anton.storage.database import where

CHAT, CAMERA, SCHEDULE = "chat", "camera", "schedule"


class StoredMessage(BaseModel):
    id: int
    sent_at: str
    author_id: int
    origin: str | None = None
    text: str | None = None
    reply_to: int | None = None
    media_kind: str | None = None
    file_id: str | None = None
    file_name: str | None = None
    mime_type: str | None = None
    analysis_id: int | None = None
    schedule_id: int | None = None
    edited_at: str | None = None


_COLUMNS = list(StoredMessage.model_fields)
# An edit arrives as the same id again: replace what the author can change, keep our own links.
_EDITABLE = ["text", "media_kind", "file_id", "file_name", "mime_type", "edited_at"]
_SAVE = (
    f"INSERT INTO messages ({', '.join(_COLUMNS)}) VALUES ({', '.join('?' * len(_COLUMNS))}) "
    f"ON CONFLICT (id) DO UPDATE SET {', '.join(f'{c} = excluded.{c}' for c in _EDITABLE)}"
)


def save(conn: sqlite3.Connection, message: StoredMessage) -> None:
    conn.execute(_SAVE, [getattr(message, column) for column in _COLUMNS])


_SHOWN = (
    "SELECT m.id, m.sent_at, a.name, m.origin, m.text, m.reply_to, m.media_kind, m.analysis_id "
    "FROM messages m JOIN members a ON a.id = m.author_id "
)
_NEWEST = "ORDER BY m.sent_at DESC, m.id DESC LIMIT ?"


def _show(conn: sqlite3.Connection, rows: list[tuple[Any, ...]]) -> list[dict[str, Any]]:
    """Rows in the shape shown to agents, oldest first."""
    return [
        {
            "id": message_id,
            "at": sent_at,
            "from": name,
            "origin": origin,
            "text": text,
            "reply_to": reply_to,
            "media": media_kind,
            "reactions": reactions.on(conn, message_id),
            "analysis_id": analysis_id,
        }
        for message_id, sent_at, name, origin, text, reply_to, media_kind, analysis_id in rows[::-1]
    ]


def recent(
    conn: sqlite3.Connection, limit: int = 10, origin: str | None = None
) -> list[dict[str, Any]]:
    """The newest messages, oldest first; with `origin`, only the bot's own of that kind."""
    only = "WHERE m.origin = ? " if origin else ""
    values = (origin, limit) if origin else (limit,)
    return _show(conn, conn.execute(_SHOWN + only + _NEWEST, values).fetchall())


def shown(conn: sqlite3.Connection, message_id: int) -> dict[str, Any] | None:
    found = _show(conn, conn.execute(_SHOWN + "WHERE m.id = ?", (message_id,)).fetchall())
    return found[0] if found else None


def search(
    conn: sqlite3.Connection,
    *,
    text: str | None = None,
    author: str | None = None,
    since: str | None = None,
    until: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    clause, args = where(
        [
            ("m.text LIKE ?", text and f"%{text}%"),
            ("a.name LIKE ?", author and f"%{author}%"),
            ("m.sent_at >= ?", since),
            ("m.sent_at <= ?", until),
        ]
    )
    return _show(
        conn, conn.execute(f"{_SHOWN} WHERE {clause} {_NEWEST}", [*args, limit]).fetchall()
    )


def media(conn: sqlite3.Connection, message_id: int) -> tuple[str, str, str | None] | None:
    """The kind, Telegram file id and MIME type of a message's attachment, if it has one."""
    return conn.execute(
        "SELECT media_kind, file_id, mime_type FROM messages WHERE id = ? AND file_id IS NOT NULL",
        (message_id,),
    ).fetchone()


def file_for_analysis(conn: sqlite3.Connection, analysis_id: int) -> str | None:
    """The clip Telegram already holds for an analysis, when its alert was sent."""
    row = conn.execute(
        "SELECT file_id FROM messages WHERE analysis_id = ? AND file_id IS NOT NULL LIMIT 1",
        (analysis_id,),
    ).fetchone()
    return row[0] if row else None
