# Son of Anton

A small home-camera agent. It analyses each doorbell clip, alerts a Telegram group when it
matters, and chats there with tools for history, clips, memories, recurring jobs and pausing.

One Python process, one thin Node bridge to Eufy, one SQLite file.

## Run locally

Copy `.env.example` to `.env.local` and fill it in. A local run shares the Eufy account with
the server: read [docs/LOCAL.md](docs/LOCAL.md) first.

```sh
cd bridge && npm ci && npm start                 # Eufy bridge on localhost:3200
uv sync
uv run --env-file .env.local son-of-anton        # the app
```

Household settings live in the database, not in code:

```sh
uv run --env-file .env.local son-of-anton add-camera <serial> <name>   # only listed cameras are analysed
uv run --env-file .env.local son-of-anton set timezone <Area/City>     # default UTC
uv run --env-file .env.local son-of-anton pause                        # or: resume
```

Prompts, zones, memories and schedules are database rows too; the code holds generic defaults.

## Checks

```sh
uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run pytest
```

## Layout

```
bridge/              Node service: the only code that talks to Eufy
src/son_of_anton/
  eufy/              bridge client
  pipeline/          intake queue, parking and scene analysis, notifier
  agent/             chat agent, its session and tools
  telegram/          listener, recorder, sender
  storage/           SQLite, one module per table; backup
  justpark/          bookings in, parking feed out
  video/             zones, FFmpeg frames
  scheduler.py       recurring jobs and the nightly backup
scripts/migrate/     one-off import from the previous app
deploy/              systemd units, setup and deploy scripts
```

## Deploy

Two systemd services on one small server: [docs/DEPLOY.md](docs/DEPLOY.md).
