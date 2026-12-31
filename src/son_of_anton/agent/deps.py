"""What every tool can reach during one run."""

import sqlite3
from dataclasses import dataclass, field

from pydantic_ai import ModelRetry

from son_of_anton.eufy import Bridge
from son_of_anton.justpark import Bookings
from son_of_anton.storage import cameras, messages
from son_of_anton.telegram import Chat, Media


@dataclass
class Deps:
    conn: sqlite3.Connection
    chat: Chat
    bridge: Bridge
    bookings: Bookings | None = None
    origin: str = messages.CHAT
    schedule_id: int | None = None  # set when a scheduled job started the run
    media: dict[str, Media] = field(default_factory=dict)

    def keep(self, media: Media) -> str:
        """Hold viewed media for the rest of the run, under a handle the agent can send by."""
        handle = f"m{len(self.media) + 1}"
        self.media[handle] = media
        return handle

    def camera(self, name: str) -> str:
        """A camera's serial number from its name."""
        known = cameras.by_name(self.conn)
        if name not in known:
            raise ModelRetry(f"Unknown camera {name!r}. Cameras: {', '.join(known) or 'none'}.")
        return known[name]
