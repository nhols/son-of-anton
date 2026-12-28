"""The scene describer: watches the whole clip and says what happened."""

from datetime import datetime
from pathlib import Path

from google.genai.types import MediaResolution
from pydantic_ai import Agent, BinaryContent
from pydantic_ai.models import Model
from pydantic_ai.models.google import GoogleModelSettings

from son_of_anton.pipeline.analysis.models import ParkingAssessment, SceneAnalysis
from son_of_anton.video.zones import Zone, describe

PROMPT_NAME = "scene"
DEFAULT_PROMPT = """
You analyse short security-camera videos.

Describe the important visible activity: people, animals, vehicles, weather, and anything near the
property. Report only what is visible, and prefer conservative wording when visibility is poor.
"""
PARKING_NOTE = """
An authoritative parking-spot assessment follows. Include it accurately in the event description
without reassessing the spot or the number plate yourself.
"""
SETTINGS = GoogleModelSettings(google_video_resolution=MediaResolution.MEDIA_RESOLUTION_MEDIUM)

agent = Agent(output_type=SceneAnalysis, name="scene")


async def describe_scene(
    video: Path,
    reference_frame: Path | None,
    zones: list[Zone],
    parking: ParkingAssessment | None,
    *,
    started_at: datetime,
    model: Model | str,
    prompt: str = DEFAULT_PROMPT,
) -> SceneAnalysis:
    instructions = [prompt, f"The video was recorded at {started_at}."]
    if parking:
        instructions.append(PARKING_NOTE + parking.model_dump_json(indent=2))
    content: list[str | BinaryContent] = [
        "Analyse this video.",
        BinaryContent(video.read_bytes(), media_type="video/mp4", vendor_metadata={"fps": 5.0}),
    ]
    if reference_frame:
        content.append(f"A reference frame follows. Its outlined zones are:\n{describe(zones)}")
        content.append(BinaryContent(reference_frame.read_bytes(), media_type="image/jpeg"))
    result = await agent.run(
        content, model=model, instructions="\n\n".join(instructions), model_settings=SETTINGS
    )
    return result.output
