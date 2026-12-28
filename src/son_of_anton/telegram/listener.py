"""Long-polls Telegram for the group's updates, records each one and passes it on."""

import asyncio
import logging
import sqlite3
from collections.abc import Callable

from telegram import Update
from telegram.ext import Application, TypeHandler

from son_of_anton.telegram.recorder import record

log = logging.getLogger(__name__)

# Reactions are off by default and need the bot to be a group admin.
ALLOWED_UPDATES = ["message", "edited_message", "message_reaction"]


async def listen(
    application: Application,
    chat_id: int,
    conn: sqlite3.Connection,
    on_activity: Callable[[str, int], None] = lambda what, message_id: None,
) -> None:
    """Runs until cancelled. The application must already be initialised."""

    async def on_update(update: Update, _: object) -> None:
        if not update.effective_chat or update.effective_chat.id != chat_id:
            other = update.effective_chat
            kind = "reaction" if update.message_reaction else "message"
            log.warning(
                "ignoring %s from another chat: %s (%s)",
                kind,
                other.id if other else None,
                other.type if other else None,
            )
            return
        activity = record(conn, update)
        if activity:
            on_activity(*activity)

    application.add_handler(TypeHandler(Update, on_update))
    assert application.updater is not None
    await application.start()
    await application.updater.start_polling(allowed_updates=ALLOWED_UPDATES)
    try:
        await asyncio.Event().wait()
    finally:
        await application.updater.stop()
        await application.stop()
