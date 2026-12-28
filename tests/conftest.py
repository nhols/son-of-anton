import shutil
import sqlite3
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from son_of_anton import clock, storage
from son_of_anton.eufy import Clip
from son_of_anton.video import Zone

CAMERA = "CAM1"
SPOT = Zone(
    label="Parking spot",
    color="blue",
    polygon=[(0.5, 0.5), (0.9, 0.5), (0.9, 0.9), (0.5, 0.9)],
    parking_spot=True,
)
PATH = Zone(label="Footpath", color="red", polygon=[(0.0, 0.0), (0.4, 0.0), (0.4, 0.3)])


@pytest.fixture(autouse=True)
def timezone(monkeypatch: pytest.MonkeyPatch) -> None:
    """A zone with summer time, so offsets are exercised."""
    monkeypatch.setattr(clock, "LOCAL", ZoneInfo("Europe/Lisbon"))


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    return storage.connect(tmp_path / "argus.db")


@pytest.fixture
def video(tmp_path: Path) -> Path:
    """A two-second 160x120 test pattern; needs FFmpeg on the machine."""
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg is not installed")
    path = tmp_path / "clip.mp4"
    source = "testsrc=duration=2:size=160x120:rate=10"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            source,
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
    )
    return path


@pytest.fixture
def clip(video: Path) -> Clip:
    return Clip(
        path=video,
        record_id=7,
        device_sn=CAMERA,
        start="2026-12-28 12:26:45",
        frames=20,
        missing_frames=0,
        duration_ms=2000,
    )
