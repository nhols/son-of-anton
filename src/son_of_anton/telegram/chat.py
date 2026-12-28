"""Sends into the group and records what was sent, since Telegram never echoes a bot's own posts."""

import mimetypes
import sqlite3
from pathlib import Path

from telegram import Bot, ReplyParameters

from son_of_anton.storage import reactions
from son_of_anton.telegram.media import Media
from son_of_anton.telegram.recorder import record_message, remember

SLOW = 60  # seconds allowed for an upload


class Chat:
    def __init__(self, bot: Bot, chat_id: int, conn: sqlite3.Connection) -> None:
        self._bot = bot
        self._chat_id = chat_id
        self._conn = conn

    async def send_message(
        self,
        text: str,
        *,
        origin: str,
        reply_to: int | None = None,
        schedule_id: int | None = None,
    ) -> int:
        sent = await self._bot.send_message(self._chat_id, text, reply_parameters=_reply(reply_to))
        record_message(self._conn, sent, origin=origin, schedule_id=schedule_id)
        return sent.message_id

    async def send_media(
        self,
        media: Media,
        caption: str | None,
        *,
        origin: str,
        reply_to: int | None = None,
        schedule_id: int | None = None,
    ) -> int:
        """Posts by file id when Telegram already holds the file, else uploads the bytes."""
        senders = {"photo": self._bot.send_photo, "video": self._bot.send_video}
        send = senders.get(media.kind, self._bot.send_document)
        extension = mimetypes.guess_extension(media.media_type) or ""
        sent = await send(
            self._chat_id,
            media.file_id or media.data,
            caption=caption,
            filename=f"{media.kind}{extension}",
            reply_parameters=_reply(reply_to),
            read_timeout=SLOW,
            write_timeout=SLOW,
        )
        record_message(
            self._conn, sent, origin=origin, analysis_id=media.analysis_id, schedule_id=schedule_id
        )
        return sent.message_id

    async def send_video(
        self, video: Path, caption: str, *, origin: str, analysis_id: int | None = None
    ) -> None:
        with video.open("rb") as file:
            sent = await self._bot.send_video(
                self._chat_id, file, caption=caption, read_timeout=SLOW, write_timeout=SLOW
            )
        record_message(self._conn, sent, origin=origin, analysis_id=analysis_id)

    async def react(self, message_id: int, emoji: str) -> None:
        """Sets the bot's one reaction on a message, replacing any earlier one."""
        await self._bot.set_message_reaction(self._chat_id, message_id, emoji)
        me = await self._bot.get_me()
        remember(self._conn, me)
        reactions.replace(self._conn, message_id, me.id, [emoji])

    async def download(self, file_id: str) -> bytes:
        file = await self._bot.get_file(file_id)
        return bytes(await file.download_as_bytearray())


def _reply(message_id: int | None) -> ReplyParameters | None:
    return ReplyParameters(message_id) if message_id else None
