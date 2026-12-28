"""Decides which new clips to fetch, and fetches them one at a time."""

import asyncio
import logging
from collections import deque
from collections.abc import Awaitable, Callable, Iterator
from typing import Protocol

from son_of_anton.eufy import Clip, NewClip, Recording

log = logging.getLogger(__name__)

MAX_WAITING = 32
REMEMBERED = 256
READY_DEADLINE = 90.0


class ClipSource(Protocol):
    async def recordings(self, day: str) -> list[Recording]: ...
    async def download(self, day: str, record_id: int) -> Clip: ...


def ready_delays(deadline: float = READY_DEADLINE) -> Iterator[float]:
    """Waits of 1, 2, 4, 8, 8, ... seconds, stopping once the deadline is spent."""
    waited, delay = 0.0, 1.0
    while waited < deadline:
        yield delay
        waited += delay
        delay = min(delay * 2, 8.0)


class Intake:
    def __init__(
        self,
        source: ClipSource,
        is_paused: Callable[[], bool],
        on_clip: Callable[[Clip], Awaitable[None]],
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._source = source
        self._is_paused = is_paused
        self._on_clip = on_clip
        self._sleep = sleep
        self._queue: asyncio.Queue[NewClip] = asyncio.Queue(MAX_WAITING)
        self._seen: deque[int] = deque(maxlen=REMEMBERED)

    def offer(self, clip: NewClip) -> bool:
        """Queue a clip unless it is a repeat, analysis is paused, or the queue is full."""
        if clip.record_id in self._seen:
            return False
        self._seen.append(clip.record_id)
        if self._is_paused():
            log.info("paused, skipping %s", clip.record_id)
            return False
        if self._queue.full():
            log.warning("queue full, dropping %s", clip.record_id)
            return False
        self._queue.put_nowait(clip)
        return True

    async def run(self) -> None:
        """The single worker: one download in flight at any time."""
        while True:
            new = await self._queue.get()
            try:
                clip = await self._fetch(new)
                if clip:
                    await self._on_clip(clip)
            except Exception:
                log.exception("failed on %s", new.record_id)
            finally:
                self._queue.task_done()

    async def join(self) -> None:
        await self._queue.join()

    async def _fetch(self, new: NewClip) -> Clip | None:
        """The push arrives while the camera is still recording, so wait for it to finish."""
        for delay in ready_delays():
            await self._sleep(delay)
            rows = await self._source.recordings(new.day)
            row = next((r for r in rows if r.record_id == new.record_id), None)
            if row and row.finished:
                return await self._source.download(new.day, new.record_id)
            log.info("not ready %s: %s", new.record_id, row)
        log.warning("gave up waiting for %s", new.record_id)
        return None
