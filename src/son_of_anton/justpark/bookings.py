"""Who has booked the parking spot. A separate job keeps the bookings file in S3 up to date."""

import asyncio
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import boto3

log = logging.getLogger(__name__)

UNAVAILABLE = "Bookings could not be loaded, so do not say whether a car matches a booking."


def between(document: dict[str, Any] | list[Any], first: date, last: date) -> list[dict[str, Any]]:
    """Bookings touching these days, cut down to what identifies the car and when it is due."""
    items = document.get("items", []) if isinstance(document, dict) else document
    found = []
    for booking in items:
        start, end = booking.get("start_date"), booking.get("end_date")
        if booking.get("status") == "cancelled" or not start or not end:
            continue
        if _parse(start).date() > last or _parse(end).date() < first:
            continue
        vehicle = booking.get("vehicle", {}).get("data", {})
        found.append(
            {
                "driver_name": booking.get("driver", {}).get("data", {}).get("name"),
                "start_time": f"{_parse(start):%d/%m/%Y %H:%M}",
                "end_time": f"{_parse(end):%d/%m/%Y %H:%M}",
                "vehicle_make": vehicle.get("make"),
                "vehicle_model": vehicle.get("model"),
                "vehicle_colour": vehicle.get("colour"),
                "vehicle_registration": vehicle.get("registration"),
            }
        )
    return found


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@dataclass
class Bookings:
    fetch: Callable[[], bytes]

    @classmethod
    def from_s3(cls, bucket: str, key: str) -> "Bookings":
        client = boto3.client("s3")
        return cls(lambda: client.get_object(Bucket=bucket, Key=key)["Body"].read())

    async def load(self) -> dict[str, Any] | list[Any]:
        return json.loads(await asyncio.to_thread(self.fetch))

    async def describe(self, day: datetime) -> str:
        """What the notifier is told about that day's bookings."""
        try:
            found = between(await self.load(), day.date(), day.date())
        except Exception:
            log.exception("could not load bookings")
            return UNAVAILABLE
        if not found:
            return "Bookings for the parking spot today: there are none."
        return "Bookings for the parking spot today:\n" + json.dumps(found, indent=2)
