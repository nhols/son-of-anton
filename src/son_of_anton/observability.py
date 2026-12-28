"""Tracing with Logfire: every agent run with its model and tool calls, plus the app's own logs."""

import logging

import logfire


def configure() -> None:
    """Sends to Logfire when LOGFIRE_TOKEN is set; otherwise everything stays local."""
    logfire.configure(service_name="son-of-anton", send_to_logfire="if-token-present")
    # Clips and photos are megabytes each: trace that they were sent, not their bytes.
    logfire.instrument_pydantic_ai(include_binary_content=False)
    logging.basicConfig(level=logging.INFO, handlers=[logfire.LogfireLoggingHandler()])
    for noisy in ("httpx", "httpx2"):  # one line per request; Telegram's URLs carry the token
        logging.getLogger(noisy).setLevel(logging.WARNING)
