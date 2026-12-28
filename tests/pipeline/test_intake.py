import asyncio
from pathlib import Path

from son_of_anton.eufy import Clip, NewClip, Recording
from son_of_anton.pipeline.intake import MAX_WAITING, Intake, ready_delays


def new(record_id: int) -> NewClip:
    return NewClip(record_id=record_id, device_sn="CAM1", day="20261228")


class FakeSource:
    """A HomeBase whose recordings finish after a set number of looks."""

    def __init__(self, looks_until_finished: int = 1) -> None:
        self.looks_until_finished = looks_until_finished
        self.looks = 0
        self.active = 0
        self.most_active = 0
        self.downloaded: list[int] = []

    async def recordings(self, day: str) -> list[Recording]:
        self.looks += 1
        finished = self.looks >= self.looks_until_finished
        return [
            Recording(
                record_id=record_id,
                device_sn="CAM1",
                start="2026-12-28 12:26:45",
                end="2026-12-28 12:27:00" if finished else "",
                frames=207 if finished else 0,
                write_status=1 if finished else 0,
            )
            for record_id in (1, 2, 3)
        ]

    async def download(self, day: str, record_id: int) -> Clip:
        self.active += 1
        self.most_active = max(self.most_active, self.active)
        await asyncio.sleep(0)
        self.active -= 1
        self.downloaded.append(record_id)
        return Clip(
            path=Path(f"/tmp/{record_id}.mp4"),
            record_id=record_id,
            device_sn="CAM1",
            start="2026-12-28 12:26:45",
            frames=207,
            missing_frames=0,
            duration_ms=14510,
        )


async def no_sleep(_: float) -> None:
    await asyncio.sleep(0)


async def drain(intake: Intake) -> None:
    worker = asyncio.create_task(intake.run())
    await intake.join()
    worker.cancel()


def make(source: FakeSource, paused: bool = False) -> tuple[Intake, list[int]]:
    handled: list[int] = []

    async def on_clip(clip: Clip) -> None:
        handled.append(clip.record_id)

    return Intake(source, lambda: paused, on_clip, sleep=no_sleep), handled


async def test_repeated_pushes_fetch_the_clip_once() -> None:
    source = FakeSource()
    intake, handled = make(source)
    assert [intake.offer(new(1)), intake.offer(new(1))] == [True, False]
    await drain(intake)
    assert handled == [1]


async def test_paused_clips_are_never_downloaded() -> None:
    source = FakeSource()
    intake, handled = make(source, paused=True)
    assert intake.offer(new(1)) is False
    await drain(intake)
    assert (handled, source.downloaded) == ([], [])


async def test_waits_until_the_recording_has_finished() -> None:
    source = FakeSource(looks_until_finished=3)
    intake, handled = make(source)
    intake.offer(new(1))
    await drain(intake)
    assert (source.looks, handled) == (3, [1])


async def test_gives_up_on_a_recording_that_never_finishes() -> None:
    source = FakeSource(looks_until_finished=10_000)
    intake, handled = make(source)
    intake.offer(new(1))
    await drain(intake)
    assert (handled, source.downloaded) == ([], [])


async def test_downloads_one_at_a_time_in_order() -> None:
    source = FakeSource()
    intake, handled = make(source)
    for record_id in (1, 2, 3):
        intake.offer(new(record_id))
    await drain(intake)
    assert (handled, source.most_active) == ([1, 2, 3], 1)


async def test_a_full_queue_drops_new_clips() -> None:
    intake, _ = make(FakeSource())
    accepted = [intake.offer(new(record_id)) for record_id in range(MAX_WAITING + 1)]
    assert accepted == [True] * MAX_WAITING + [False]


def test_ready_delays_back_off_then_stop_at_the_deadline() -> None:
    delays = list(ready_delays())
    assert delays[:5] == [1, 2, 4, 8, 8]
    assert 90 <= sum(delays) < 98
