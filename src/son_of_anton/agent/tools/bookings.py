"""The tool that reads who has booked the parking spot."""

import logging
from datetime import date
from typing import Any

from pydantic_ai import RunContext

from son_of_anton.agent.deps import Deps
from son_of_anton.justpark import between

log = logging.getLogger(__name__)


async def get_bookings(
    ctx: RunContext[Deps], since: date, until: date | None = None
) -> dict[str, Any] | str:
    """Read the JustPark bookings for the parking spot: driver, vehicle, plate, start and end.

    Gives every booking touching the days from `since` to `until` (YYYY-MM-DD, past or future),
    or just the day `since` without `until`. Cancelled bookings are left out. `fetched_at` is
    when the list was last refreshed from JustPark: anything booked or changed after that is
    missing, so say so if it is old and matters to the answer.
    """
    if not ctx.deps.bookings:
        return "Bookings are not set up on this system."
    try:
        document = await ctx.deps.bookings.load()
        found = between(document, since, until or since)
    except Exception:
        log.exception("could not load bookings")
        return "Bookings could not be loaded just now, so what is booked is unknown."
    fetched_at = document.get("fetchedAt") if isinstance(document, dict) else None
    return {"fetched_at": fetched_at, "bookings": found}


TOOLS = [get_bookings]
