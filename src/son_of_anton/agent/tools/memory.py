"""Tools for what the agent keeps in mind between conversations."""

from datetime import datetime

from pydantic_ai import ModelRetry, RunContext

from son_of_anton import clock
from son_of_anton.agent.deps import Deps
from son_of_anton.storage import memories


async def remember(ctx: RunContext[Deps], text: str, until: datetime | None = None) -> str:
    """Keep a fact or standing instruction in mind from now on.

    Everything remembered is shown to you, and to the notifier that decides on camera alerts, on
    every run, so keep each one short and self-contained. Give `until` (an ISO time, local
    unless it has an offset) for something that only holds for a while, such as builders being
    on site this week.
    """
    expires = clock.aware(until) if until else None
    if expires and expires <= clock.now():
        raise ModelRetry(f"`until` is in the past. It is now {clock.short(clock.now())}.")
    try:
        memory_id = memories.add(ctx.deps.conn, text, expires)
    except ValueError as error:
        raise ModelRetry(str(error)) from error
    return f"Remembered as [{memory_id}]" + (f" until {clock.short(expires)}." if expires else ".")


async def forget(ctx: RunContext[Deps], memory_id: int) -> str:
    """Drop something remembered, by the number shown in brackets beside it."""
    if not memories.remove(ctx.deps.conn, memory_id):
        raise ModelRetry(f"There is no memory [{memory_id}].")
    return f"Forgot [{memory_id}]."


TOOLS = [remember, forget]
