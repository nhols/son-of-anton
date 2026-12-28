"""A labelled area of a camera's frame."""

from pydantic import BaseModel


class Zone(BaseModel):
    label: str
    color: str = "red"
    polygon: list[tuple[float, float]]  # each point 0..1 of the frame
    parking_spot: bool = False

    def points(self, width: int, height: int) -> list[tuple[int, int]]:
        return [(round(x * width), round(y * height)) for x, y in self.polygon]


def describe(zones: list[Zone]) -> str:
    return "\n".join(sorted({f"{zone.label} (color: {zone.color})" for zone in zones}))
