"""Tools that post into the group. Nothing reaches the chat any other way."""

from collections.abc import Generator
from contextlib import contextmanager

from pydantic_ai import ModelRetry, RunContext
from telegram.constants import ReactionEmoji
from telegram.error import BadRequest

from son_of_anton.agent.deps import Deps

REACTIONS = " ".join(ReactionEmoji)


@contextmanager
def refusals() -> Generator[None]:
    """A request Telegram rejects goes back to the agent to correct; it does not end the run."""
    try:
        yield
    except BadRequest as error:
        raise ModelRetry(f"Telegram refused: {error.message}") from error


async def send_message(ctx: RunContext[Deps], text: str, reply_to: int | None = None) -> str:
    """Post a text message to the group, optionally as a reply to a message id.

    This does not end your turn: you can send a progress note, keep working, and send again.
    """
    with refusals():
        sent = await ctx.deps.chat.send_message(
            text, origin=ctx.deps.origin, reply_to=reply_to, schedule_id=ctx.deps.schedule_id
        )
    return f"Sent as message {sent}."


async def react(ctx: RunContext[Deps], message_id: int, emoji: str) -> str:
    if emoji not in set(ReactionEmoji):
        raise ModelRetry(f"{emoji} is not a Telegram reaction. Use one of: {REACTIONS}")
    with refusals():
        await ctx.deps.chat.react(message_id, emoji)
    return f"Reacted {emoji} to message {message_id}."


async def send_media(
    ctx: RunContext[Deps], handle: str, caption: str | None = None, reply_to: int | None = None
) -> str:
    """Post a photo or video you have already viewed this turn, by the handle its view tool gave."""
    media = ctx.deps.media.get(handle)
    if not media:
        raise ModelRetry(f"No media with handle {handle!r}. View it first to get a handle.")
    sent = await ctx.deps.chat.send_media(
        media, caption, origin=ctx.deps.origin, reply_to=reply_to, schedule_id=ctx.deps.schedule_id
    )
    return f"Sent {media.kind} as message {sent}."


# Telegram accepts only these, so the agent is told them up front instead of finding out by refusal.
react.__doc__ = f"""Put one emoji reaction on a message, replacing any reaction you had on it.

The only emoji allowed are: {REACTIONS}
"""

TOOLS = [send_message, react, send_media]
