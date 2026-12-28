"""One-off: bring the old argus-ai history into the new database.

Reads three things: a copy of the old SQLite file, a Telegram chat export (HTML), and the
HomeBase's recording lists by way of the running bridge. Safe to run again: rows already
imported are left alone.

    uv run --env-file .env python -m scripts.migrate \\
        --legacy data/legacy/vid_analyser.db --export "path/to/ChatExport"
"""
