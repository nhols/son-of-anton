"""Stand-ins for Telegram, the bridge and the model, for tests of the chat agent."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from telegram import Message, User

from son_of_anton.eufy import Clip, Recording

GROUP = {"id": -100, "type": "supergroup"}
ANTON = {"id": 77, "is_bot": True, "first_name": "Son of Anton"}
MEDIA = {"file_id": "uploaded", "file_unique_id": "u", "width": 1, "height": 1}


class FakeBot:
    """Records what was sent and answers as Telegram would."""

    def __init__(self, files: dict[str, bytes] | None = None) -> None:
        self.sent: list[dict[str, Any]] = []
        self.reactions: list[tuple[int, str]] = []
        self.files = files or {}
        self.on_send: Callable[[], None] = lambda: None

    def _sent(self, **body: Any) -> Message:
        self.on_send()
        message = {"message_id": 100 + len(self.sent), "date": 1798460000, "chat": GROUP}
        return Message.de_json({**message, "from": ANTON, **body}, None)

    async def send_message(self, chat_id: int, text: str, *, reply_parameters: Any = None):
        self.sent.append({"text": text, "reply_to": reply_parameters})
        return self._sent(text=text)

    async def _send_file(self, kind: str, file: Any, caption: str | None, **extra: Any):
        self.sent.append({"kind": kind, "file": file, "caption": caption, **extra})
        media = [MEDIA] if kind == "photo" else {**MEDIA, "duration": 3}
        return self._sent(caption=caption, **{kind: media})

    async def send_photo(self, chat_id: int, photo: Any, *, caption: str | None = None, **extra):
        return await self._send_file("photo", photo, caption, **extra)

    async def send_video(self, chat_id: int, video: Any, *, caption: str | None = None, **extra):
        return await self._send_file("video", video, caption, **extra)

    async def send_document(self, chat_id: int, document: Any, **extra: Any):
        raise AssertionError("photos and videos should not be sent as documents")

    async def set_message_reaction(self, chat_id: int, message_id: int, reaction: str) -> None:
        self.reactions.append((message_id, reaction))

    async def get_me(self) -> User:
        return User.de_json(ANTON, None)

    async def get_file(self, file_id: str) -> "FakeBot":
        self._wanted = file_id
        return self

    async def download_as_bytearray(self) -> bytearray:
        return bytearray(self.files[self._wanted])


class FakeBridge:
    def __init__(self, tmp_path: Path) -> None:
        self.tmp_path = tmp_path
        self.snapshots: list[str] = []
        self.downloads: list[tuple[str, int]] = []

    async def snapshot(self, device_sn: str) -> bytes:
        self.snapshots.append(device_sn)
        return b"live jpeg"

    async def recordings(self, day: str) -> list[Recording]:
        row = {"start": "2026-12-28 12:00:00", "end": "2026-12-28 12:00:10", "frames": 9}
        rows = [{"recordId": 1, "deviceSn": "CAM1"}, {"recordId": 2, "deviceSn": "OTHER"}]
        return [Recording.model_validate({**row, **each, "writeStatus": 1}) for each in rows]

    async def download(self, day: str, record_id: int) -> Clip:
        self.downloads.append((day, record_id))
        path = self.tmp_path / f"{record_id}.mp4"
        path.write_bytes(b"homebase mp4")
        return Clip(
            path=path,
            record_id=record_id,
            device_sn="CAM1",
            start="2026-12-28 12:00:00",
            frames=9,
            missing_frames=0,
            duration_ms=900,
        )


class Script:
    """A model that makes the given tool calls, one step per request, then stops."""

    def __init__(self, *steps: tuple[str, dict[str, Any]]) -> None:
        self.steps = list(steps)
        self.seen: list[list[ModelMessage]] = []
        self.instructions = ""
        self.model = FunctionModel(self.respond)

    def respond(self, history: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        self.seen.append(list(history))
        self.instructions = info.instructions or ""
        self.native_tools = info.model_request_parameters.native_tools
        if not self.steps:
            return ModelResponse(parts=[TextPart("done")])
        name, args = self.steps.pop(0)
        return ModelResponse(parts=[ToolCallPart(name, args)])

    def said(self, request: int = -1) -> str:
        """Everything the model was shown up to a request, as text."""
        return str(self.seen[request])
