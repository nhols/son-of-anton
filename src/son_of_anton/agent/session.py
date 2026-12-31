"""Runs the chat agent: one run at a time, with anything new fed into the run in progress."""

import asyncio
import json
import logging
import sqlite3
from dataclasses import dataclass, field

from pydantic_ai import UserError
from pydantic_ai.models import Model
from pydantic_ai.run import AgentRun
from pydantic_ai.usage import UsageLimits

from son_of_anton.agent import chat
from son_of_anton.agent.deps import Deps
from son_of_anton.eufy import Bridge
from son_of_anton.justpark import Bookings
from son_of_anton.storage import messages
from son_of_anton.storage.schedules import Schedule
from son_of_anton.telegram import Chat

log = logging.getLogger(__name__)

LIMITS = UsageLimits(request_limit=20)


@dataclass
class Session:
    conn: sqlite3.Connection
    chat: Chat
    bridge: Bridge
    model: Model | str
    bookings: Bookings | None = None
    _run: AgentRun[Deps, str] | None = None
    _waiting: list[str] = field(default_factory=list)
    _jobs: list[Schedule] = field(default_factory=list)
    _task: asyncio.Task[None] | None = None

    def notify(self, what: str, message_id: int) -> None:
        """Tell the agent something happened in the group. Returns at once."""
        shown = json.dumps(messages.shown(self.conn, message_id), ensure_ascii=False)
        news = f"{what}:\n{shown}"
        if self._run:
            try:
                self._run.enqueue(news)
                return
            except UserError:  # that run has just ended: start another below
                pass
        self._waiting.append(news)
        self._start()

    def run_job(self, job: Schedule) -> None:
        """Queue a scheduled job. It gets a run to itself, after anything already under way."""
        self._jobs.append(job)
        self._start()

    def _start(self) -> None:
        if not self._task or self._task.done():
            self._task = asyncio.create_task(self._work())

    async def idle(self) -> None:
        """Wait for the agent to finish what it is doing."""
        if self._task:
            await self._task

    async def _work(self) -> None:
        while self._waiting or self._jobs:
            try:
                if self._waiting:
                    news, self._waiting = self._waiting, []
                    await self._once(news, self._deps())
                else:
                    job = self._jobs.pop(0)
                    brief = (
                        f"The scheduled job {job.name!r} is due now. Carry it out:\n{job.prompt}"
                    )
                    deps = self._deps(messages.SCHEDULE, job.id)
                    await self._once([brief], deps)
            except Exception:
                log.exception("chat agent run failed")

    def _deps(self, origin: str = messages.CHAT, schedule_id: int | None = None) -> Deps:
        return Deps(self.conn, self.chat, self.bridge, self.bookings, origin, schedule_id)

    async def _once(self, news: list[str], deps: Deps) -> None:
        async with chat.agent.iter(
            chat.opening(self.conn, news),
            deps=deps,
            model=self.model,
            instructions=chat.instructions(self.conn),
            usage_limits=LIMITS,
        ) as run:
            # Only a conversation takes in new messages mid-run; a job's posts stay the job's.
            self._run = run if deps.origin == messages.CHAT else None
            try:
                async for _ in run:
                    pass
            finally:
                self._run = None
