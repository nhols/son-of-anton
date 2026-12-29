import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from conftest import CAMERA, PATH, SPOT

from son_of_anton import clock, storage
from son_of_anton.storage import (
    analyses,
    cameras,
    database,
    members,
    memories,
    messages,
    prompts,
    pushes,
    schedules,
    settings,
    zones,
)
from son_of_anton.storage.backup import Backup


def test_video_pause_defaults_off_and_persists(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "argus.db"
    conn = storage.connect(path)
    assert settings.video_paused(conn) is False
    settings.set_video_paused(conn, True)
    assert settings.video_paused(storage.connect(path)) is True


def test_a_database_from_before_migrations_is_brought_up_to_date(tmp_path: Path) -> None:
    path = tmp_path / "argus.db"
    old = sqlite3.connect(path)
    old.executescript(database.ORIGINAL)
    old.execute(
        "INSERT INTO analyses (id, device_sn, started_at, result) VALUES (1, 'C', '', '{}')"
    )
    old.commit()
    old.close()

    analyses.not_alerted(storage.connect(path), 1, "Routine.")
    conn = storage.connect(path)

    assert analyses.search(conn)[0]["no_alert_reason"] == "Routine."
    assert conn.execute("PRAGMA user_version").fetchone() == (len(database.MIGRATIONS),)


def test_prompts_fall_back_to_the_default_until_set(conn: sqlite3.Connection) -> None:
    assert prompts.get(conn, "scene", "default") == "default"
    prompts.put(conn, "scene", "custom")
    assert prompts.get(conn, "scene", "default") == "custom"


def test_zones_are_kept_per_camera(conn: sqlite3.Connection) -> None:
    zones.replace(conn, CAMERA, [SPOT, PATH])
    zones.replace(conn, "OTHER", [PATH])
    assert zones.for_camera(conn, CAMERA) == [SPOT, PATH]
    zones.replace(conn, CAMERA, [PATH])
    assert zones.for_camera(conn, CAMERA) == [PATH]
    assert zones.for_camera(conn, "NOBODY") == []


def test_recent_messages_come_back_oldest_first(conn: sqlite3.Connection) -> None:
    members.remember(conn, 1, "Member A", None, False)
    for index, text in enumerate(("one", "two", "three"), start=1):
        messages.save(
            conn,
            messages.StoredMessage(
                id=index, sent_at=f"2026-12-28T12:0{index}", author_id=1, text=text
            ),
        )
    assert [message["text"] for message in messages.recent(conn, limit=2)] == ["two", "three"]


def test_messages_can_be_searched_by_text_author_and_time(conn: sqlite3.Connection) -> None:
    members.remember(conn, 1, "Member A", None, False)
    members.remember(conn, 2, "Member B", None, False)
    rows = [(1, 1, "09:00", "bins are out"), (2, 2, "10:00", "bins?"), (3, 2, "11:00", "thanks")]
    for message_id, author, time, text in rows:
        sent_at = f"2026-12-28T{time}"
        stored = messages.StoredMessage(id=message_id, sent_at=sent_at, author_id=author, text=text)
        messages.save(conn, stored)

    def ids(found: list[dict[str, Any]]) -> list[int]:
        return [message["id"] for message in found]

    assert ids(messages.search(conn, text="bins")) == [1, 2]
    assert ids(messages.search(conn, author="member b")) == [2, 3]
    assert ids(messages.search(conn, since="2026-12-28T09:30", until="2026-12-28T10:30")) == [2]


def test_analyses_can_be_searched_and_carry_the_camera_name(conn: sqlite3.Connection) -> None:
    cameras.add(conn, "CAM1", "Doorbell")
    rows = [(1, "CAM1", "09:00", "occupied", "white van"), (2, "CAM2", "10:00", "vacant", "a fox")]
    for row_id, camera, time, status, description in rows:
        result = {"events_description": description, "parking": {"status": status}}
        conn.execute(
            "INSERT INTO analyses (id, record_id, device_sn, started_at, result) "
            "VALUES (?, ?, ?, ?, ?)",
            (row_id, row_id * 10, camera, f"2026-12-28T{time}", json.dumps(result)),
        )

    def ids(found: list[dict[str, Any]]) -> list[int]:
        return [row["id"] for row in found]

    assert ids(analyses.search(conn)) == [2, 1]
    assert ids(analyses.search(conn, parking_status="occupied")) == [1]
    assert ids(analyses.search(conn, text="van")) == [1]
    assert ids(analyses.search(conn, camera="Doorbell")) == [1]
    assert ids(analyses.search(conn, since="2026-12-28T09:30")) == [2]
    (van,) = analyses.search(conn, analysis_id=1)
    assert (van["camera"], van["record_id"]) == ("Doorbell", 10)
    assert van["events_description"] == "white van"
    assert cameras.watched(conn, "CAM1") and not cameras.watched(conn, "CAM2")


def test_a_timed_pause_carries_its_reason_and_ends_by_itself(conn: sqlite3.Connection) -> None:
    noon = datetime(2026, 12, 28, 12, tzinfo=UTC)
    settings.set_video_paused(conn, True, until=noon + timedelta(hours=2), reason="builders")

    assert settings.pause(conn, noon) == settings.Pause(noon + timedelta(hours=2), "builders")
    assert settings.pause(conn, noon + timedelta(hours=3)) is None

    settings.set_video_paused(conn, True)
    assert settings.pause(conn, noon + timedelta(days=99)) == settings.Pause(None, None)
    settings.set_video_paused(conn, False)
    assert settings.pause(conn) is None


def test_memories_expire_are_capped_and_are_described_to_the_agents(
    conn: sqlite3.Connection,
) -> None:
    noon = datetime(2026, 12, 28, 12, tzinfo=UTC)
    kept = memories.add(conn, "The red hatchback belongs to a relative.", now=noon)
    memories.add(conn, "Builders on site.", until=noon + timedelta(days=2), now=noon)

    assert memories.described(conn, noon) == (
        "Things the household has asked you to keep in mind:\n"
        f"- [{kept}] The red hatchback belongs to a relative.\n"
        "- [2] Builders on site. (until Wed 30 Dec 2026 12:00)"
    )
    assert [m["id"] for m in memories.current(conn, noon + timedelta(days=3))] == [kept]

    with pytest.raises(ValueError, match="1 to 300"):
        memories.add(conn, "x" * 301, now=noon)
    for _ in range(memories.MAX_COUNT - 2):
        memories.add(conn, "filler", now=noon)
    with pytest.raises(ValueError, match="Forget one first"):
        memories.add(conn, "one too many", now=noon)
    assert memories.remove(conn, kept) and not memories.remove(conn, kept)


def test_a_job_is_handed_out_once_per_slot_and_not_when_long_overdue(
    conn: sqlite3.Connection,
) -> None:
    monday = datetime(2026, 12, 28, 12, tzinfo=clock.LOCAL)
    job_id, following = schedules.put(conn, "roundup", "Summarise the week.", "0 22 * * 0", monday)
    assert following == datetime(2027, 1, 3, 22, tzinfo=clock.LOCAL)

    assert schedules.take_due(conn, following - timedelta(minutes=1)) == []
    assert [job.id for job in schedules.take_due(conn, following + timedelta(seconds=5))] == [
        job_id
    ]
    assert schedules.take_due(conn, following + timedelta(minutes=1)) == []

    # Down for a fortnight: the missed runs are dropped, and the next one is on time.
    assert schedules.take_due(conn, following + timedelta(days=15)) == []
    assert len(schedules.take_due(conn, following + timedelta(days=21, seconds=5))) == 1

    # A slot missed by a few hours is still run, once.
    schedules.put(conn, "bins", "Remind about bins.", "0 */2 * * *", monday)
    assert [job.name for job in schedules.take_due(conn, monday + timedelta(hours=5))] == ["bins"]
    assert schedules.take_due(conn, monday + timedelta(hours=5, minutes=1)) == []


def test_a_bad_or_too_frequent_cron_is_refused(conn: sqlite3.Connection) -> None:
    now = datetime(2026, 12, 28, 12, tzinfo=clock.LOCAL)
    with pytest.raises(ValueError, match="not a valid five-field cron"):
        schedules.put(conn, "x", "p", "every sunday", now)
    with pytest.raises(ValueError, match="at most every 15 minutes"):
        schedules.put(conn, "x", "p", "* * * * *", now)
    assert schedules.every(conn) == []


async def test_the_backup_is_a_whole_database_taken_once_a_day_after_three(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    memories.add(conn, "kept")
    written: dict[str, bytes] = {}
    backup = Backup(written.__setitem__)
    monday = datetime(2026, 12, 28, tzinfo=clock.LOCAL)

    assert not await backup.run_if_due(conn, monday.replace(hour=2))
    assert await backup.run_if_due(conn, monday.replace(hour=3, minute=1))
    assert not await backup.run_if_due(conn, monday.replace(hour=9))
    assert await backup.run_if_due(conn, monday + timedelta(days=1, hours=4))

    assert sorted(written) == ["argus-mon.db", "argus-tue.db"]
    (tmp_path / "restored.db").write_bytes(written["argus-mon.db"])
    restored = sqlite3.connect(tmp_path / "restored.db")
    assert restored.execute("SELECT text FROM memories").fetchall() == [("kept",)]


def test_every_push_is_kept_as_it_arrived(conn: sqlite3.Connection) -> None:
    payload = {"record_id": 39, "file_path": "/hdd/20261228122645/20261228122645.zxvideo"}
    pushes.save(
        conn,
        {
            "receivedAt": "2026-12-28T12:26:50.000Z",
            "deviceSn": CAMERA,
            "eventType": 3101,
            "eventName": "MOTION_DETECTION",
            "payload": payload,
        },
    )
    pushes.save(conn, {"payload": {"device_sn": CAMERA}})

    rows = conn.execute(
        "SELECT received_at, device_sn, event_type, event_name, record_id, payload FROM pushes"
    ).fetchall()
    assert rows[0][:5] == ("2026-12-28T12:26:50.000Z", CAMERA, 3101, "MOTION_DETECTION", 39)
    assert json.loads(rows[0][5]) == payload
    assert rows[1][0] and rows[1][1:5] == (CAMERA, None, None, None)
