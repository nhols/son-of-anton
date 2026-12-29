"""Every push the bridge forwards, kept as it arrived, whether or not it led to a clip."""

import json
import sqlite3
from typing import Any


def save(conn: sqlite3.Connection, event: dict[str, Any]) -> None:
    payload = event.get("payload") or {}
    conn.execute(
        "INSERT INTO pushes (received_at, device_sn, event_type, event_name, record_id, payload) "
        "VALUES (coalesce(?, strftime('%Y-%m-%dT%H:%M:%fZ')), ?, ?, ?, ?, ?)",
        (
            event.get("receivedAt"),
            event.get("deviceSn") or payload.get("device_sn"),
            event.get("eventType"),
            event.get("eventName"),
            payload.get("record_id"),
            json.dumps(payload),
        ),
    )
