"""The notifier: reads the analysis as text and decides whether to send the clip."""

import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel
from pydantic_ai import Agent, RunContext
from pydantic_ai.models import Model

from son_of_anton.pipeline.analysis.models import Analysis
from son_of_anton.storage import memories, messages

log = logging.getLogger(__name__)

PROMPT_NAME = "notifier"
RECENT_ALERTS = 10
DEFAULT_PROMPT = """
You decide whether a security-camera video warrants notifying the user.

Base your decision only on the analysis and context supplied. Do not invent facts.

If the clip contains a relevant event, send a short, clear caption with the video.

If nothing meaningful happened, the activity is routine, or the evidence is too weak to justify
bothering the user, choose `NoNotification` and briefly explain why.
"""


class Sender(Protocol):
    async def send_video(
        self, video: Path, caption: str, *, origin: str, analysis_id: int | None = None
    ) -> None: ...


@dataclass
class Deps:
    video: Path
    analysis_id: int
    conn: sqlite3.Connection
    sender: Sender | None


class NoNotification(BaseModel):
    """Use this when no message should be sent to the user."""

    explanation: str


async def send_notification(ctx: RunContext[Deps], caption: str) -> str:
    """Send the video to the user with a short, factual caption."""
    if ctx.deps.sender:
        await ctx.deps.sender.send_video(
            ctx.deps.video, caption, origin=messages.CAMERA, analysis_id=ctx.deps.analysis_id
        )
    else:
        log.info("Telegram is not configured; would have sent: %s", caption)
    return caption


agent = Agent[Deps, str | NoNotification](
    deps_type=Deps, output_type=[send_notification, NoNotification], name="notifier"
)


@agent.instructions
async def recent_alerts(ctx: RunContext[Deps]) -> str | None:
    """What was last sent, so parking is only mentioned when it changes and wording varies."""
    recent = messages.recent(ctx.deps.conn, RECENT_ALERTS, origin=messages.CAMERA)
    if not recent:
        return None
    lines = [f"- {alert['at']}: {alert['text']}" for alert in recent]
    return "Most recent notifications sent to the user:\n" + "\n".join(lines)


@agent.instructions
async def kept_in_mind(ctx: RunContext[Deps]) -> str | None:
    return memories.described(ctx.deps.conn)


async def decide(
    analysis: Analysis,
    deps: Deps,
    *,
    started_at: datetime,
    model: Model | str,
    prompt: str = DEFAULT_PROMPT,
    bookings: str | None = None,
) -> str | NoNotification:
    now = datetime.now(started_at.tzinfo)
    instructions = f"The current time is {now}, the video was recorded at {started_at}\n\n{prompt}"
    if bookings:
        instructions += f"\n\n{bookings}"
    result = await agent.run(
        analysis.model_dump_json(indent=2), deps=deps, model=model, instructions=instructions
    )
    return result.output
