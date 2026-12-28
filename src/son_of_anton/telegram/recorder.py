"""Writes what Telegram tells us into storage: messages, edits and reactions."""

import sqlite3

from telegram import Message, MessageReactionUpdated, ReactionType, Update, User

from son_of_anton.storage import members, messages, reactions

MEDIA_KINDS = ("photo", "video", "voice", "audio", "document", "animation", "video_note", "sticker")


def record(conn: sqlite3.Connection, update: Update) -> tuple[str, int] | None:
    """Stores the update and says what happened to which message, for the chat agent."""
    if update.message and _is_service(update.message):
        return None  # someone joined, the group was upgraded, and so on: nothing anyone said
    if update.message:
        record_message(conn, update.message)
        return "New message", update.message.message_id
    if update.edited_message:
        record_message(conn, update.edited_message)
        return "Edited message", update.edited_message.message_id
    if update.message_reaction:
        record_reaction(conn, update.message_reaction)
        return "Reactions changed", update.message_reaction.message_id
    return None


def record_message(
    conn: sqlite3.Connection,
    message: Message,
    *,
    origin: str | None = None,
    analysis_id: int | None = None,
    schedule_id: int | None = None,
) -> None:
    """Store a message someone sent, or one of ours, tagged with what produced it."""
    if not message.from_user:
        return
    remember(conn, message.from_user)
    kind = next((kind for kind in MEDIA_KINDS if getattr(message, kind, None)), None)
    media = message.photo[-1] if kind == "photo" else getattr(message, kind or "", None)
    messages.save(
        conn,
        messages.StoredMessage(
            id=message.message_id,
            sent_at=message.date.isoformat(),
            author_id=message.from_user.id,
            origin=origin,
            text=message.text or message.caption,
            reply_to=message.reply_to_message.message_id if message.reply_to_message else None,
            media_kind=kind,
            file_id=getattr(media, "file_id", None),
            # Telegram may not keep these when the file is downloaded later, so save them now.
            file_name=getattr(media, "file_name", None),
            mime_type=getattr(media, "mime_type", None),
            analysis_id=analysis_id,
            schedule_id=schedule_id,
            edited_at=message.edit_date.isoformat() if message.edit_date else None,
        ),
    )


def record_reaction(conn: sqlite3.Connection, reaction: MessageReactionUpdated) -> None:
    if not reaction.user:
        return
    remember(conn, reaction.user)
    emojis = [_emoji(kind) for kind in reaction.new_reaction]
    reactions.replace(conn, reaction.message_id, reaction.user.id, emojis)


def _is_service(message: Message) -> bool:
    return not (message.text or message.caption or message.effective_attachment)


def remember(conn: sqlite3.Connection, user: User) -> None:
    members.remember(conn, user.id, user.full_name, user.username, user.is_bot)


def _emoji(kind: ReactionType) -> str:
    return getattr(kind, "emoji", None) or f"custom:{getattr(kind, 'custom_emoji_id', kind.type)}"
