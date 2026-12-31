import json
import sqlite3
from pathlib import Path
from typing import Any, cast

import pytest
from fakes import GROUP, FakeBot, FakeBridge, Script
from pydantic_ai import BinaryContent
from pydantic_ai.messages import ModelRequest, UserPromptPart
from telegram import Bot, Update

from son_of_anton.agent import Session
from son_of_anton.agent import chat as chat_agent
from son_of_anton.eufy import Bridge
from son_of_anton.justpark import Bookings
from son_of_anton.storage import cameras, memories, messages, prompts, schedules, settings
from son_of_anton.telegram import Chat
from son_of_anton.telegram.recorder import record

RESIDENT = {"id": 2, "is_bot": False, "first_name": "Resident"}
RESULT = {
    "ir_mode": False,
    "events_description": "A courier in a red jacket left a parcel.",
    "parking": {"status": "vacant", "plate": None, "vehicle_description": None},
}


class Group:
    """The agent wired to fakes, with a way to have someone in the group say something."""

    def __init__(self, conn: sqlite3.Connection, tmp_path: Path, script: Script) -> None:
        self.conn, self.script = conn, script
        self.bot = FakeBot({"alert-clip": b"telegram mp4", "their-photo": b"photo jpeg"})
        self.bridge = FakeBridge(tmp_path)
        chat = Chat(cast(Bot, self.bot), -100, conn)
        self.session = Session(conn, chat, cast(Bridge, self.bridge), script.model)
        cameras.add(conn, "CAM1", "Doorbell")
        prompts.put(conn, "style", "Dry and deadpan.")
        prompts.put(conn, "household", "Two people live here.")

    def says(self, message_id: int, text: str, **extra: Any) -> None:
        body = {"message_id": message_id, "date": 1798460000, "chat": GROUP, "from": RESIDENT}
        update = Update.de_json({"update_id": 1, "message": {**body, "text": text, **extra}}, None)
        activity = record(self.conn, update)
        assert activity
        self.session.notify(*activity)

    def analysed(self, *, alert_sent: bool) -> None:
        self.conn.execute(
            "INSERT INTO analyses (id, record_id, device_sn, started_at, result) "
            "VALUES (812, 39, 'CAM1', '2026-12-28T12:26:45+00:00', ?)",
            (json.dumps(RESULT),),
        )
        if alert_sent:
            self.conn.execute("INSERT INTO members (id, name, is_bot) VALUES (77, 'Anton', 1)")
            self.conn.execute(
                "INSERT INTO messages (id, sent_at, author_id, origin, media_kind, file_id, "
                "analysis_id) VALUES (50, '2026-12-28T11:27', 77, 'camera', 'video', "
                "'alert-clip', 812)"
            )


@pytest.fixture
def group(conn: sqlite3.Connection, tmp_path: Path, request: pytest.FixtureRequest) -> Group:
    return Group(conn, tmp_path, Script(*request.param))


def shown_media(script: Script, request: int = -1) -> list[bytes]:
    """The photos and videos put in front of the model in one request."""
    parts = [
        part
        for message in script.seen[request]
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, UserPromptPart) and not isinstance(part.content, str)
    ]
    return [item.data for part in parts for item in part.content if isinstance(item, BinaryContent)]


STEPS = pytest.mark.parametrize


@STEPS(
    "group",
    [
        [
            ("get_analyses", {"analysis_id": 812}),
            ("send_message", {"text": "A courier in a red jacket.", "reply_to": 60}),
        ]
    ],
    indirect=True,
)
async def test_a_question_is_answered_from_the_stored_analysis(group: Group) -> None:
    group.analysed(alert_sent=True)
    group.says(
        60, "who was that?", reply_to_message={**{"message_id": 50}, "date": 1, "chat": GROUP}
    )
    await group.session.idle()

    opening = group.script.said(0)
    assert "New message" in opening and "who was that?" in opening
    assert "Cameras: Doorbell. Video analysis is running." in group.script.instructions
    assert "in this style:\nDry and deadpan." in group.script.instructions
    assert "Two people live here." in group.script.instructions
    assert "left a parcel" in group.script.said(1)
    (sent,) = group.bot.sent
    assert (sent["text"], sent["reply_to"].message_id) == ("A courier in a red jacket.", 60)
    assert messages.recent(group.conn)[-1]["origin"] == "chat"
    assert group.bridge.downloads == []


