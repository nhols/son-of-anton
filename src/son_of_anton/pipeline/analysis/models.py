"""What the analysis agents return."""

from typing import Literal

from pydantic import BaseModel, Field

ParkingStatus = Literal["occupied", "vacant", "car entering", "car leaving", "unknown"]


class ParkingAssessment(BaseModel):
    status: ParkingStatus
    plate: str | None
    vehicle_description: str | None = Field(
        default=None,
        description=(
            "A confidence-calibrated description of the relevant vehicle's apparent type, "
            "make, model, and colour when the imagery is not IR; null when no vehicle is "
            "relevant or visible."
        ),
    )


class SceneAnalysis(BaseModel):
    ir_mode: bool
    events_description: str


class Analysis(SceneAnalysis):
    parking: ParkingAssessment | None = None
