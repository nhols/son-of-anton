import json

import httpx

from son_of_anton.eufy import Bridge

ROW = {
    "recordId": 7,
    "deviceSn": "CAM1",
    "path": "/x/20261228122645.zxvideo",
    "start": "2026-12-28 12:26:45",
    "end": "2026-12-28 12:27:00",
    "timeZone": "+0000",
    "frames": 207,
    "writeStatus": 1,
}
CLIP = {
    "path": "/tmp/7.mp4",
    "recordId": 7,
    "deviceSn": "CAM1",
    "start": ROW["start"],
    "timeZone": "+0000",
    "frames": 207,
    "missingFrames": 0,
    "durationMs": 14510,
}


def handler(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/recordings":
        assert request.url.params["day"] == "20261228"
        return httpx.Response(200, json=[ROW, {**ROW, "recordId": 8, "end": "", "frames": 0}])
    if request.url.path == "/download":
        assert json.loads(request.content) == {"day": "20261228", "recordId": 7}
        return httpx.Response(200, json=CLIP)
    if request.url.path == "/events":
        return httpx.Response(200, text='\n{"deviceSn": "CAM1"}\n\n{"deviceSn": "CAM2"}\n')
    return httpx.Response(404)


def bridge() -> Bridge:
    return Bridge("http://bridge", transport=httpx.MockTransport(handler))


async def test_recordings_know_whether_they_are_finished() -> None:
    async with bridge() as b:
        done, recording = await b.recordings("20261228")
    assert (done.record_id, done.finished) == (7, True)
    assert recording.finished is False


async def test_download_returns_the_clip_on_disk() -> None:
    async with bridge() as b:
        clip = await b.download("20261228", 7)
    assert (clip.path.name, clip.duration_ms, clip.missing_frames) == ("7.mp4", 14510, 0)
    assert clip.started_at.isoformat() == "2026-12-28T12:26:45+00:00"


async def test_events_skip_heartbeats() -> None:
    async with bridge() as b:
        events = [event async for event in b.events_once()]
    assert [event["deviceSn"] for event in events] == ["CAM1", "CAM2"]
