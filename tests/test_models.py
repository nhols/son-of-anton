import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel

from son_of_anton import models

REPLY = {"candidates": [{"content": {"role": "model", "parts": [{"text": "pong"}]}}]}


class Flaky(BaseHTTPRequestHandler):
    """Stands in for Google: fails with the queued statuses, then answers."""

    failures: list[int] = []
    requests = 0

    def do_POST(self) -> None:
        Flaky.requests += 1
        self.rfile.read(int(self.headers["Content-Length"]))
        status = Flaky.failures.pop(0) if Flaky.failures else 200
        body = json.dumps(REPLY if status == 200 else {"error": {"code": status}}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("GOOGLE_API_KEY", "test")
    monkeypatch.setattr(models.RETRIES, "initial_delay", 0.01)
    server = HTTPServer(("127.0.0.1", 0), Flaky)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Flaky.requests = 0
    return f"http://127.0.0.1:{server.server_port}"


async def test_a_passing_google_failure_is_retried(google: str) -> None:
    Flaky.failures = [503, 429]

    result = await Agent(models.build("google:gemini-test", base_url=google)).run("ping")

    assert (result.output, Flaky.requests) == ("pong", 3)


async def test_a_lasting_google_failure_gives_up_after_four_tries(google: str) -> None:
    Flaky.failures = [503] * 10

    with pytest.raises(Exception, match="503"):
        await Agent(models.build("google:gemini-test", base_url=google)).run("ping")
    assert Flaky.requests == 4


def test_other_models_are_built_as_named() -> None:
    assert isinstance(models.build("test"), TestModel)
