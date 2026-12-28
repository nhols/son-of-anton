"""Finds each old clip in the HomeBase's history, to recover its recording id and true time."""

import json
import re
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from son_of_anton.eufy import Bridge, Recording

from .times import wall_clock

STAMP = re.compile(r"(\d{14})\.\w+$")


def stamp(path: str) -> str | None:
    """The YYYYMMDDHHMMSS a clip's file is named after, in both the old app and the HomeBase."""
    found = STAMP.search(path)
    return found.group(1) if found else None


def started_at(recording: Recording) -> datetime:
    start = datetime.strptime(recording.start, "%Y-%m-%d %H:%M:%S")
    if not recording.time_zone:
        return wall_clock(start)
    return datetime.strptime(f"{recording.start} {recording.time_zone}", "%Y-%m-%d %H:%M:%S %z")


async def by_stamp(
    bridge: Bridge, days: Iterable[str], device_sn: str, cache: Path
) -> dict[str, Recording]:
    """Every recording from one camera on the given days, keyed by its file stamp."""
    cache.mkdir(parents=True, exist_ok=True)
    today = f"{datetime.now():%Y%m%d}"
    found: dict[str, Recording] = {}
    for day in sorted(set(days)):
        file = cache / f"{day}.json"
        if file.exists():
            rows = [Recording.model_validate(row) for row in json.loads(file.read_text())]
        else:
            rows = await bridge.recordings(day)
            if day < today:  # a finished day's list will not change
                file.write_text(json.dumps([row.model_dump(by_alias=True) for row in rows]))
        for row in rows:
            key = stamp(row.path)
            if key and row.device_sn == device_sn:
                found[key] = row
    return found
