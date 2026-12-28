"""Old analysis rows, reshaped for the new table with their ids kept."""

import json
import sqlite3
from datetime import datetime

from son_of_anton.eufy import Recording
from son_of_anton.pipeline.analysis.models import Analysis, ParkingAssessment

from .recordings import stamp, started_at
from .times import wall_clock


def days(legacy: sqlite3.Connection) -> set[str]:
    """The days the old clips were recorded on, as the HomeBase names them."""
    paths = legacy.execute("SELECT video_path FROM vid_analysis_results")
    return {key[:8] for (path,) in paths if (key := stamp(path))}


def reshape(result_json: str) -> str:
    """The old result was flat; the new one nests the parking fields."""
    old = json.loads(result_json)
    parking = None
    if old.get("parking_spot_status"):
        parking = ParkingAssessment(
            status=old["parking_spot_status"],
            plate=old.get("number_plate"),
            vehicle_description=old.get("vehicle_description"),
        )
    return Analysis(
        ir_mode=bool(old.get("ir_mode")),
        events_description=old.get("events_description") or "",
        parking=parking,
    ).model_dump_json()


def clashes(legacy: sqlite3.Connection, conn: sqlite3.Connection) -> int:
    """Rows already in the new table under an old row's id that are not that old row."""
    old = dict(legacy.execute("SELECT id, created_at FROM vid_analysis_results"))
    new = conn.execute("SELECT id, created_at FROM analyses")
    return sum(1 for row_id, created in new if row_id in old and old[row_id] != created)


def copy(
    legacy: sqlite3.Connection,
    conn: sqlite3.Connection,
    device_sn: str,
    recordings: dict[str, Recording],
) -> tuple[int, int]:
    """Returns how many rows were read and how many found their HomeBase recording."""
    rows = legacy.execute(
        "SELECT id, created_at, video_path, result_json, clip_start_time FROM vid_analysis_results"
    ).fetchall()
    matched = 0
    for row_id, created_at, path, result, clip_start in rows:
        recording = recordings.get(stamp(path) or "")
        if recording:
            matched += 1
            started = started_at(recording)
        elif clip_start:
            started = wall_clock(datetime.fromisoformat(clip_start))
        else:
            started = datetime.fromisoformat(created_at)
        conn.execute(
            "INSERT OR IGNORE INTO analyses "
            "(id, record_id, device_sn, started_at, result, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                row_id,
                recording.record_id if recording else None,
                device_sn,
                started.isoformat(),
                reshape(result),
                created_at,
            ),
        )
    return len(rows), matched
