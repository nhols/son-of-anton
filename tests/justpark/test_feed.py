import json
import sqlite3
from datetime import UTC, datetime

from son_of_anton.justpark import Feed
from son_of_anton.justpark.feed import observations
from son_of_anton.storage import settings


def add(conn: sqlite3.Connection, row_id: int, started_at: str, parking: dict | None) -> None:
    result = json.dumps({"ir_mode": False, "events_description": "", "parking": parking})
    conn.execute(
        "INSERT INTO analyses (id, record_id, device_sn, started_at, result) "
        "VALUES (?, 1, 'C', ?, ?)",
        (row_id, started_at, result),
    )


def seen(status: str, plate: str | None = None) -> dict:
    return {"status": status, "plate": plate, "vehicle_description": None}


def test_a_month_holds_its_parking_results_in_time_order_by_local_month(
    conn: sqlite3.Connection,
) -> None:
    add(conn, 1, "2026-08-01T00:30:00+01:00", seen("occupied", "AB12 CDE"))  # 31 July in UTC
    add(conn, 2, "2026-08-31T23:59:00+01:00", seen("vacant"))
    add(conn, 3, "2026-09-01T00:10:00+01:00", seen("vacant"))  # September
    add(conn, 4, "2026-08-15T12:00:00+01:00", None)  # no parking result
    add(conn, 5, "2026-07-05T09:00:00+01:00", seen("vacant"))  # before the feed's start
    settings.put(conn, "parking_feed_from", "2026-07-10T00:00:00+00:00")

    assert observations(conn, "2026-08") == [
        {
            "id": 1,
            "observedAt": "2026-07-31T23:30:00Z",
            "status": "occupied",
            "plate": "AB12 CDE",
            "vehicleDescription": None,
        },
        {
            "id": 2,
            "observedAt": "2026-08-31T22:59:00Z",
            "status": "vacant",
            "plate": None,
            "vehicleDescription": None,
        },
    ]
    assert observations(conn, "2026-07") == []


async def test_publishing_writes_the_months_file_and_survives_a_failed_upload(
    conn: sqlite3.Connection,
) -> None:
    add(conn, 1, "2026-12-28T12:00:00+00:00", seen("occupied"))
    written: dict[str, bytes] = {}

    await Feed(written.__setitem__).publish(conn, datetime(2026, 12, 28, 12, tzinfo=UTC))

    document = json.loads(written["2026-12.json"])
    assert (document["schemaVersion"], document["month"]) == (1, "2026-12")
    assert [each["id"] for each in document["observations"]] == [1]

    def broken(name: str, body: bytes) -> None:
        raise OSError("no network")

    await Feed(broken).publish(conn, datetime(2026, 12, 28, 12, tzinfo=UTC))
