#!/usr/bin/env python3
"""
which_version.py — which commit is actually running on the server?

`/config` reports ENGINE_VERSION, which moves only on a release bump. Between bumps it
cannot tell one build from another: on 2026-09-09 it said 6.3.0 for a server running
`0abc51d` and for a working tree three commits ahead. So it answers "which release",
never "which build", and the question people actually ask is the second one.

This matches the md5 of the deployed engine against every commit that touched it.

LINE ENDINGS ARE THE TRAP. Git stores LF; the working tree and therefore the deploy
tarball are CRLF on Windows. Hashing `git show` output directly matches NOTHING and
reads as "the server is running something unknown" — which is alarming and wrong. Each
blob is converted to CRLF before hashing.

    python deploy/which_version.py                 # prints the ssh command to run
    python deploy/which_version.py <md5>           # identifies the commit

Longer term this should not be necessary: a build stamp written at bundle time and
returned by /config answers it in one request, with no ssh and no hashing.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = "root@SERVER_IP"
REMOTE = "/opt/pillot/app"
# The files worth identifying a build by: the engine, the app, and the two data files a
# deploy can silently leave stale.
TRACKED = [
    "pillot/rag_query.py",
    "webapp/backend/engine.py",
    "webapp/backend/app.py",
]


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True).stdout


def _crlf_md5(blob: bytes) -> str:
    """Hash as the server sees it: git stores LF, the tarball ships CRLF."""
    return hashlib.md5(blob.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()


def identify(md5: str, path: str) -> None:
    log = _git("log", "--format=%h@@%ci@@%s", "-40", "--", path).decode("utf-8", "replace")
    rows = []
    for line in log.strip().splitlines():
        c, when, subj = line.split("@@", 2)
        h = _crlf_md5(_git("show", f"{c}:{path}"))
        rows.append((c, when[:19], h, subj))

    hit = next((r for r in rows if r[2] == md5.lower()), None)
    local = hashlib.md5((ROOT / path).read_bytes()).hexdigest()
    head = rows[0] if rows else None

    print(f"\n{path}")
    print(f"  server md5   {md5.lower()}")
    print(f"  working tree {local}"
          + ("   (same as server — up to date)" if local == md5.lower() else ""))
    if hit:
        print(f"  DEPLOYED  ->  {hit[0]}  {hit[1]}  {hit[3][:60]}")
    else:
        print("  DEPLOYED  ->  NO MATCH. The server file is not any committed version —")
        print("                either a hand-edit on the server, or a build from a dirty tree.")
    if head and hit and head[0] != hit[0]:
        behind = [r for r in rows[:rows.index(hit)]]
        print(f"  BEHIND BY {len(behind)} commit(s) that touched this file:")
        for c, when, _, subj in behind:
            print(f"     {c}  {when}  {subj[:60]}")
    elif head and hit:
        print("  up to date with HEAD")


def main() -> int:
    if len(sys.argv) < 2:
        print("Run this on your machine, paste the md5 back in:\n")
        files = " ".join(f"{REMOTE}/{p}" for p in TRACKED)
        print(f'  ssh {SERVER} "md5sum {files}"\n')
        print("Then:\n")
        print("  python deploy/which_version.py <md5-of-rag_query> "
              "[<md5-of-engine.py> <md5-of-app.py>]")
        return 0
    for md5, path in zip(sys.argv[1:], TRACKED):
        identify(md5, path)
    print()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
