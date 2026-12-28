import sqlite3
from typing import Any

from telegram import Update

from son_of_anton.storage import messages
from son_of_anton.telegram.recorder import record

GROUP = {"id": -100, "type": "supergroup"}
FIRST = {"id": 1, "is_bot": False, "first_name": "Member A"}
SECOND = {"id": 2, "is_bot": False, "first_name": "Member B", "username": "member_b"}


def update(**body: Any) -> Update:
    return Update.de_json({"update_id": 1, **body}, None)


def message(message_id: int, sender: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"message_id": message_id, "date": 1798460000, "chat": GROUP, "from": sender, **extra}


def test_a_text_message_is_stored_with_its_author(conn: sqlite3.Connection) -> None:
    record(conn, update(message=message(5, FIRST, text="hello")))

    (stored,) = messages.recent(conn)
    assert stored == {
        "id": 5,
        "at": "2026-12-28T12:13:20+00:00",
        "from": "Member A",
        "origin": None,
        "text": "hello",
        "reply_to": None,
        "media": None,
        "reactions": [],
        "analysis_id": None,
    }


def test_members_are_learned_from_updates_not_configured(conn: sqlite3.Connection) -> None:
    record(conn, update(message=message(5, FIRST, text="hi")))
    record(conn, update(message=message(6, {**SECOND, "first_name": "Old name"}, text="hi")))
    record(conn, update(message=message(7, SECOND, text="renamed")))

    rows = conn.execute("SELECT id, name, username FROM members ORDER BY id").fetchall()
    assert rows == [(1, "Member A", None), (2, "Member B", "member_b")]


def test_a_photo_reply_keeps_the_largest_file_and_the_caption(conn: sqlite3.Connection) -> None:
    sizes = [
        {"file_id": "small", "file_unique_id": "a", "width": 90, "height": 90},
        {"file_id": "large", "file_unique_id": "b", "width": 900, "height": 900},
    ]
    reply = {"message_id": 4, "date": 1798450000, "chat": GROUP}
    record(
        conn,
        update(
            message=message(5, SECOND, photo=sizes, caption="this one?", reply_to_message=reply)
        ),
    )

    (stored,) = messages.recent(conn)
    assert (stored["media"], stored["text"], stored["reply_to"]) == ("photo", "this one?", 4)
    assert conn.execute("SELECT file_id FROM messages").fetchone() == ("large",)


def test_a_document_keeps_its_name_and_type(conn: sqlite3.Connection) -> None:
    document = {
        "file_id": "doc",
        "file_unique_id": "d",
        "file_name": "bill.pdf",
        "mime_type": "application/pdf",
    }
    record(conn, update(message=message(5, FIRST, document=document)))

    row = conn.execute("SELECT media_kind, file_id, file_name, mime_type FROM messages").fetchone()
    assert row == ("document", "doc", "bill.pdf", "application/pdf")


def test_an_edit_replaces_the_text_and_keeps_our_links(conn: sqlite3.Connection) -> None:
    record(conn, update(message=message(5, FIRST, text="frist")))
    conn.execute("UPDATE messages SET origin = 'camera' WHERE id = 5")
    record(conn, update(edited_message=message(5, FIRST, text="first", edit_date=1798460060)))

    row = conn.execute("SELECT text, origin, edited_at FROM messages").fetchall()
    assert row == [("first", "camera", "2026-12-28T12:14:20+00:00")]


def test_reactions_follow_each_persons_latest_set(conn: sqlite3.Connection) -> None:
    def react(user: dict[str, Any], *emojis: str) -> Update:
        new = [{"type": "emoji", "emoji": emoji} for emoji in emojis]
        body = {"chat": GROUP, "message_id": 5, "date": 1798460000, "user": user}
        return update(message_reaction={**body, "old_reaction": [], "new_reaction": new})

    record(conn, update(message=message(5, FIRST, text="look")))
    record(conn, react(SECOND, "👍"))
    record(conn, react(FIRST, "🔥", "👀"))
    record(conn, react(SECOND, "❤"))
    assert messages.recent(conn)[0]["reactions"] == [
        {"from": "Member A", "emoji": "🔥"},
        {"from": "Member A", "emoji": "👀"},
        {"from": "Member B", "emoji": "❤"},
    ]

    record(conn, react(FIRST))
    assert messages.recent(conn)[0]["reactions"] == [{"from": "Member B", "emoji": "❤"}]


def test_service_messages_are_not_recorded(conn: sqlite3.Connection) -> None:
    upgraded = update(message=message(5, FIRST, migrate_to_chat_id=-1001))

    assert record(conn, upgraded) is None
    assert messages.recent(conn) == []
