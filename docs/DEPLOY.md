# Deployment

One small server (1 GB is plenty; `<host>` below is its ssh name), no Docker. Two systemd services
run as the user `anton` from `/opt/son-of-anton`:

| Service | What it runs | Logs |
| --- | --- | --- |
| `son-of-anton-bridge` | `bridge/server.mjs` on Node, localhost:3200 | `journalctl -u son-of-anton-bridge -f` |
| `son-of-anton` | the Python app | Logfire, and `journalctl -u son-of-anton -f` |

systemd starts both at boot and restarts either if it dies. No ports are open to the internet.

What lives where:

| | Source of truth | How it reaches the server |
| --- | --- | --- |
| Code | GitHub `main` | `deploy.sh` pulls it |
| Settings | `.env` on your machine (not in Git) | `deploy.sh` copies it to `/opt/son-of-anton/.env` |
| Data | `/opt/son-of-anton/data/` on the server | never copied; backed up nightly to R2 |

## Everyday deploy

1. Push to `main`.
2. If a setting changed, edit `.env` here. Never edit it on the server: the next deploy replaces it.
3. Run:

   ```sh
   deploy/deploy.sh <host>
   ```

The script, in order:

1. Refuses if your checkout is not `origin/main`, so unpushed work is not silently left out.
2. Refuses if `.env` lacks a setting listed in `.env.example`, or has no `EUFY_OPENUDID`.
3. Copies `.env` to the server, readable only by `anton`.
4. Pulls, installs any new libraries and restarts both services.
5. Waits for the bridge to log in to Eufy and report `push connected`. If it does not within a
   minute, the deploy fails and prints the bridge's log.

The app is down for a few seconds. A new setting therefore needs three things: a line in
`.env.example`, a value in `.env`, and a value in `.env.local` (see [LOCAL.md](LOCAL.md) for
which must differ).

## First-time setup

1. **Deploy key.** The repo is private, so give the server read-only access:

   ```sh
   ssh <host> 'useradd --create-home --shell /bin/bash anton; sudo -u anton ssh-keygen -t ed25519 -N "" -f /home/anton/.ssh/id_ed25519 -q; cat /home/anton/.ssh/id_ed25519.pub'
   ```

   Add the printed key on GitHub under the repo's Settings → Deploy keys (leave write access
   off).

2. **Install.**

   ```sh
   scp deploy/setup.sh <host>:/tmp/ && ssh <host> 'sh /tmp/setup.sh git@github.com:OWNER/son-of-anton.git'
   ```

   This installs Node 24, FFmpeg and uv, clones the repo, and registers the services. It does
   not start them, and it leaves the old Docker stack alone.

3. **Settings and first start.** Copy `.env.example` to `.env`, fill it in, and deploy:

   ```sh
   deploy/deploy.sh <host>
   ```

   The bridge creates its Eufy login in `data/` on first start. Do not copy `data/eufy-*.json`
   from another machine.
