# Running locally

A local run uses the same Eufy account and the same cloud buckets as the server, so it can
interfere with it. These are the differences that keep the two apart.

## Rules

- Always use `.env.local`: `npm start` in `bridge/`, and `uv run --env-file .env.local ...`.
  `.env` is the server's file: edit it here and `deploy/deploy.sh` sends it to the server.
- Never copy `data/eufy-session.json` or `data/eufy-push.json` between machines.
- Stop the local bridge when you are done. It holds a live Eufy login while it runs.

## What must differ

| Setting | Server (`.env`) | Local (`.env.local`) | If they match |
| --- | --- | --- | --- |
| `EUFY_OPENUDID` | its own id | a different id | Eufy sends camera pushes only to the last one to log in; the other goes silent |
| `TELEGRAM_BOT_TOKEN` | the real bot | a test bot | the two fight over updates and each misses messages |
| `TELEGRAM_CHAT_ID` | the real group | a test group | test alerts reach the household |
| `PARKING_FEED_ENABLED` | `on` | `off` | local runs overwrite the published parking feed |
| `BACKUP_ENABLED` | `on` | `off` | a local database replaces the server's backup |

## What is shared

- **Eufy account and cameras.** Snapshots, live audio and talkback act on the real devices.
- **Logfire project.** Local traces land beside the server's; check the time before blaming the server.
- **Model key and bookings file.** Read-only, so harmless.

## What is separate

- **Database.** `data/argus.db` here is not the server's. Pausing, settings, prompts and memories
  changed locally do not change the server, and the reverse.
- **Bridge.** Each machine runs its own on localhost:3200.

## If the server stops sending alerts

Check Logfire for `queued` lines. If there are none, the server's bridge has lost its pushes,
usually to a local login with the same `EUFY_OPENUDID`. Restart it:

```sh
ssh <host> systemctl restart son-of-anton-bridge
```
