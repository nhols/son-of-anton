"""One-off: copy zones and prompts from the old argus-ai config.json into the database.

uv run python scripts/import_legacy_config.py path/to/config.json CAMERA_SERIAL
"""

import json
import sys
from pathlib import Path

from son_of_anton import storage
from son_of_anton.config import Settings
from son_of_anton.storage import prompts, zones
from son_of_anton.video import Zone

# The old config stored colours as BGR triples.
COLORS = {
    (0, 0, 255): "red",
    (255, 0, 0): "blue",
    (0, 180, 0): "green",
    (0, 220, 220): "yellow",
    (255, 255, 255): "white",
    (0, 165, 255): "orange",
}
PROMPTS = {
    "video_analyser_sys_prompt": "scene",
    "notifier_sys_prompt": "notifier",
    "notifier_style": "style",  # how the chat agent and its scheduled jobs write
}
PARKING_LABEL = "User's parking spot"


def main(config_path: str, device_sn: str) -> None:
    config = json.loads(Path(config_path).read_text())
    conn = storage.connect(Settings.from_env().db_path)
    imported = [
        Zone(
            label=zone["label"],
            color=COLORS[tuple(zone["color"])],
            polygon=zone["polygon"],
            parking_spot=zone["label"] == PARKING_LABEL,
        )
        for zone in config["overlay"]["zones"]
    ]
    zones.replace(conn, device_sn, imported)
    for key, name in PROMPTS.items():
        if config.get(key):
            prompts.put(conn, name, config[key])
    # The old chat prompt opened by saying who the household is; its tool list no longer applies.
    household = (config.get("telegram_operator_sys_prompt") or "").strip().split("\n\n")[0]
    if household:
        prompts.put(conn, "household", household)
    print(f"imported {len(imported)} zones and prompts for {device_sn}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