@STEPS(
    "group",
    [
        [
            ("view_snapshot", {"camera": "Doorbell"}),
            ("send_media", {"handle": "m1", "caption": "All quiet"}),
        ]
    ],
    indirect=True,
)
async def test_a_snapshot_is_seen_before_it_is_sent(group: Group) -> None:
    group.says(60, "what's outside?")
    await group.session.idle()

    assert group.bridge.snapshots == ["CAM1"]
    assert shown_media(group.script, 1) == [b"live jpeg"]
    (sent,) = group.bot.sent
    assert (sent["kind"], sent["file"], sent["caption"]) == ("photo", b"live jpeg", "All quiet")
    assert messages.recent(group.conn)[-1]["media"] == "photo"


@STEPS(
    "group",
    [[("view_clip", {"analysis_id": 812}), ("send_media", {"handle": "m1"})]],
    indirect=True,
)
async def test_a_sent_clip_is_viewed_from_telegram_and_resent_by_file_id(group: Group) -> None:
    group.analysed(alert_sent=True)
    group.says(60, "send that again")
    await group.session.idle()

    assert shown_media(group.script, 1) == [b"telegram mp4"]
    assert group.bridge.downloads == []
    assert group.bot.sent[0]["file"] == "alert-clip"
    assert messages.recent(group.conn)[-1]["analysis_id"] == 812


@STEPS("group", [[("view_clip", {"analysis_id": 812})]], indirect=True)
async def test_an_unsent_clip_is_fetched_from_the_homebase(group: Group, tmp_path: Path) -> None:
    group.analysed(alert_sent=False)
    group.says(60, "what happened at half twelve?")
    await group.session.idle()

    assert group.bridge.downloads == [("20261228", 39)]
    assert shown_media(group.script, 1) == [b"homebase mp4"]
    assert not (tmp_path / "39.mp4").exists()
    assert group.bot.sent == []


@STEPS(
    "group",
    [
        [
            ("view_media", {"message_id": 60}),
            ("react", {"message_id": 60, "emoji": "👀"}),
            ("pause_analysis", {}),
        ]
    ],
    indirect=True,
)
async def test_it_can_look_at_a_photo_react_and_pause(group: Group) -> None:
    photo = [{"file_id": "their-photo", "file_unique_id": "k", "width": 9, "height": 9}]
    group.says(60, "", photo=photo, caption="pause it, we have builders in")
    await group.session.idle()

    assert shown_media(group.script, 1) == [b"photo jpeg"]
    assert group.bot.reactions == [(60, "👀")]
    assert messages.recent(group.conn)[-1]["reactions"] == [{"from": "Son of Anton", "emoji": "👀"}]
    assert settings.video_paused(group.conn)
    assert group.bot.sent == []


@STEPS(
    "group",
    [[("list_recordings", {"day": "2026-12-28"}), ("view_snapshot", {"camera": "Garage"})]],
    indirect=True,
)
async def test_only_known_cameras_are_listed_or_viewed(group: Group) -> None:
    group.says(60, "what did the garage cam record?")
    await group.session.idle()

    assert "'record_id': 1" in group.script.said(1) and "'record_id': 2" not in group.script.said(1)
    assert "Unknown camera 'Garage'. Cameras: Doorbell." in group.script.said(2)
    assert group.bridge.snapshots == []


@STEPS(
    "group",
    [[("send_message", {"text": "Looking..."}), ("send_message", {"text": "Both done."})]],
    indirect=True,
)
async def test_a_message_arriving_mid_run_joins_the_run_in_progress(group: Group) -> None:
    def second_message() -> None:
        group.bot.on_send = lambda: None
        group.says(61, "and check the bins")

    group.bot.on_send = second_message
    group.says(60, "is the drive clear?")
    await group.session.idle()

    assert "check the bins" not in group.script.said(0)
    assert "check the bins" in group.script.said(1)
    openings = [seen for seen in group.script.seen if len(seen) == 1]
    assert len(openings) == 1
    assert [sent["text"] for sent in group.bot.sent] == ["Looking...", "Both done."]


@STEPS(
    "group",
    [[("react", {"message_id": 60, "emoji": "👋"}), ("react", {"message_id": 60, "emoji": "👍"})]],
    indirect=True,
)
async def test_an_unsupported_reaction_is_corrected_not_fatal(group: Group) -> None:
    group.says(60, "hello")
    await group.session.idle()

    assert "👋 is not a Telegram reaction" in group.script.said(1)
    assert group.bot.reactions == [(60, "👍")]


