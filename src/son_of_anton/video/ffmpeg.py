"""The two FFmpeg calls we need: how long is a clip, and give me one frame."""

import json
import subprocess
from pathlib import Path

TIMEOUT = 30


def duration(video: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)],
        check=True,
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def extract_frame(video: Path, output: Path, timestamp: float = 0.0) -> Path:
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{timestamp:.3f}", "-i", str(video)]
        + ["-frames:v", "1", "-q:v", "2", str(output)],
        check=True,
        capture_output=True,
        timeout=TIMEOUT,
    )
    return output
