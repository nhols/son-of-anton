#!/bin/sh
# One-off, on the server as root: installs what the app needs and registers its two services.
# It starts nothing; deploy/deploy.sh sends the settings and starts the services. Before running
# it, add the server's deploy key to the GitHub repo (see docs/DEPLOY.md).
set -eu

REPO=${1:?usage: setup.sh git@github.com:OWNER/son-of-anton.git}
APP=/opt/son-of-anton

# Node 24 (Ubuntu ships 18), FFmpeg, and uv, which brings its own Python.
curl -fsSL https://deb.nodesource.com/setup_24.x | bash -
apt-get install -y nodejs ffmpeg git
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh

id anton >/dev/null 2>&1 || useradd --create-home --shell /bin/bash anton
install -d -o anton -g anton "$APP"
sudo -u anton git clone "$REPO" "$APP"
install -d -o anton -g anton -m 700 "$APP/data"

install -m 644 "$APP"/deploy/son-of-anton-bridge.service "$APP"/deploy/son-of-anton.service \
    /etc/systemd/system/
install -D -m 644 "$APP/deploy/journald.conf" /etc/systemd/journald.conf.d/son-of-anton.conf
systemctl daemon-reload
systemctl restart systemd-journald
systemctl enable son-of-anton-bridge son-of-anton

sudo -u anton sh -c "cd $APP && uv sync --frozen --no-dev && cd bridge && npm ci --omit=dev"
echo "Installed. From your own machine, fill in .env and run: deploy/deploy.sh <host>"
