# ruff: noqa: E501  (the fixtures are Telegram's HTML and SQL, kept as they come)
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts.migrate import analyses, chat, export, recordings
from son_of_anton.eufy import Recording
from son_of_anton.storage import cameras, messages

PAGE = """
<div class="message service" id="message1"><div class="body details">You created the group</div></div>
<div class="message default clearfix" id="message10">
<div class="body">
<div class="pull_right date details" title="6 July 2026, 22:46:42">22:46</div>
<div class="from_name">
Son of Anton
</div>
<div class="media_wrap clearfix"><div class="media clearfix pull_left media_video"></div></div>
<div class="text">
A white van &amp; a fox
</div>
</div>
</div>
<div class="message default clearfix joined" id="message11">
<div class="body">
<div class="pull_right date details" title="6 July 2026, 22:50:00">22:50</div>
<div class="text">
Weekly wrap-up<br><br>All quiet.
</div>
</div>
</div>
<div class="message default clearfix" id="message12">
<div class="body">
<div class="pull_right date details" title="28 December 2026, 09:00:00">09:00</div>
<div class="from_name">
Contact name
</div>
<div class="reply_to details">In reply to <a href="#go_to_message10" onclick="return GoToMessage(10)">this message</a></div>
<div class="text">
<a href="#">you</a> whose van?
</div>
</div>
</div>
"""


@pytest.fixture
def legacy() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE vid_analysis_results (id INTEGER PRIMARY KEY, created_at, video_path,
            result_json, clip_start_time);
        CREATE TABLE sent_notifications (id INTEGER PRIMARY KEY, created_at, vid_analysis_id, message);
        CREATE TABLE telegram_chat_messages (direction, sender_user_id, sender_display_name);
        INSERT INTO telegram_chat_messages VALUES ('inbound', '22', 'Display name'), ('outbound', NULL, NULL);
        INSERT INTO sent_notifications VALUES (1, '2026-07-06T21:46:43.5+00:00', 7, 'A white van & a fox');
    """)
    old = {"ir_mode": True, "parking_spot_status": "occupied", "number_plate": "AB12 CDE"}
    rows = [
        (7, "2026-07-06T21:46:50+00:00", "/shared/20260706224629.mp4", "2026-07-06T22:46:29+00:00"),
        (8, "2026-07-07T08:00:00+00:00", "/tmp/tmpabc_zones.mp4", "2026-07-07T08:59:00+00:00"),
        (9, "2026-07-08T08:00:00+00:00", "/tmp/tmpdef_zones.mp4", None),
    ]
    for row_id, created, path, start in rows:
        conn.execute(
            "INSERT INTO vid_analysis_results VALUES (?, ?, ?, ?, ?)",
            (row_id, created, path, json.dumps({**old, "events_description": "A van."}), start),
        )
    return conn


@pytest.fixture
def exported(tmp_path: Path) -> list[export.Exported]:
    (tmp_path / "messages.html").write_text(PAGE)
    return export.read(tmp_path)


def test_the_export_is_read_with_local_times_senders_replies_and_media(
    exported: list[export.Exported],
) -> None:
    alert, roundup, reply = exported
    assert (alert.id, alert.sender, alert.media) == (10, "Son of Anton", "video")
    assert (alert.text, alert.sent_at) == (
        "A white van & a fox",
        datetime(2026, 7, 6, 21, 46, 42, tzinfo=UTC),
    )
    assert (roundup.sender, roundup.text, roundup.media) == (
        "Son of Anton",
        "Weekly wrap-up\n\nAll quiet.",
        None,
    )
    assert (reply.sender, reply.text, reply.reply_to) == ("Contact name", "you whose van?", 10)
    assert reply.sent_at == datetime(2026, 12, 28, 9, 0, tzinfo=UTC)


def test_analyses_keep_their_ids_and_take_id_and_time_from_the_homebase(
    legacy: sqlite3.Connection, conn: sqlite3.Connection
) -> None:
    found = Recording.model_validate(
        {
            "recordId": 2026070600590,
            "deviceSn": "CAM1",
            "start": "2026-07-06 22:46:29",
            "end": "2026-07-06 22:46:41",
            "frames": 9,
            "writeStatus": 1,
            "timeZone": "+0100",
            "path": "/zx/Camera00/202607/20260706224629/20260706224629.zxvideo",
        }
    )
    assert analyses.days(legacy) == {"20260706"}
    by_stamp = {recordings.stamp(found.path) or "": found}

    assert analyses.copy(legacy, conn, "CAM1", by_stamp) == (3, 1)
    assert analyses.copy(legacy, conn, "CAM1", by_stamp) == (3, 1)  # a second run adds nothing

    rows = conn.execute("SELECT id, record_id, started_at, result FROM analyses ORDER BY id")
    matched, by_clip_start, by_created = rows.fetchall()
    assert matched[:3] == (7, 2026070600590, "2026-07-06T22:46:29+01:00")
    assert by_clip_start[:3] == (8, None, "2026-07-07T08:59:00+01:00")
    assert by_created[:3] == (9, None, "2026-07-08T08:00:00+00:00")
    assert json.loads(matched[3]) == {
        "ir_mode": True,
        "events_description": "A van.",
        "parking": {"status": "occupied", "plate": "AB12 CDE", "vehicle_description": None},
    }
    assert analyses.clashes(legacy, conn) == 0


def test_a_new_row_under_an_old_id_is_reported_as_a_clash(
    legacy: sqlite3.Connection, conn: sqlite3.Connection
) -> None:
    conn.execute(
        "INSERT INTO analyses (id, record_id, device_sn, started_at, result) VALUES (7, 1, 'C', '', '{}')"
    )
    assert analyses.clashes(legacy, conn) == 1


def test_messages_are_imported_with_real_people_and_alerts_linked_to_analyses(
    legacy: sqlite3.Connection, conn: sqlite3.Connection, exported: list[export.Exported]
) -> None:
    cameras.add(conn, "CAM1", "Doorbell")
    bot = chat.bot_name(exported)
    ids = chat.member_ids(legacy, conn, exported, bot_id=77)
    links = chat.alert_links(legacy, exported)
    chat.copy(conn, exported, ids, links, bot)
    chat.copy(conn, exported, ids, links, bot)

    assert ids == {"Son of Anton": 77, "Contact name": 22} and links == {10: 7}
    alert, roundup, reply = messages.recent(conn)
    assert (alert["id"], alert["origin"], alert["analysis_id"]) == (-10, "camera", 7)
    assert (roundup["id"], roundup["origin"], roundup["analysis_id"]) == (-11, "chat", None)
    assert (reply["from"], reply["reply_to"], reply["origin"]) == ("Display name", -10, None)
