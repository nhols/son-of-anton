"""Tools that read history: the chat, past analyses and the HomeBase's recordings."""

from typing import Any, Literal

from pydantic_ai import RunContext

from son_of_anton.agent.deps import Deps
from son_of_anton.storage import analyses, cameras, messages


async def get_messages(
    ctx: RunContext[Deps],
    text: str | None = None,
    author: str | None = None,
    since: str | None = None,
    until: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Search the group's message history, beyond the recent messages you were given.

    `since` and `until` are ISO timestamps such as 2026-12-28T09:00.
    """
    return messages.search(
        ctx.deps.conn, text=text, author=author, since=since, until=until, limit=limit
    )


async def get_analyses(
    ctx: RunContext[Deps],
    analysis_id: int | None = None,
    since: str | None = None,
    until: str | None = None,
    camera: str | None = None,
    parking_status: Literal["occupied", "vacant", "car entering", "car leaving", "unknown"]
    | None = None,
    text: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Read what the video pipeline wrote about past clips: one by id, or a search.

    `since` and `until` are ISO timestamps. `text` matches words in the description or plate.
    `no_alert_reason` is why the notifier sent nothing about a clip; it is empty for a clip that
    was alerted, and for older clips.
    """
    return analyses.search(
        ctx.deps.conn,
        analysis_id=analysis_id,
        since=since,
        until=until,
        camera=camera,
        parking_status=parking_status,
        text=text,
        limit=limit,
    )


async def list_recordings(
    ctx: RunContext[Deps], day: str, camera: str | None = None
) -> list[dict[str, Any]]:
    """List what the HomeBase recorded on a day (YYYY-MM-DD), whether or not it was analysed."""
    names = {serial: name for name, serial in cameras.by_name(ctx.deps.conn).items()}
    wanted = {ctx.deps.camera(camera)} if camera else set(names)
    rows = await ctx.deps.bridge.recordings(day.replace("-", ""))
    return [
        {"record_id": r.record_id, "camera": names[r.device_sn], "start": r.start, "end": r.end}
        for r in rows
        if r.device_sn in wanted
    ]


TOOLS = [get_messages, get_analyses, list_recordings]
