"""Reads a Telegram chat export (the HTML kind) into plain messages."""

import html
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .times import wall_clock

MESSAGE = re.compile(r'(?=<div class="message default)')
ID = re.compile(r'id="message(\d+)"')
DATE = re.compile(r'date details" title="(\d+ \w+ \d+, \d\d:\d\d:\d\d)')
SENDER = re.compile(r'<div class="from_name">\s*(.*?)\s*</div>', re.S)
TEXT = re.compile(r'<div class="text">\s*(.*?)\s*</div>', re.S)
REPLY = re.compile(r"GoToMessage\((\d+)\)")
MEDIA = re.compile(r"\bmedia_(video|photo|voice_message|audio_file|file)\b")
KINDS = {"voice_message": "voice", "audio_file": "audio", "file": "document"}


@dataclass(frozen=True)
class Exported:
    id: int  # the exporting person's own number for the message, not the bot's
    sent_at: datetime
    sender: str
    text: str | None
    reply_to: int | None
    media: str | None


def _plain(markup: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", markup))).strip()


def _pages(folder: Path) -> list[Path]:
    """messages.html, messages2.html, ... in order."""
    return sorted(folder.glob("messages*.html"), key=lambda p: int(p.stem[8:] or 1))


def read(folder: Path) -> list[Exported]:
    found: list[Exported] = []
    sender = ""
    for page in _pages(folder):
        for block in MESSAGE.split(page.read_text(encoding="utf-8"))[1:]:
            block = block.split('<div class="message service')[0]
            named = SENDER.search(block)
            sender = _plain(named.group(1)) if named else sender  # a follow-on bubble has no name
            number, sent = ID.search(block), DATE.search(block)
            text, reply, media = TEXT.search(block), REPLY.search(block), MEDIA.search(block)
            if not number or not sent:
                continue
            local = wall_clock(datetime.strptime(sent.group(1), "%d %B %Y, %H:%M:%S"))
            found.append(
                Exported(
                    id=int(number.group(1)),
                    sent_at=local.astimezone(UTC),
                    sender=sender,
                    text=_plain(text.group(1)) or None if text else None,
                    reply_to=int(reply.group(1)) if reply else None,
                    media=KINDS.get(media.group(1), media.group(1)) if media else None,
                )
            )
    return found
