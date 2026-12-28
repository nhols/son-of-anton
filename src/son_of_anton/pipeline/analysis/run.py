"""Runs both analysis agents over one clip."""

import asyncio
import tempfile
from datetime import datetime
from pathlib import Path

from pydantic_ai.models import Model

from son_of_anton.pipeline.analysis import parking, scene
from son_of_anton.pipeline.analysis.models import Analysis
from son_of_anton.video import Zone
from son_of_anton.video.frames import outlined_snapshots, reference_frame


async def analyse(
    video: Path,
    zones: list[Zone],
    *,
    started_at: datetime,
    model: Model | str,
    scene_prompt: str = scene.DEFAULT_PROMPT,
    parking_prompt: str = parking.DEFAULT_PROMPT,
) -> Analysis:
    """Parking first, on outlined stills; its verdict is then handed to the scene agent as fact."""
    spot = next((zone for zone in zones if zone.parking_spot), None)
    with tempfile.TemporaryDirectory(prefix="argus-frames-") as directory:
        frames = Path(directory)
        assessment = None
        if spot:
            snapshots = await asyncio.to_thread(outlined_snapshots, video, spot, frames)
            assessment = await parking.assess(snapshots, model=model, prompt=parking_prompt)
        reference = (
            await asyncio.to_thread(reference_frame, video, zones, frames) if zones else None
        )
        described = await scene.describe_scene(
            video,
            reference,
            zones,
            assessment,
            started_at=started_at,
            model=model,
            prompt=scene_prompt,
        )
    return Analysis(**described.model_dump(), parking=assessment)
