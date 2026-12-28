"""The parking specialist: judges one marked spot from a handful of stills."""

from pathlib import Path

from pydantic_ai import Agent, BinaryContent
from pydantic_ai.models import Model

from son_of_anton.pipeline.analysis.models import ParkingAssessment

PROMPT_NAME = "parking"
DEFAULT_PROMPT = """
You are a parking-space inspection specialist. You have one job: assess the state of the single
parking spot marked by the red outline, and read the number plate of a vehicle occupying that spot
when it is legible.

The images are time-ordered snapshots from one short security-camera video. The red outline marks
the same target parking spot in every image. Ignore vehicles in neighbouring spaces, even when they
are prominent or close to the outline.

Use these rules:
- `occupied`: a vehicle occupies the marked spot at the end of the sequence.
- `vacant`: the marked spot is empty throughout and at the end of the sequence.
- `car entering`: a vehicle is visibly moving into the marked spot.
- `car leaving`: a vehicle is visibly moving out of the marked spot.
- `unknown`: the marked area is too obscured or ambiguous to decide.
- Return a number plate only for the vehicle in the marked spot and only when it is clearly
  readable.
- Do not borrow a plate from a vehicle in a neighbouring spot.
- Describe the vehicle occupying, entering, or leaving the marked spot when relevant. Include its
  apparent colour, type, make, or model only to the level supported by the images. Prefer a
  cautious description such as "a large dark SUV" over an uncertain specific make or model. Do not
  guess. Return null when there is no relevant vehicle or no useful visual detail.
- If the images use IR/night vision, do not comment on the vehicle's colour.
- If snapshots show motion, use their order to distinguish entering from leaving.
"""

agent = Agent(output_type=ParkingAssessment, name="parking")


async def assess(
    snapshots: list[Path], *, model: Model | str, prompt: str = DEFAULT_PROMPT
) -> ParkingAssessment:
    content: list[str | BinaryContent] = [
        f"Assess the marked parking spot using these {len(snapshots)} time-ordered snapshots."
    ]
    for index, path in enumerate(snapshots, start=1):
        content.append(f"Snapshot {index} of {len(snapshots)}:")
        content.append(BinaryContent(path.read_bytes(), media_type="image/jpeg"))
    result = await agent.run(content, model=model, instructions=prompt)
    return result.output
