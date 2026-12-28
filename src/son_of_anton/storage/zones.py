"""Zones drawn on a camera's frame, such as the parking spot."""

import json
import sqlite3

from son_of_anton.video import Zone


def for_camera(conn: sqlite3.Connection, device_sn: str) -> list[Zone]:
    rows = conn.execute(
        "SELECT label, color, polygon, parking_spot FROM zones WHERE device_sn = ? ORDER BY id",
        (device_sn,),
    )
    return [
        Zone(label=label, color=color, polygon=json.loads(polygon), parking_spot=bool(spot))
        for label, color, polygon, spot in rows
    ]


def replace(conn: sqlite3.Connection, device_sn: str, zones: list[Zone]) -> None:
    conn.execute("DELETE FROM zones WHERE device_sn = ?", (device_sn,))
    conn.executemany(
        "INSERT INTO zones (device_sn, label, color, polygon, parking_spot) VALUES (?, ?, ?, ?, ?)",
        [(device_sn, z.label, z.color, json.dumps(z.polygon), z.parking_spot) for z in zones],
    )
