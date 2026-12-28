"""Command line: run the app, pause or resume analysis, add a camera, or change a setting."""

import argparse
import asyncio

from son_of_anton import observability, storage
from son_of_anton.app import run
from son_of_anton.config import Settings
from son_of_anton.storage import cameras
from son_of_anton.storage import settings as switches


def main() -> None:
    parser = argparse.ArgumentParser(prog="son-of-anton")
    parser.add_argument(
        "command", nargs="?", default="run", choices=["run", "pause", "resume", "add-camera", "set"]
    )
    parser.add_argument("args", nargs="*", help="add-camera: serial, name. set: key, value")
    options = parser.parse_args()
    settings = Settings.from_env()

    if options.command == "run":
        observability.configure()
        asyncio.run(run(settings))
    elif options.command == "add-camera":
        device_sn, name = options.args
        cameras.add(storage.connect(settings.db_path), device_sn, name)
        print(f"watching {name} ({device_sn})")
    elif options.command == "set":
        key, value = options.args
        switches.put(storage.connect(settings.db_path), key, value)
        print(f"{key} = {value}")
    else:
        paused = options.command == "pause"
        switches.set_video_paused(storage.connect(settings.db_path), paused)
        print(f"video analysis {'paused' if paused else 'resumed'}")
