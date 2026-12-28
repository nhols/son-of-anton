"""The cameras we watch. A clip from any other device is ignored."""

import sqlite3


def add(conn: sqlite3.Connection, device_sn: str, name: str) -> None:
    conn.execute(
        "INSERT INTO cameras (device_sn, name) VALUES (?, ?) "
        "ON CONFLICT (device_sn) DO UPDATE SET name = excluded.name",
        (device_sn, name),
    )


def by_name(conn: sqlite3.Connection) -> dict[str, str]:
    """Each camera's serial number, keyed by its name."""
    return dict(conn.execute("SELECT name, device_sn FROM cameras ORDER BY name"))


def watched(conn: sqlite3.Connection, device_sn: str) -> bool:
    return device_sn in by_name(conn).values()
