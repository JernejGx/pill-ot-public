---
name: deploy
description: Ship the current release to pill-ot.com — check it is ready, build the frontend and bundle, keep the live build as a rollback, unpack and restart on the server, verify, and record it as LIVE. Use when the owner says "deploy", "ship it", "put it live" or "/deploy". Run /release first.
---

# /deploy — ship a release to pill-ot.com

Server: `root@SERVER_IP` (Contabo, Ubuntu 24.04), app in `/opt/pillot/app`, venv
`/opt/pillot/venv`, service `pillot`, secrets `/etc/pillot/pillot.env`. Cloudflare is in front.

This changes the live product. **Show the owner the plan (version, commit, rollback name) and
wait for "go" before step 4.** Runs on the owner's PC only: it needs the local `data/` folder.
In Windows PowerShell 5.1 `&&` does not work between local commands (use `;` or separate
calls); inside a quoted `ssh "…"` string it is fine — that runs on the server.

## 1. Ready?

- `git status` — the tree is committed; the newest `RELEASES.md` entry is the version being shipped,
  and `ENGINE_VERSION` / `webapp/frontend/package.json` match it.
- `python eval/run_all.py --static` — fully green.
- The gate ran for this release (its run is named in the entry's "Measured"). If not, run it
  (see /release step 5) and stop on a turn at 0.
- **New Python requirement?** `git diff <previous live commit> HEAD -- webapp/backend/requirements.txt deploy/requirements-server.txt`.
  Anything added must be installed on the server in step 5 — a redeploy unpacks, it never installs.
- **New setting?** If the release needs a new line in `/etc/pillot/pillot.env`, tell the owner;
  never write secrets into the repo or the chat.

## 2. Find what is live now (it becomes the rollback)

```
ssh root@SERVER_IP "cat /opt/pillot/app/webapp/backend/_build.json; ls -d /opt/pillot/app_*"
```

The live version is the "Previous live build" of the new entry; confirm against `_build.json`.

## 3. Build

```
python deploy/build_included_v1_0.py
python pipeline/review/build_corpus_viewer_v1_0.py --public --out webapp/frontend/public/corpus_data.json
cd webapp/frontend; npm run build; cd ../..
bash deploy/bundle.sh                    # writes deploy/pillot_deploy.tgz, stamps _build.json
```

`bundle.sh` prints `DIRTY TREE` if shipped files are uncommitted — stop and commit first.
Run it with **Git Bash** (`"C:\Program Files\Gitinash.exe"`, or the Bash tool), never plain
`bash` from PowerShell: that is WSL, whose git calls this clean OneDrive tree DIRTY and whose tar
stops with "file changed as we read it" (2026-11-07). The server `ssh` works from PowerShell only.

## 4. Ship — after the owner's "go"

```
scp deploy/pillot_deploy.tgz root@SERVER_IP:/root/
ssh root@SERVER_IP "cp -a /opt/pillot/app /opt/pillot/app_<live version> && tar -xzf /root/pillot_deploy.tgz -C /opt/pillot/app && chown -R pillot:pillot /opt/pillot && chmod -R a+rX /opt/pillot/app/webapp/frontend/dist"
```

- The `cp -a` keeps the live build as `/opt/pillot/app_<live version>` — the rollback. If that
  folder already exists, stop and ask.
- The `chown` is required: ChromaDB needs write access to its SQLite files.

## 5. Install (only if step 1 found a new requirement), then restart

```
ssh root@SERVER_IP "uv pip install --python /opt/pillot/venv/bin/python <package>==<version>"
ssh root@SERVER_IP "systemctl restart pillot; sleep 15; systemctl is-active pillot"
```

**Pill-ot Stats** (`stats.pill-ot.com`, service `pillot-stats`, port 8792) ships in the same
bundle. Once it is live (first deploy: `deploy/MAINTENANCE.md` "Pill-ot Stats"), build its page
before step 3 (`cd webapp/stats/frontend; npm run build; cd ../../..`) and restart it here too:
`systemctl restart pillot-stats; systemctl is-active pillot-stats`; then
`curl -s localhost:8792/api/health` shows its version.

## 6. Verify

```
ssh root@SERVER_IP "curl -s localhost:8000/config | head -c 600; echo; cat /opt/pillot/app/webapp/backend/_build.json; journalctl -u pillot -n 20 --no-pager"
```

- `/config` reports the new version, `_build.json` the commit just bundled, `dirty: false`.
- The data arrived: `/config`'s corpus counts are constants in the code, so count the shipped
  files themselves and compare with the local ones (8.2.0: 24,137 general-guidance passages,
  43,105 vectors per model):
  ```
  ssh root@SERVER_IP "wc -l /opt/pillot/app/data/general_guidances/corpus/chunks.jsonl; ls -l /opt/pillot/app/data/emb_cmp/openai/vecs.npy /opt/pillot/app/data/emb_cmp/voyage/vecs.npy"
  ```
  `wc -l` counts newlines, so one fewer than the passages is right (8.2.0: 24136); the
  `.npy` sizes match the local files byte for byte (8.2.0: 176,558,208 each).
- No traceback in the log. A clean `/config` is not enough: a lazy import can still break
  every `/chat` — ask the owner to put real questions to pill-ot.com and check each answers
  with citations, and that the Search and Lists panel loads. One question per feature the
  release added; for 8.2.0: an ICH question ("Under ICH Q1A(R2), what storage conditions
  apply to a drug product in the general case?", cites Q1A: 25°C/60% RH long-term, 40°C/75%
  RH accelerated), a brand ("What PK study does FDA recommend for generic Lupron Depot?",
  answers for the two Lupron Depot guidances, does not ask), and the "Guidances from" chips
  (ICH only: cites no FDA-only guidance).
- If the frontend changed and the owner sees the old one: Cloudflare → Caching → Purge Everything.

**Rollback** (if anything is wrong):
```
ssh root@SERVER_IP "rm -rf /opt/pillot/app && cp -a /opt/pillot/app_<live version> /opt/pillot/app && systemctl restart pillot"
```

## 7. Record it

- `docs/SESSION_HANDOFF.md`: top heading → `# <date> — <new> LIVE (`<commit>`)`; add
  "`<old>` kept on the server as `/opt/pillot/app_<old>`" and any extra server step taken.
- Commit `<new> LIVE (<commit>, deployed <date>)`. Push when the owner says so.
- Rollback folders pile up (~200 MB each). When more than three exist, list them and offer to
  remove the oldest — only with the owner's yes.
- Optional, ask first: `python deploy/export_public.py` to bring the public repo up to date.
