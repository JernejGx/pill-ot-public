# Deploying Pill-ot

Target: a small x86 Ubuntu 24.04 VPS (e.g. Contabo Cloud VPS 10, 8 GB). Cloudflare in
front for TLS + DDoS. The whole app (backend + prebuilt ChromaDB + built frontend) ships
as one tarball; a setup script installs everything.

## Stage 2 — get the bundle onto the server
On your **local machine** (from the repo root), build the bundle:
```
bash deploy/bundle.sh          # -> writes pillot_deploy.tgz
```
Upload it (PowerShell), then untar on the server:
```
scp pillot_deploy.tgz root@SERVER_IP:/root/
ssh root@SERVER_IP
mkdir -p /opt/pillot/app && tar -xzf /root/pillot_deploy.tgz -C /opt/pillot/app
```

## Stage 3 — install & run (on the server)
```
bash /opt/pillot/app/deploy/setup_pillot.sh
```
It prompts once for the Anthropic API key (stored root-only in `/etc/pillot/pillot.env`),
installs Caddy + a Python 3.10 venv with the pinned deps, registers the `pillot` systemd
service, and serves the app over **HTTP on port 80**. First boot downloads the models
(~1–2 min). Verify:
```
journalctl -u pillot -f            # watch startup
curl -s http://127.0.0.1:8000/health
```
Then open `http://SERVER_IP/` in a browser — you should get the full app.

## Stage 4 — domain + HTTPS (Cloudflare)
1. In Cloudflare (pill-ot.com) → **DNS**: add an **A record** `@` → `SERVER_IP`, and
   `www` → `SERVER_IP`. Set them **Proxied** (orange cloud).
2. **SSL/TLS → Overview**: set mode to **Full (strict)**.
3. **SSL/TLS → Origin Server → Create Certificate** (accept defaults, 15 yr). Paste the
   two PEM blocks into the server:
   ```
   nano /etc/caddy/origin.crt   # paste the certificate
   nano /etc/caddy/origin.key   # paste the private key
   ```
4. Make the cert readable by the `caddy` user, then switch Caddy to the HTTPS config:
   ```
   chown caddy:caddy /etc/caddy/origin.crt /etc/caddy/origin.key
   chmod 640 /etc/caddy/origin.crt && chmod 600 /etc/caddy/origin.key
   cp /opt/pillot/app/deploy/Caddyfile.https /etc/caddy/Caddyfile
   systemctl restart caddy
   ```
5. Open `https://pill-ot.com`. Done.

## Updating later
**Backend or data change** — re-build the bundle locally, scp it up, then:
```
tar -xzf /root/pillot_deploy.tgz -C /opt/pillot/app
chown -R pillot:pillot /opt/pillot        # tar extracts as root; the service runs as pillot,
                                          # and ChromaDB must be able to write its SQLite locks
systemctl restart pillot
```
**Frontend only** (after `npm run build`) — much smaller. From your PC:
```
ssh root@SERVER_IP "rm -rf /opt/pillot/app/webapp/frontend/dist"
scp -r webapp/frontend/dist root@SERVER_IP:/opt/pillot/app/webapp/frontend/
ssh root@SERVER_IP "chmod -R a+rX /opt/pillot/app/webapp/frontend/dist"
```
The `chmod` is REQUIRED — scp can upload the dirs as root-only (`dr-x------`), which
Caddy (the `caddy` user) can't read, and the site 404s until you widen it.
Hard-refresh, and Purge Everything in Cloudflare cache if it looks stale.

## Ops
- Rate limits are **on** for the public (15/user/day + global breaker). Owner bypass:
  set `PILLOT_ADMIN_TOKEN=<secret>` in `/etc/pillot/pillot.env`, then in your browser set
  `localStorage.setItem('pillot_token','<secret>')` — you're uncapped, everyone else stays
  capped. `PILLOT_NO_LIMIT=1` disables caps for everyone (private instances only).
  See `MAINTENANCE.md` § Settings.
- Logs: `journalctl -u pillot -f`. Restart: `systemctl restart pillot`.
- Usage counts (no content) accumulate in `webapp/backend/stats.json`.
