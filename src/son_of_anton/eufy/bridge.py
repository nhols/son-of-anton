"""HTTP client for the Eufy bridge. Python only ever calls the bridge, never the reverse."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from typing import Any, Self

import httpx
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

log = logging.getLogger(__name__)


class _Wire(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)


class Recording(_Wire):
    """A row in the HomeBase's history for one day."""

    record_id: int
    device_sn: str
    start: str
    end: str
    frames: int
    write_status: int
    path: str = ""
    time_zone: str = ""

    @property
    def finished(self) -> bool:
        return self.write_status == 1 and self.frames > 0 and self.end > self.start


class Clip(_Wire):
    """A recording the bridge has written to disk as an MP4."""

    path: Path
    record_id: int
    device_sn: str
    start: str
    time_zone: str = "+0000"
    frames: int
    missing_frames: int
    duration_ms: int

    @property
    def started_at(self) -> datetime:
        return datetime.strptime(f"{self.start} {self.time_zone}", "%Y-%m-%d %H:%M:%S %z")


class Bridge:
    def __init__(self, base_url: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._http = httpx.AsyncClient(base_url=base_url, timeout=120, transport=transport)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._http.aclose()

    async def recordings(self, day: str) -> list[Recording]:
        response = await self._http.get("/recordings", params={"day": day})
        response.raise_for_status()
        return [Recording.model_validate(row) for row in response.json()]

    async def download(self, day: str, record_id: int) -> Clip:
        response = await self._http.post("/download", json={"day": day, "recordId": record_id})
        response.raise_for_status()
        return Clip.model_validate(response.json())

    async def snapshot(self, device_sn: str) -> bytes:
        """A fresh JPEG. Wakes the camera, so it takes several seconds."""
        response = await self._http.get("/snapshot", params={"sn": device_sn})
        response.raise_for_status()
        return response.content

    async def events_once(self) -> AsyncIterator[dict[str, Any]]:
        """One connection to /events: yields each push until the bridge closes it."""
        # The bridge sends a blank heartbeat every 15 s, so 45 s of silence means the line is dead.
        timeout = httpx.Timeout(10, read=45)
        async with self._http.stream("GET", "/events", timeout=timeout) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.strip():
                    yield json.loads(line)

    async def events(self, retry_seconds: float = 5) -> AsyncIterator[dict[str, Any]]:
        """Every push, forever: reconnects whenever the line drops."""
        while True:
            try:
                async for event in self.events_once():
                    yield event
            except httpx.HTTPError as error:
                log.warning("bridge events dropped: %r", error)
            await asyncio.sleep(retry_seconds)
