"""One clip, start to finish: analyse it, save the result, decide whether to tell anyone."""

import logging
import sqlite3
from dataclasses import dataclass

from pydantic_ai.models import Model

from son_of_anton.eufy import Clip
from son_of_anton.justpark import Bookings, Feed
from son_of_anton.pipeline import analysis, notify
from son_of_anton.pipeline.analysis import parking, scene
from son_of_anton.pipeline.notify import agent as notifier
from son_of_anton.storage import analyses, prompts, zones

log = logging.getLogger(__name__)


@dataclass
class Pipeline:
    conn: sqlite3.Connection
    model: Model | str
    sender: notify.Sender | None = None
    bookings: Bookings | None = None
    feed: Feed | None = None

    def _prompt(self, name: str, default: str) -> str:
        return prompts.get(self.conn, name, default)

    async def process(self, clip: Clip) -> analysis.Analysis:
        result = await analysis.analyse(
            clip.path,
            zones.for_camera(self.conn, clip.device_sn),
            started_at=clip.started_at,
            model=self.model,
            scene_prompt=self._prompt(scene.PROMPT_NAME, scene.DEFAULT_PROMPT),
            parking_prompt=self._prompt(parking.PROMPT_NAME, parking.DEFAULT_PROMPT),
        )
        analysis_id = analyses.save(self.conn, clip, result)
        decision = await notify.decide(
            result,
            notifier.Deps(clip.path, analysis_id, self.conn, self.sender),
            started_at=clip.started_at,
            model=self.model,
            prompt=self._prompt(notifier.PROMPT_NAME, notifier.DEFAULT_PROMPT),
            bookings=await self.bookings.describe(clip.started_at) if self.bookings else None,
        )
        log.info("clip %s: %s", clip.record_id, decision)
        if isinstance(decision, notify.NoNotification):
            analyses.not_alerted(self.conn, analysis_id, decision.explanation)
        if self.feed and result.parking:
            await self.feed.publish(self.conn, clip.started_at)
        return result
