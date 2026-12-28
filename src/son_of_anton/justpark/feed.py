"""Publishes what was seen in the parking spot, one JSON file per month, for the JustPark app."""

import asyncio
import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from son_of_anton import clock, r2
from son_of_anton.storage import settings

log = logging.getLogger(__name__)

PUBLISH_FROM = "parking_feed_from"  # a setting: results before this time are left out
DEFAULT_PREFIX = "parking-observations/v1"


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def month_of(at: datetime) -> str:
    """Files are split by the month in local time."""
    return f"{at.astimezone(clock.LOCAL):%Y-%m}"


def observations(conn: sqlite3.Connection, month: str) -> list[dict[str, Any]]:
    first = datetime.strptime(month, "%Y-%m")
    following = (first + timedelta(days=32)).replace(day=1)
    rows = conn.execute(
        "SELECT id, started_at, result ->> '$.parking.status', result ->> '$.parking.plate', "
        "result ->> '$.parking.vehicle_description' FROM analyses "
        "WHERE result ->> '$.parking.status' IS NOT NULL AND started_at >= ? AND started_at < ?",
        # A day either side, as the stored times carry differing offsets; filtered exactly below.
        (f"{first - timedelta(days=1):%Y-%m-%d}", f"{following + timedelta(days=1):%Y-%m-%d}"),
    )
    seen = [(datetime.fromisoformat(at), row_id, rest) for row_id, at, *rest in rows]
    start = settings.get(conn, PUBLISH_FROM)
    earliest = datetime.fromisoformat(start) if start else None
    return [
        {
            "id": row_id,
            "observedAt": _utc(at),
            "status": status,
            "plate": plate,
            "vehicleDescription": vehicle,
        }
        for at, row_id, (status, plate, vehicle) in sorted(seen)
        if (not earliest or at >= earliest) and month_of(at) == month
    ]


@dataclass
class Feed:
    put: r2.Put

    async def publish(self, conn: sqlite3.Connection, at: datetime) -> None:
        """Rewrite the whole month containing `at`. A failure is logged; the next clip retries."""
        month = month_of(at)
        document = {
            "schemaVersion": 1,
            "month": month,
            "generatedAt": _utc(datetime.now(UTC)),
            "observations": observations(conn, month),
        }
        body = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode()
        try:
            await asyncio.to_thread(self.put, f"{month}.json", body)
        except Exception:
            log.exception("could not publish the parking feed for %s", month)
        else:
            log.info(
                "published %s parking observations for %s", len(document["observations"]), month
            )
