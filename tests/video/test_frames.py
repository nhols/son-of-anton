from pathlib import Path

from conftest import PATH, SPOT
from PIL import Image

from son_of_anton.video.frames import outlined_snapshots, reference_frame, snapshot_times
from son_of_anton.video.zones import describe


def is_red(image: Image.Image, x: int, y: int) -> bool:
    red, green, blue = image.convert("RGB").crop((x, y, x + 1, y + 1)).tobytes()
    return red > 180 and green < 90 and blue < 90


def test_zone_scales_to_the_frame() -> None:
    assert SPOT.points(200, 100) == [(100, 50), (180, 50), (180, 90), (100, 90)]


def test_describe_lists_each_zone_once() -> None:
    assert describe([PATH, SPOT, PATH]) == "Footpath (color: red)\nParking spot (color: blue)"


def test_snapshot_times_span_the_clip() -> None:
    times = snapshot_times(10.0, 5)
    assert len(times) == 5 and times[0] == 0.5 and times[-1] == 9.5
    assert times == sorted(times)


def test_outlined_snapshots_trace_the_zone_in_red(video: Path, tmp_path: Path) -> None:
    paths = outlined_snapshots(video, SPOT, tmp_path, count=3)
    assert [path.name for path in paths] == [
        "snapshot-01.jpg",
        "snapshot-02.jpg",
        "snapshot-03.jpg",
    ]
    with Image.open(paths[0]) as image:
        (left, top), *_ = SPOT.points(*image.size)
        assert is_red(image, left + 20, top + 2)
        assert not is_red(image, left - 12, top - 12)


def test_reference_frame_outlines_every_zone(video: Path, tmp_path: Path) -> None:
    path = reference_frame(video, [PATH], tmp_path)
    with Image.open(path) as image:
        assert image.size == (160, 120)
        assert is_red(image, 30, 2)
