"""Tools for collecting clips to test the video pipeline against."""

from pydantic_ai import ModelRetry, RunContext

from son_of_anton.agent.deps import Deps
from son_of_anton.storage import analyses, evals


async def flag_for_eval(ctx: RunContext[Deps], analysis_id: int, note: str) -> str:
    """Mark a clip as an eval case, when someone asks you to or says the pipeline got it wrong.

    `note` says what was wrong or what the result should have been, in the person's own terms.
    """
    if not analyses.search(ctx.deps.conn, analysis_id=analysis_id):
        raise ModelRetry(f"No analysis {analysis_id}.")
    flag_id = evals.flag(ctx.deps.conn, analysis_id, note)
    return f"Flagged analysis {analysis_id} for evals as [{flag_id}]."


TOOLS = [flag_for_eval]
