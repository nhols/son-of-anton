"""A photo, video or other file on its way into or out of the group."""

from dataclasses import dataclass

DEFAULT_TYPES = {"photo": "image/jpeg", "video": "video/mp4", "voice": "audio/ogg"}


@dataclass(frozen=True)
class Media:
    kind: str  # photo | video | voice | audio | document | ...
    media_type: str
    data: bytes
    file_id: str | None = None  # set when Telegram already holds the file
    analysis_id: int | None = None
