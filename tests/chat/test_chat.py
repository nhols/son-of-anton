import sqlite3
from pathlib import Path
from typing import cast

from telegram import Bot, Message

from son_of_anton.storage import messages
from son_of_anton.telegram import Chat

SENT = {
    "message_id": 9,
    "date": 1798460000,
    "chat": {"id": -100, "type": "supergroup"},
    "from": {"id": 77, "is_bot": True, "first_name": "Son of Anton"},
    "caption": "Someone's here",
    "video": {"file_id": "vid", "file_unique_id": "v", "width": 1, "height": 1, "duration": 3},
}


class FakeBot:
    def __init__(self) -> None:
        self.sent: list[tuple[int, bytes, str]] = []

    async def send_video(self, chat_id: int, video, *, caption: str, **_: object) -> Message:
        self.sent.append((chat_id, video.read(), caption))
        return Message.de_json(SENT, None)


async def test_a_sent_video_is_recorded_as_the_bots_own_message(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    conn.execute(
        "INSERT INTO analyses (id, record_id, device_sn, started_at, result) "
        "VALUES (3, 7, 'CAM1', '', '{}')"
    )
    video = tmp_path / "7.mp4"
    video.write_bytes(b"not really a video")
    bot = FakeBot()

    chat = Chat(cast(Bot, bot), -100, conn)
    await chat.send_video(video, "Someone's here", origin=messages.CAMERA, analysis_id=3)

    assert bot.sent == [(-100, b"not really a video", "Someone's here")]
    (stored,) = messages.recent(conn)
    assert (stored["from"], stored["origin"], stored["media"]) == (
        "Son of Anton",
        "camera",
        "video",
    )
    assert (stored["text"], stored["analysis_id"]) == ("Someone's here", 3)
    assert conn.execute("SELECT file_id FROM messages").fetchone() == ("vid",)
