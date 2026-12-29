#!/bin/sh
# From your own machine: send the server its settings, update it to what is on GitHub, restart
# both services and check that the bridge is receiving pushes again.
#   deploy/deploy.sh <ssh-host>
set -eu

HOST=${1:?usage: deploy/deploy.sh <ssh-host>}
APP=/opt/son-of-anton
cd "$(dirname "$0")/.."

# The server runs GitHub's main, so anything not pushed would be silently left out.
git fetch --quiet origin main
if [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ]; then
  echo "HEAD is not origin/main: push (or check out main) before deploying." >&2
  exit 1
fi

# .env here is the server's settings file. Every setting in .env.example must be in it.
[ -f .env ] || { echo "No .env: copy .env.example and fill it in." >&2; exit 1; }
for key in $(sed -n 's/^\([A-Z0-9_]*\)=.*/\1/p' .env.example); do
  grep -q "^$key=" .env || { echo ".env has no $key (see .env.example)." >&2; exit 1; }
done
grep -q '^EUFY_OPENUDID=.' .env || { echo ".env needs a value for EUFY_OPENUDID." >&2; exit 1; }

ssh "$HOST" "install -o anton -g anton -m 600 /dev/stdin $APP/.env" < .env

ssh "$HOST" '
  set -eu
  sudo -u anton sh -c "cd /opt/son-of-anton && git pull --ff-only \
    && uv sync --frozen --no-dev && cd bridge && npm ci --omit=dev"
  install -m 644 /opt/son-of-anton/deploy/*.service /etc/systemd/system/
  systemctl daemon-reload
  since=$(date "+%Y-%m-%d %H:%M:%S")
  systemctl restart son-of-anton-bridge son-of-anton

  # Running is not enough: the bridge must have logged in to Eufy and connected for pushes.
  bridge_log() { journalctl -u son-of-anton-bridge --since "$since" --no-pager -o cat; }
  tries=0
  until bridge_log | grep -q "push connected"; do
    tries=$((tries + 1))
    if [ "$tries" -gt 20 ]; then
      echo "The bridge did not connect for pushes. Its log since the restart:" >&2
      bridge_log | tail -20 >&2
      exit 1
    fi
    sleep 3
  done
  systemctl is-active son-of-anton-bridge son-of-anton
  echo "Deployed, bridge connected for pushes:"
  sudo -u anton git -C /opt/son-of-anton log --oneline -1
'
