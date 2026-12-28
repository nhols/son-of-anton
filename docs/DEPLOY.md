# Deployment

One small server (1 GB is plenty; `<host>` below is its ssh name), no Docker. Two systemd services
run as the user `anton` from `/opt/son-of-anton`:

| Service | What it runs | Logs |
| --- | --- | --- |
| `son-of-anton-bridge` | `bridge/server.mjs` on Node, localhost:3200 | `journalctl -u son-of-anton-bridge -f` |
| `son-of-anton` | the Python app | Logfire, and `journalctl -u son-of-anton -f` |

systemd starts both at boot and restarts either if it dies. No ports are open to the internet.
Everything that must survive is in `/opt/son-of-anton/.env` and `/opt/son-of-anton/data/`.

## Everyday deploy

Push to GitHub, then from your machine:

```sh
deploy/deploy.sh <host>
```

It pulls on the server, installs any new libraries, restarts both services and prints whether
they are running. The app is down for a few seconds.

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

## Not covered yet

- Database backup. `data/argus.db` lives only on the server until the nightly copy to R2 exists.
