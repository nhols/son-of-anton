# Son of Anton

One Python process, one thin Node Eufy bridge, one SQLite file.

- Look in `docs/` before you start: it holds tips on running locally and deploying.
- Keep it small. Prefer deleting code to adding it; propose plan changes explicitly.
- Small modules in nested packages, no monolithic files. Use what libraries provide before writing your own.
- Checks: `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pytest`.
- Tests need no real Eufy account, camera, Telegram bot or model key.
- Run locally with `.env.local`, always: `uv run --env-file .env.local ...`. `.env` is the server's file; never run locally with it.
- Nothing personal in code, tests or docs, ever: no names, addresses, places, plates, serials, chat ids, hostnames, time zones or household prompts. They live in the database (`settings`, `prompts`, `cameras`, `zones`, `memories`); code holds only generic defaults. Tests use roles ("Resident"), not names.
- Credentials, clips, databases and session files stay out of Git: `.env*`, `data/`, `runs/`.
- Never push unless the user's current message explicitly authorizes it.
