"""One row per analysed clip."""

import json
import sqlite3
from typing import Any

from son_of_anton.eufy import Clip
from son_of_anton.pipeline.analysis.models import Analysis
from son_of_anton.storage.database import where


def save(conn: sqlite3.Connection, clip: Clip, analysis: Analysis) -> int:
    cursor = conn.execute(
        "INSERT INTO analyses (record_id, device_sn, started_at, result) VALUES (?, ?, ?, ?)",
        (clip.record_id, clip.device_sn, clip.started_at.isoformat(), analysis.model_dump_json()),
    )
    assert cursor.lastrowid is not None
    return cursor.lastrowid


def not_alerted(conn: sqlite3.Connection, analysis_id: int, reason: str) -> None:
    """Keep the notifier's reason for sending nothing about a clip."""
    conn.execute("UPDATE analyses SET no_alert_reason = ? WHERE id = ?", (reason, analysis_id))


def search(
    conn: sqlite3.Connection,
    *,
    analysis_id: int | None = None,
    since: str | None = None,
    until: str | None = None,
    camera: str | None = None,
    parking_status: str | None = None,
    text: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Past analyses, newest first, each with its result fields alongside."""
    clause, args = where(
        [
            ("a.id = ?", analysis_id),
            ("a.started_at >= ?", since),
            ("a.started_at <= ?", until),
            ("c.name = ?", camera),
            ("json_extract(a.result, '$.parking.status') = ?", parking_status),
            ("a.result LIKE ?", text and f"%{text}%"),
        ]
    )
    rows = conn.execute(
        "SELECT a.id, a.record_id, coalesce(c.name, a.device_sn), a.started_at, a.result, "
        "a.no_alert_reason "
        "FROM analyses a LEFT JOIN cameras c ON c.device_sn = a.device_sn "
        f"WHERE {clause} ORDER BY a.started_at DESC LIMIT ?",
        [*args, limit],
    )
    return [
        {
            "id": row_id,
            "record_id": record_id,
            "camera": camera,
            "at": at,
            **json.loads(result),
            "no_alert_reason": reason,
        }
        for row_id, record_id, camera, at, result, reason in rows
    ]
