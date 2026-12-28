"""Exported messages into the new tables: who sent them, and which analysis an alert came from."""

import sqlite3
from collections import Counter
from datetime import datetime

from son_of_anton.storage import members, messages

from .export import Exported

EARLY = 3  # Telegram stamps a message up to this many seconds before the old app logged sending it


def bot_name(exported: list[Exported]) -> str:
    """The bot is whoever posted the videos."""
    return Counter(m.sender for m in exported if m.media == "video").most_common(1)[0][0]


def member_ids(
    legacy: sqlite3.Connection, conn: sqlite3.Connection, exported: list[Exported], bot_id: int
) -> dict[str, int]:
    """Telegram ids for the names in the export, which shows people as the exporter's contacts.

    The old database holds each person's real id and name. A name that matches is paired first;
    if one person is left over on each side, they are paired too.
    """
    bot = bot_name(exported)
    people = dict(
        legacy.execute(
            "SELECT sender_display_name, CAST(sender_user_id AS INTEGER) "
            "FROM telegram_chat_messages "
            "WHERE direction = 'inbound' AND sender_user_id IS NOT NULL"
        )
    )
    names = {m.sender for m in exported} - {bot}
    found = {name: (people.pop(name), name) for name in sorted(names) if name in people}
    unnamed = sorted(names - set(found))
    if len(unnamed) == 1 and len(people) == 1:
        ((real_name, real_id),) = people.items()
        found[unnamed[0]] = (real_id, real_name)
    for offset, name in enumerate(n for n in unnamed if n not in found):
        found[name] = (
            -1 - offset,
            name,
        )  # nobody to pair with: an id Telegram never uses
    members.remember(conn, bot_id, bot, None, True)
    for member_id, real_name in found.values():
        members.remember(conn, member_id, real_name, None, False)
    return {bot: bot_id} | {name: member_id for name, (member_id, _) in found.items()}


def alert_links(legacy: sqlite3.Connection, exported: list[Exported]) -> dict[int, int]:
    """Which analysis each exported alert came from, matched on when it was sent."""
    waiting: dict[int, list[Exported]] = {}
    for message in exported:
        if message.media == "video":
            waiting.setdefault(int(message.sent_at.timestamp()), []).append(message)
    links: dict[int, int] = {}
    sent = legacy.execute(
        "SELECT created_at, vid_analysis_id, message FROM sent_notifications "
        "WHERE vid_analysis_id IS NOT NULL ORDER BY created_at"
    )
    for created_at, analysis_id, text in sent:
        logged = int(datetime.fromisoformat(created_at).timestamp())
        near = [m for second in range(logged - EARLY, logged + 1) for m in waiting.get(second, [])]
        free = [m for m in near if m.id not in links]
        best = next((m for m in free if m.text == text.strip()), free[-1] if free else None)
        if best:
            links[best.id] = analysis_id
    return links


def copy(
    conn: sqlite3.Connection,
    exported: list[Exported],
    ids: dict[str, int],
    links: dict[int, int],
    bot: str,
) -> None:
    """Imported messages get negative ids, so they can never collide with Telegram's own."""
    for message in exported:
        origin = None
        if message.sender == bot:
            origin = messages.CAMERA if message.media == "video" else messages.CHAT
        messages.save(
            conn,
            messages.StoredMessage(
                id=-message.id,
                sent_at=message.sent_at.isoformat(),
                author_id=ids[message.sender],
                origin=origin,
                text=message.text,
                reply_to=-message.reply_to if message.reply_to else None,
                media_kind=message.media,
                analysis_id=links.get(message.id),
            ),
        )