@STEPS(
    "group",
    [
        [
            ("remember", {"text": "The red hatchback belongs to a relative."}),
            ("pause_analysis", {"minutes": 120, "reason": "builders in"}),
            (
                "schedule",
                {"name": "roundup", "prompt": "Summarise the week.", "cron": "0 22 * * 0"},
            ),
            ("schedule", {"name": "spam", "prompt": "Hello.", "cron": "* * * * *"}),
            ("list_schedules", {}),
            ("forget", {"memory_id": 1}),
        ]
    ],
    indirect=True,
)
async def test_it_can_remember_pause_for_a_while_and_schedule_jobs(group: Group) -> None:
    group.says(60, "remember the hatchback, pause 2h for the builders, and do a Sunday roundup")
    await group.session.idle()

    assert "Remembered as [1]" in group.script.said(1)
    pause = settings.pause(group.conn)
    assert pause and pause.until and pause.reason == "builders in"
    assert "Video analysis is paused until" in chat_agent.instructions(group.conn)
    assert ": builders in." in chat_agent.instructions(group.conn)
    assert "Job 1 (roundup) is set. It next runs Sun" in group.script.said(3)
    assert "at most every 15 minutes" in group.script.said(4)
    assert "'name': 'roundup'" in group.script.said(5)
    assert [job.name for job in schedules.every(group.conn)] == ["roundup"]
    assert memories.current(group.conn) == []

    memories.add(group.conn, "The red hatchback belongs to a relative.")
    group.says(61, "thanks")
    await group.session.idle()
    assert "- [1] The red hatchback belongs to a relative." in group.script.instructions


@STEPS(
    "group",
    [
        [
            ("get_bookings", {"since": "2026-12-31"}),
            ("get_bookings", {"since": "2027-01-01", "until": "2027-01-07"}),
        ]
    ],
    indirect=True,
)
async def test_it_can_look_up_bookings(group: Group) -> None:
    booking = {
        "start_date": "2026-12-31T18:00:00+00:00",
        "end_date": "2026-12-31T20:00:00+00:00",
        "vehicle": {"data": {"registration": "AB12 CDE"}},
    }
    document = {"fetchedAt": "2026-12-29T20:39:19Z", "items": [booking]}
    group.session.bookings = Bookings(lambda: json.dumps(document).encode())
    group.says(60, "is that car booked?")
    await group.session.idle()

    assert "AB12 CDE" in group.script.said(1) and "2026-12-29T20:39:19Z" in group.script.said(1)
    assert "'bookings': []" in group.script.said(2)


@STEPS("group", [[("get_bookings", {"since": "2026-12-31"})]], indirect=True)
@STEPS("broken", [False, True])
async def test_missing_bookings_are_not_mistaken_for_none(group: Group, broken: bool) -> None:
    def fail() -> bytes:
        raise OSError("no network")

    group.session.bookings = Bookings(fail) if broken else None
    group.says(60, "is that car booked?")
    await group.session.idle()

    expected = "could not be loaded" if broken else "not set up"
    assert expected in group.script.said(1)


@STEPS("group", [[]], indirect=True)
async def test_it_is_offered_web_search(group: Group) -> None:
    group.says(60, "when do the clocks change?")
    await group.session.idle()

    assert [tool.kind for tool in group.script.native_tools] == ["web_search"]


@STEPS(
    "group",
    [
        [
            ("flag_for_eval", {"analysis_id": 812, "note": "That was a neighbour, not a courier."}),
            ("flag_for_eval", {"analysis_id": 999, "note": "Wrong."}),
        ]
    ],
    indirect=True,
)
async def test_it_can_flag_a_clip_for_evals(group: Group) -> None:
    group.analysed(alert_sent=True)
    group.says(60, "that was the neighbour, flag it for evals")
    await group.session.idle()

    assert "Flagged analysis 812 for evals as [1]" in group.script.said(1)
    assert "No analysis 999" in group.script.said(2)
    assert group.conn.execute("SELECT analysis_id, note FROM eval_flags").fetchall() == [
        (812, "That was a neighbour, not a courier.")
    ]


@STEPS("group", [[("send_message", {"text": "A quiet week."})]], indirect=True)
async def test_a_scheduled_job_runs_the_agent_and_its_posts_are_marked_as_the_jobs(
    group: Group,
) -> None:
    job_id, _ = schedules.put(group.conn, "roundup", "Summarise the week.", "0 22 * * 0")
    (job,) = schedules.every(group.conn)

    group.session.run_job(job)
    await group.session.idle()

    assert "The scheduled job 'roundup' is due" in group.script.said(0)
    assert "Summarise the week." in group.script.said(0)
    row = group.conn.execute("SELECT text, origin, schedule_id FROM messages").fetchone()
    assert row == ("A quiet week.", "schedule", job_id)
