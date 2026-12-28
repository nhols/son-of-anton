"""Stills cut from a clip with zones drawn on them."""

from pathlib import Path

from PIL import Image, ImageDraw

from son_of_anton.video.ffmpeg import duration, extract_frame
from son_of_anton.video.zones import Zone

STROKE = 6


def reference_frame(video: Path, zones: list[Zone], out_dir: Path) -> Path:
    """The clip's first frame with every zone outlined in its own colour."""
    path = extract_frame(video, out_dir / "zones.jpg")
    with Image.open(path) as image:
        draw = ImageDraw.Draw(image)
        for zone in zones:
            draw.polygon(zone.points(*image.size), outline=zone.color, width=STROKE)
        image.save(path)
    return path


def snapshot_times(length: float, count: int) -> list[float]:
    """Evenly spaced moments, kept inside both ends so the last one still lands on a frame."""
    margin = min(0.5, length * 0.05)
    return [margin + (length - 2 * margin) * i / (count - 1) for i in range(count)]


def outlined_snapshots(video: Path, zone: Zone, out_dir: Path, count: int = 5) -> list[Path]:
    """Time-ordered stills with one zone outlined in red, as the reference frame draws it."""
    paths = []
    for index, timestamp in enumerate(snapshot_times(duration(video), count), start=1):
        path = extract_frame(video, out_dir / f"snapshot-{index:02d}.jpg", timestamp)
        with Image.open(path) as image:
            ImageDraw.Draw(image).polygon(zone.points(*image.size), outline="red", width=STROKE)
            image.save(path)
        paths.append(path)
    return paths
