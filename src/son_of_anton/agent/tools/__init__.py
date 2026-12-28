"""The agent's tools, grouped by what they touch."""

from son_of_anton.agent.tools import control, lookup, memory, messaging, schedules, viewing

TOOLS = [
    *messaging.TOOLS,
    *viewing.TOOLS,
    *lookup.TOOLS,
    *control.TOOLS,
    *memory.TOOLS,
    *schedules.TOOLS,
]

__all__ = ["TOOLS"]
