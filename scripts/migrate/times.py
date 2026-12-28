"""The old sources record local wall-clock time without saying so."""

from datetime import datetime

from son_of_anton import clock


def wall_clock(value: datetime) -> datetime:
    """Read a timestamp's digits as local time, whatever offset it was labelled with."""
    return value.replace(tzinfo=clock.LOCAL)
