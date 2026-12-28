"""Tools that change how the system behaves."""

from datetime import timedelta

from pydantic_ai import RunContext

from son_of_anton import clock
from son_of_anton.agent.deps import Deps
from son_of_anton.storage import settings


async def pause_analysis(
    ctx: RunContext[Deps], minutes: int | None = None, reason: str | None = None
) -> str:
    """Stop analysing new clips. Clips recorded while paused are never analysed.

    Give `minutes` for a pause that ends by itself; leave it out to pause until resumed.
    """
    until = clock.now() + timedelta(minutes=minutes) if minutes else None
    settings.set_video_paused(ctx.deps.conn, True, until=until, reason=reason)
    return f"Video analysis is paused until {clock.short(until) if until else 'resumed'}."


async def resume_analysis(ctx: RunContext[Deps]) -> str:
    """Start analysing new clips again."""
    settings.set_video_paused(ctx.deps.conn, False)
    return "Video analysis is running."


TOOLS = [pause_analysis, resume_analysis]
