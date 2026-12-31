"""The agent's tools, grouped by what they touch."""

from son_of_anton.agent.tools import (
    bookings,
    control,
    evals,
    lookup,
    memory,
    messaging,
    schedules,
    viewing,
)

TOOLS = [
    *messaging.TOOLS,
    *viewing.TOOLS,
    *lookup.TOOLS,
    *bookings.TOOLS,
    *control.TOOLS,
    *memory.TOOLS,
    *evals.TOOLS,
    *schedules.TOOLS,
]

__all__ = ["TOOLS"]
