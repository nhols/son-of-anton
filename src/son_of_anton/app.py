"""Wires the pieces together: bridge events in, analysed clips out."""

import asyncio
import logging
import sqlite3
from contextlib import AsyncExitStack

import logfire
from telegram.ext import Application

from son_of_anton import clock, models, r2, scheduler, storage
from son_of_anton.agent import Session
from son_of_anton.config import Settings
from son_of_anton.eufy import Bridge, Clip, parse
from son_of_anton.justpark import Bookings, Feed
from son_of_anton.pipeline.intake import Intake
from son_of_anton.pipeline.run import Pipeline
from son_of_anton.storage import cameras, pushes
from son_of_anton.storage import settings as switches
from son_of_anton.storage.backup import Backup
from son_of_anton.telegram import Chat
from son_of_anton.telegram import listen as listen_to_chat

log = logging.getLogger(__name__)


async def listen(bridge: Bridge, intake: Intake, conn: sqlite3.Connection) -> None:
    async for event in bridge.events():
        pushes.save(conn, event)
        new = parse(event)
        if new and cameras.watched(conn, new.device_sn) and intake.offer(new):
            log.info("queued %s from %s", new.record_id, new.device_sn)


async def run(settings: Settings) -> None:
    conn = storage.connect(settings.db_path)
    clock.load(conn)
    async with AsyncExitStack() as stack, asyncio.TaskGroup() as tasks:
        bridge = await stack.enter_async_context(Bridge(settings.bridge_url))
        bookings = None
        if settings.bookings_bucket:
            bookings = Bookings.from_s3(settings.bookings_bucket, settings.bookings_key)
        chat = session = None
        account = (settings.r2_endpoint, settings.r2_key_id, settings.r2_secret)
        if settings.telegram_token and settings.telegram_chat_id:
            group = int(settings.telegram_chat_id)
            telegram = Application.builder().token(settings.telegram_token).build()
            await stack.enter_async_context(telegram)
            chat = Chat(telegram.bot, group, conn)
            session = Session(conn, chat, bridge, models.build(settings.chat_model), bookings)
            tasks.create_task(listen_to_chat(telegram, group, conn, session.notify))
        feed = None
        if settings.feed_enabled:
            where = (settings.feed_bucket, settings.feed_prefix)
            feed = Feed(r2.store(*account, *where, content_type="application/json"))
        log.info("parking feed %s", "on" if feed else "off")
        pipeline = Pipeline(conn, models.build(settings.model), chat, bookings, feed)

        async def on_clip(clip: Clip) -> None:
            try:
                with logfire.span(
                    "clip {record_id}", record_id=clip.record_id, camera=clip.device_sn
                ):
                    await pipeline.process(clip)
            finally:
                clip.path.unlink(missing_ok=True)

        backup = None
        if settings.backup_enabled:
            target = (settings.feed_bucket, "backups")
            backup = Backup(r2.store(*account, *target, content_type="application/vnd.sqlite3"))
        log.info("database backup %s", "on" if backup else "off")
        tasks.create_task(scheduler.run(conn, session.run_job if session else None, backup))

        intake = Intake(bridge, lambda: switches.video_paused(conn), on_clip)
        tasks.create_task(intake.run())
        tasks.create_task(listen(bridge, intake, conn))
