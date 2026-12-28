#!/bin/sh
# From your own machine: update the server to what is on GitHub and restart both services.
#   deploy/deploy.sh <ssh-host>
set -eu

ssh "$1" '
  set -eu
  sudo -u anton sh -c "cd /opt/son-of-anton && git pull --ff-only \
    && uv sync --frozen --no-dev && cd bridge && npm ci --omit=dev"
  install -m 644 /opt/son-of-anton/deploy/*.service /etc/systemd/system/
  systemctl daemon-reload
  systemctl restart son-of-anton-bridge son-of-anton
  sleep 5
  systemctl is-active son-of-anton-bridge son-of-anton
  sudo -u anton git -C /opt/son-of-anton log --oneline -1
'
