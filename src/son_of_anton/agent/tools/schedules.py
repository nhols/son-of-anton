"""Tools for recurring jobs: the agent run again later with a prompt it wrote for itself."""

from typing import Any

from pydantic_ai import ModelRetry, RunContext

from son_of_anton import clock
from son_of_anton.agent.deps import Deps
from son_of_anton.storage import schedules


async def schedule(ctx: RunContext[Deps], name: str, prompt: str, cron: str) -> str:
    """Create a recurring job, or replace the one with this name.

    Each time `cron` matches, you are run with `prompt` as your instructions and nothing else
    from this conversation, so write it as a complete brief: what to look up, what to send.

    `cron` is a standard five-field expression (minute, hour, day of month, month, day of week)
    in local time. `0 22 * * 0` is Sundays at 22:00, `30 7 * * 1-5` weekdays at 07:30,
    `0 */2 * * *` every two hours, `0 9 1 * *` the first of each month at 09:00. A job may run
    at most every 15 minutes.
    """
    try:
        schedule_id, following = schedules.put(ctx.deps.conn, name, prompt, cron)
    except ValueError as error:
        raise ModelRetry(str(error)) from error
    return f"Job {schedule_id} ({name}) is set. It next runs {clock.short(following)}."


async def list_schedules(ctx: RunContext[Deps]) -> list[dict[str, Any]]:
    """The recurring jobs that exist, with when each next runs."""
    now = clock.now()
    return [
        {
            "id": job.id,
            "name": job.name,
            "cron": job.cron,
            "prompt": job.prompt,
            "next_run": clock.short(job.next_run(now)),
        }
        for job in schedules.every(ctx.deps.conn)
    ]


async def cancel_schedule(ctx: RunContext[Deps], schedule_id: int) -> str:
    """Delete a recurring job by its id."""
    if not schedules.remove(ctx.deps.conn, schedule_id):
        raise ModelRetry(f"There is no job {schedule_id}.")
    return f"Job {schedule_id} is cancelled."


TOOLS = [schedule, list_schedules, cancel_schedule]
