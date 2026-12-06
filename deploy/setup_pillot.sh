#!/usr/bin/env bash
# ==========================================================================
# Pill-ot server setup — Ubuntu 24.04, x86.
# Run as root AFTER untarring the deploy bundle to /opt/pillot/app:
#     bash /opt/pillot/app/deploy/setup_pillot.sh
# Safe to re-run.
# ==========================================================================
set -euo pipefail

APP=/opt/pillot/app
VENV=/opt/pillot/venv
ENVFILE=/etc/pillot/pillot.env
export UV_PYTHON_INSTALL_DIR=/opt/pillot/python   # shared, readable by the pillot user
export UV_CACHE_DIR=/opt/pillot/uvcache

echo "==== Pill-ot setup ===="

# --- 1. API key (prompt once; stored root-only, never in git) ---------------
mkdir -p /etc/pillot
if [ ! -s "$ENVFILE" ]; then
  read -rsp "Paste your Anthropic API key (sk-ant-...): " KEY; echo
  printf 'CLAUDE_API_KEY=%s\nPILLOT_ORIGINS=https://pill-ot.com,https://www.pill-ot.com\n' "$KEY" > "$ENVFILE"
  chmod 600 "$ENVFILE"
  echo "  wrote $ENVFILE"
else
  echo "  $ENVFILE already exists — keeping it"
fi

# --- 2. system packages -----------------------------------------------------
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y curl ufw gpg debian-keyring debian-archive-keyring apt-transport-https ca-certificates

# --- 3. Caddy (official apt repo) -------------------------------------------
if ! command -v caddy >/dev/null 2>&1; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
    | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
    | tee /etc/apt/sources.list.d/caddy-stable.list >/dev/null
  apt-get update -y
  apt-get install -y caddy
fi

# --- 4. app user ------------------------------------------------------------
id pillot >/dev/null 2>&1 || useradd --system --home /opt/pillot --shell /usr/sbin/nologin pillot

# --- 5. uv + Python 3.10 venv + deps ---------------------------------------
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh
fi
uv venv --python 3.10 "$VENV"
# torch is no longer installed (8.5.0): nothing imports it since 8.2.3.
echo "  installing the rest ..."
uv pip install --python "$VENV/bin/python" -r "$APP/deploy/requirements-server.txt"

# --- 6. permissions (venv, python, HF model cache all under /opt/pillot) -----
chown -R pillot:pillot /opt/pillot

# --- 7. systemd service -----------------------------------------------------
cp "$APP/deploy/pillot.service" /etc/systemd/system/pillot.service
systemctl daemon-reload
systemctl enable pillot
systemctl restart pillot

# --- 8. Caddy: HTTP first (test by IP); switch to HTTPS after DNS ------------
cp "$APP/deploy/Caddyfile.http" /etc/caddy/Caddyfile
systemctl restart caddy

# --- 9. firewall ------------------------------------------------------------
ufw allow OpenSSH   >/dev/null 2>&1 || true
ufw allow 80/tcp    >/dev/null 2>&1 || true
ufw allow 443/tcp   >/dev/null 2>&1 || true
yes | ufw enable    >/dev/null 2>&1 || true

echo
echo "==== done ===="
echo "The backend downloads models + loads on first start (~1-2 min)."
echo "Watch it:   journalctl -u pillot -f      (Ctrl-C to stop watching)"
echo "Health:     curl -s http://127.0.0.1:8000/health"
echo "Open:       http://<THIS_SERVER_IP>/"
