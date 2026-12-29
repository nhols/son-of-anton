import json
import sqlite3
from collections.abc import Mapping
from pathlib import Path

from conftest import CAMERA, PATH, SPOT
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from son_of_anton.eufy import Clip
from son_of_anton.justpark import Bookings, Feed
from son_of_anton.pipeline.run import Pipeline
from son_of_anton.storage import memories, prompts, zones

PARKING = {"status": "occupied", "plate": "AB12 CDE", "vehicle_description": "a white SUV"}
SCENE = {"ir_mode": False, "events_description": "A white SUV is parked in the spot."}


class FakeModel:
    """Plays all three agents, answering each by its output tool, and records what it was sent."""

    def __init__(self, notify: bool) -> None:
        self.notify = notify
        self.calls: list[tuple[str, str]] = []
        self.model = FunctionModel(self.respond)

    def respond(self, history: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        tools = {tool.name: tool for tool in info.output_tools}
        fields = {
            name: set(tool.parameters_json_schema["properties"]) for name, tool in tools.items()
        }
        self.calls.append((info.instructions or "", str(history[-1])))

        def call(wanted: set[str], args: Mapping[str, object]) -> ModelResponse:
            name = next(name for name, props in fields.items() if props == wanted)
            return ModelResponse(parts=[ToolCallPart(name, json.dumps(args))])

        if any("status" in props for props in fields.values()):
            return call(set(PARKING), PARKING)
        if any("ir_mode" in props for props in fields.values()):
            return call(set(SCENE), SCENE)
        if self.notify:
            return call({"caption"}, {"caption": "A white SUV has parked in your spot."})
        return call({"explanation"}, {"explanation": "Routine."})


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[tuple[Path, str, str, int | None]] = []

    async def send_video(
        self, video: Path, caption: str, *, origin: str, analysis_id: int | None = None
    ) -> None:
        self.sent.append((video, caption, origin, analysis_id))


async def test_a_notable_clip_is_analysed_saved_and_sent(
    conn: sqlite3.Connection, clip: Clip
) -> None:
    zones.replace(conn, CAMERA, [SPOT, PATH])
    prompts.put(conn, "scene", "Custom scene prompt.")
    fake, sender = FakeModel(notify=True), FakeSender()

    bookings = Bookings(
        lambda: (
            b'[{"start_date": "2026-12-28T08:00:00Z", "end_date": '
            b'"2026-12-28T18:00:00Z", "driver": {"data": {"name": "The driver"}}}]'
        )
    )

    memories.add(conn, "The white SUV is the neighbour's.")
    conn.execute(
        "INSERT INTO members (id, name, is_bot) VALUES (77, 'Anton', 1), (2, 'Resident', 0)"
    )
    conn.execute(
        "INSERT INTO messages (id, sent_at, author_id, origin, text) VALUES "
        "(1, '2026-12-27T09:00', 77, 'camera', 'Van in spot.'), "
        "(2, '2026-12-27T10:00', 2, NULL, 'anyone home?')"
    )
    published: dict[str, bytes] = {}
    feed = Feed(published.__setitem__)

    result = await Pipeline(conn, fake.model, sender, bookings, feed).process(clip)

    assert result.parking is not None and result.parking.plate == "AB12 CDE"
    assert sender.sent == [(clip.path, "A white SUV has parked in your spot.", "camera", 1)]
    saved = conn.execute("SELECT record_id, device_sn, result FROM analyses").fetchall()
    assert [(row[0], row[1]) for row in saved] == [(7, CAMERA)]
    assert conn.execute("SELECT no_alert_reason FROM analyses").fetchall() == [(None,)]
    assert json.loads(saved[0][2])["parking"] == PARKING

    parking, scene, notifier = fake.calls
    assert "parking-space inspection specialist" in parking[0]
    assert "Custom scene prompt." in scene[0] and "AB12 CDE" in scene[0]
    assert "A white SUV is parked in the spot." in notifier[1]
    assert "Bookings for the parking spot today" in notifier[0] and "The driver" in notifier[0]
    assert "Bookings" not in scene[0]
    assert "The white SUV is the neighbour's." in notifier[0]
    assert "sent to the user:\n- 2026-12-27T09:00: Van in spot." in notifier[0]
    assert "anyone home?" not in notifier[0]
    (observation,) = json.loads(published["2026-12.json"])["observations"]
    assert (observation["id"], observation["plate"]) == (1, "AB12 CDE")


async def test_a_routine_clip_is_saved_but_not_sent(conn: sqlite3.Connection, clip: Clip) -> None:
    zones.replace(conn, CAMERA, [SPOT])
    fake, sender = FakeModel(notify=False), FakeSender()

    await Pipeline(conn, fake.model, sender).process(clip)

    assert sender.sent == []
    assert conn.execute("SELECT no_alert_reason FROM analyses").fetchall() == [("Routine.",)]


async def test_a_camera_without_a_parking_spot_skips_the_parking_agent(
    conn: sqlite3.Connection, clip: Clip
) -> None:
    fake = FakeModel(notify=False)

    result = await Pipeline(conn, fake.model).process(clip)

    assert result.parking is None
    assert len(fake.calls) == 2
