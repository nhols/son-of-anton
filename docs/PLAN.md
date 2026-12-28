# Plan

A doorbell camera agent that watches each clip, alerts when it matters, and chats in Telegram.

## Goals

- Low memory, low cost, low maintenance: one small VM.
- Fast, cheap, accurate video analysis.
- Operate everything by talking to the Telegram bot.

## Shape

```
Eufy HomeBase <-> Eufy bridge (Node) <-> Argus (one Python process) <-> Gemini, Telegram
                                              |
                                          argus.db (SQLite)  ->  Cloudflare R2
```

- **Eufy bridge (Node, tiny).** Exists only because the Eufy SDK is a Node library. Serves localhost HTTP:
  - `GET /events`: a line per new recording.
  - `POST /download`: writes the clip as an MP4 to a temp folder and returns the path.
- **Python process** with three parts:
  - **Video worker.** New recording -> skip if paused -> queue (one at a time) -> download -> analysis pipeline -> delete the MP4.
  - **Chat agent.** Telegram long polling -> one PydanticAI agent with recent history and tools.
  - **Scheduler.** Rows of cron + prompt; each run invokes the chat agent with that prompt.

## Video analysis pipeline

Three model calls per clip, in order:

| Step | Sees | Returns |
| --- | --- | --- |
| Parking agent | 5 stills with the parking-spot zone outlined in red | `status`, `plate`, `vehicle_description` |
| Scene agent | The whole clip, a reference frame with every zone outlined, and the parking result as fact | `events_description`, `ir_mode` |
| Notifier agent | The analysis as text, recent chat messages, timestamps | Sends the clip to Telegram with a caption, or declines with a reason |

- `status` is one of `occupied`, `vacant`, `car entering`, `car leaving`, `unknown`.
- A camera with no parking-spot zone skips the parking agent.
- Zones and prompts live in the database, per camera and per agent.

## Chat agent tools

- Search past analyses.
- Fetch a video from the HomeBase (same bridge download).
- Read and write memories.
- Edit system prompts.
- Add, list and delete schedules.

## Storage

SQLite tables: `settings`, `zones`, `prompts`, `analyses`, `cameras`, `members`, `messages`, `reactions`, `memories`, `schedules`.

Cloudflare R2 (free tier):

- **Backup.** A timed job uploads a snapshot of `argus.db` as one file. Restore by downloading it.
- **Parking feed.** `parking-observations/v1/<YYYY-MM>.json`, rewritten after each parking observation, as
  a list of (`id`, `observedAt`, `status`, `plate`, `vehicleDescription`).

## Left out on purpose

- Web server, domain, TLS, open ports (long polling instead of webhooks).
- Stored video (re-fetched from the HomeBase when needed).
- Polling or catch-up for missed events.
- Queues, brokers, a database server, Litestream.
- Streaming video between processes.

## Open questions

- Whether parking and scene can merge into one call without losing accuracy on the old eval cases.
- Frame rate and resolution that keep accuracy on the old flagged eval cases.
