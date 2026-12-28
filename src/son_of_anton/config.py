"""Settings read from the environment."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    bridge_url: str = "http://127.0.0.1:3200"
    db_path: Path = Path("data/argus.db")
    model: str = "google:gemini-3.1-flash-lite"
    chat_model: str = "google:gemini-helium"
    telegram_token: str = ""
    telegram_chat_id: str = ""
    bookings_bucket: str = ""
    bookings_key: str = "bookings.json"
    feed_enabled: bool = False  # the parking feed stays off until switched on
    feed_bucket: str = ""
    feed_prefix: str = "parking-observations/v1"
    backup_enabled: bool = False  # nightly database backup, into the feed's bucket
    r2_endpoint: str = ""
    r2_key_id: str = ""
    r2_secret: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            bridge_url=os.getenv("BRIDGE_URL", cls.bridge_url),
            db_path=Path(os.getenv("ARGUS_DB", str(cls.db_path))),
            model=os.getenv("ARGUS_MODEL", cls.model),
            chat_model=os.getenv("ARGUS_CHAT_MODEL", cls.chat_model),
            telegram_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
            bookings_bucket=os.getenv("BOOKINGS_S3_BUCKET", ""),
            bookings_key=os.getenv("BOOKINGS_S3_KEY", cls.bookings_key),
            feed_enabled=os.getenv("PARKING_FEED_ENABLED", "").lower() in ("1", "true", "on"),
            feed_bucket=os.getenv("PARKING_FEED_R2_BUCKET", ""),
            feed_prefix=os.getenv("PARKING_FEED_R2_PREFIX", cls.feed_prefix),
            backup_enabled=os.getenv("BACKUP_ENABLED", "").lower() in ("1", "true", "on"),
            r2_endpoint=os.getenv("PARKING_FEED_R2_ENDPOINT_URL", ""),
            r2_key_id=os.getenv("PARKING_FEED_R2_ACCESS_KEY_ID", ""),
            r2_secret=os.getenv("PARKING_FEED_R2_SECRET_ACCESS_KEY", ""),
        )
