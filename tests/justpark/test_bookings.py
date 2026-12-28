import json
from datetime import UTC, datetime
from typing import Any

from son_of_anton.justpark import Bookings, on_day

TODAY = datetime(2026, 12, 28, 14, 0, tzinfo=UTC)


def booking(start: str, end: str, **extra: Any) -> dict[str, Any]:
    return {
        "start_date": start,
        "end_date": end,
        "driver": {"data": {"name": "The driver"}},
        "vehicle": {"data": {"make": "Ford", "colour": "white", "registration": "AB12 CDE"}},
        **extra,
    }


DOCUMENT = {
    "items": [
        booking("2026-12-28T08:00:00Z", "2026-12-28T18:00:00Z"),
        booking("2026-12-27T08:00:00Z", "2026-12-29T18:00:00Z", status="cancelled"),
        booking("2026-12-29T08:00:00Z", "2026-12-29T18:00:00Z"),
        {"start_date": None, "end_date": None},
    ]
}


def test_only_live_bookings_covering_the_day_are_kept() -> None:
    assert on_day(DOCUMENT, TODAY) == [
        {
            "driver_name": "The driver",
            "start_time": "28/12/2026 08:00",
            "end_time": "28/12/2026 18:00",
            "vehicle_make": "Ford",
            "vehicle_model": None,
            "vehicle_colour": "white",
            "vehicle_registration": "AB12 CDE",
        }
    ]


async def test_the_notifier_is_told_todays_bookings_or_that_there_are_none() -> None:
    bookings = Bookings(lambda: json.dumps(DOCUMENT).encode())

    assert "AB12 CDE" in await bookings.describe(TODAY)
    assert "there are none" in await bookings.describe(datetime(2027, 1, 5, tzinfo=UTC))


async def test_a_failed_load_is_reported_to_the_notifier_not_raised() -> None:
    def broken() -> bytes:
        raise OSError("no network")

    assert "could not be loaded" in await Bookings(broken).describe(TODAY)
