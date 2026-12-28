"""Turns a raw Eufy push into "a new clip exists", or nothing."""

import re
from typing import Any

from pydantic import BaseModel, ConfigDict

# The HomeBase names each recording by its start time: .../20261228122645/20261228122645.zxvideo
_DAY_IN_PATH = re.compile(r"/(\d{8})\d{6}\.\w+$")


class NewClip(BaseModel):
    model_config = ConfigDict(frozen=True)

    record_id: int
    device_sn: str
    day: str


def parse(event: dict[str, Any]) -> NewClip | None:
    """Use the push's own record_id; the nested detail can describe an older recording."""
    payload = event.get("payload") or {}
    record_id = payload.get("record_id")
    device_sn = event.get("deviceSn") or payload.get("device_sn")
    day = _DAY_IN_PATH.search(payload.get("file_path") or "")
    if not (isinstance(record_id, int) and device_sn and day):
        return None
    return NewClip(record_id=record_id, device_sn=device_sn, day=day.group(1))
