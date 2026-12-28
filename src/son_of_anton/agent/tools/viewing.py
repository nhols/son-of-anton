"""Tools that show the agent a photo or video, and keep it so the same item can be sent."""

from pydantic_ai import BinaryContent, ModelRetry, RunContext, ToolReturn

from son_of_anton.agent.deps import Deps
from son_of_anton.storage import analyses, messages
from son_of_anton.telegram import Media
from son_of_anton.telegram.media import DEFAULT_TYPES


def _show(ctx: RunContext[Deps], media: Media, what: str) -> ToolReturn:
    handle = ctx.deps.keep(media)
    return ToolReturn(
        return_value=f"{what} follows. To post it, call send_media with handle {handle}.",
        # Sent as ordinary user content: not every model reads video inside a tool result.
        content=[BinaryContent(media.data, media_type=media.media_type)],
    )


async def view_clip(ctx: RunContext[Deps], analysis_id: int) -> ToolReturn:
    """Watch the video behind an analysis. Read the analysis with get_analyses first: it is free."""
    found = analyses.search(ctx.deps.conn, analysis_id=analysis_id)
    if not found:
        raise ModelRetry(f"No analysis {analysis_id}.")
    file_id = messages.file_for_analysis(ctx.deps.conn, analysis_id)
    if file_id:
        data = await ctx.deps.chat.download(file_id)
    elif found[0]["record_id"] is None:
        raise ModelRetry(f"The clip for analysis {analysis_id} is no longer available.")
    else:  # Telegram has no copy we can reach, so fetch the recording from the HomeBase again
        day = found[0]["at"][:10].replace("-", "")
        clip = await ctx.deps.bridge.download(day, found[0]["record_id"])
        data = clip.path.read_bytes()
        clip.path.unlink(missing_ok=True)
    media = Media("video", "video/mp4", data, file_id=file_id, analysis_id=analysis_id)
    return _show(ctx, media, f"The clip for analysis {analysis_id}")


async def view_snapshot(ctx: RunContext[Deps], camera: str) -> ToolReturn:
    """Take a live still from a camera, by name. Wakes the camera and takes about 8 seconds."""
    data = await ctx.deps.bridge.snapshot(ctx.deps.camera(camera))
    return _show(ctx, Media("photo", "image/jpeg", data), f"A live snapshot from {camera}")


async def view_media(ctx: RunContext[Deps], message_id: int) -> ToolReturn:
    """Look at the photo, video or other file attached to a message in the group."""
    found = messages.media(ctx.deps.conn, message_id)
    if not found:
        raise ModelRetry(f"Message {message_id} has no media.")
    kind, file_id, mime_type = found
    data = await ctx.deps.chat.download(file_id)
    media_type = mime_type or DEFAULT_TYPES.get(kind, "application/octet-stream")
    return _show(ctx, Media(kind, media_type, data, file_id), f"The {kind} on message {message_id}")


TOOLS = [view_clip, view_snapshot, view_media]
