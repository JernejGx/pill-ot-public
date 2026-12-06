#!/usr/bin/env python3
"""
pre_commit_check.py — Claude Code PreToolUse hook: three checks before any `git commit`.

Wired in .claude/settings.json on every Bash call; anything that is not a commit exits at
once. A failed check exits 2, which blocks the commit and hands the message to Claude.

1. SECRETS. On 2026-10-24 a server password was found committed in
   `docs/deploying commands.txt`, where it had sat for weeks. Git keeps it in history even
   after the file is fixed, so the only real defence is never committing it. Scans the lines
   the commit would add, and refuses key files by name. A genuine false positive: put
   `secret-scan: allow` on that line.

2. STATIC TIER (`eval/run_all.py --static`). Runs only where the corpus data is present
   (the owner's PC) — a cloud session has the repo without `data/`, and the tier cannot
   pass there. Skipped for commits that touch only docs, and when `eval/reports/last_static.json`
   holds a green run that started after every file in the commit was saved.

3. RELEASE RECORD. A commit that bumps ENGINE_VERSION or adds a RELEASES.md heading must
   also update docs/SESSION_HANDOFF.md, which is what the next session reads first.

Standard library only: it runs under whatever `python` the hook finds.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
MEWPDF = Path(r"C:\Users\<user>\.conda\envs\mewpdf\python.exe")
DATA_MARKER = ROOT / "data" / "index" / "psg_index.json"

COMMIT_RE = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+)*\s+commit\b")
ALLOW = "secret-scan: allow"

SECRET_PATTERNS = [
    ("Anthropic key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}")),
    ("OpenAI key", re.compile(r"\bsk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{32,}")),
    ("Voyage key", re.compile(r"\bpa-[A-Za-z0-9_\-]{30,}")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghs|ghu)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}")),
    ("AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----")),
    ("credential assignment", re.compile(
        r"(?i)\b[A-Z0-9_]*(?:API_KEY|ADMIN_KEY|SECRET|TOKEN|PASSWORD|PASSWD)\b\s*[=:]\s*['\"]?"
        r"(?!<|\$|\{|\(|your|xxx|placeholder|changeme|example|CORPUS_TOKEN_HERE)[A-Za-z0-9_\-/+]{16,}"
        r"(?=['\"]?\s*(?:$|#|,|;|\)))")),  # a value, not a call: `api_key=load_key()` is code
]
SECRET_FILES = re.compile(
    r"(?:^|/)(?:key\.txt|[^/]*_key\.txt|admin_keys\.txt|\.env|pillot\.env|id_ed25519|id_rsa|"
    r"[^/]*\.pem|origin\.key)$")
CODE_EXT = (".py", ".js", ".jsx", ".ts", ".json", ".sh", ".toml", ".cfg", ".html", ".css")


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout


def what_would_be_committed(cmd: str) -> tuple[list[str], str]:
    """Paths and added diff text. A commit that stages in the same command (`git add -A &&
    git commit`, `commit -a`) has nothing staged yet when this runs, so working-tree changes
    and untracked files count too — over-inclusive, which is the safe direction."""
    paths = set(git("diff", "--cached", "--name-only").split())
    diff = git("diff", "--cached", "-U0")
    stages_too = re.search(r"\bgit\s+add\b|\bcommit\b[^;&|]*\s-(?:[a-zA-Z]*a[a-zA-Z]*|-all)\b", cmd)
    if stages_too:
        paths |= set(git("diff", "--name-only").split())
        diff += git("diff", "-U0")
        for p in git("ls-files", "--others", "--exclude-standard").splitlines():
            paths.add(p)
            try:
                text = (ROOT / p).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            diff += f"\n+++ b/{p}\n" + "".join(f"+{line}\n" for line in text.splitlines())
    return sorted(paths), diff


def check_secrets(paths: list[str], diff: str) -> list[str]:
    problems = [f"{p}: a key/credential file must never be committed"
                for p in paths if SECRET_FILES.search(p.replace("\\", "/"))]
    current = "?"
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        if not line.startswith("+") or ALLOW in line:
            continue
        if current.endswith(".claude/hooks/pre_commit_check.py"):
            continue  # this file spells out the patterns
        for name, rx in SECRET_PATTERNS:
            m = rx.search(line)
            if m:
                shown = m.group(0)[:12] + "…"
                problems.append(f"{current}: looks like a {name} ({shown})")
                break
    return problems


def _fresh_green_static(paths: list[str]) -> bool:
    """True when eval/reports/last_static.json is fully green and STARTED after every file the
    commit takes was last saved (a deleted file has no time and does not count). A record
    without a start time is never trusted: an edit made mid-run would look tested."""
    import datetime as dt
    try:
        rep = json.loads((ROOT / "eval" / "reports" / "last_static.json").read_text(encoding="utf-8"))
        started = dt.datetime.fromisoformat(rep["started"]).timestamp()
    except (OSError, ValueError, KeyError):
        return False
    if rep.get("failed_suites") or not rep.get("total") or rep.get("passed") != rep.get("total"):
        return False
    newest = max(((ROOT / p).stat().st_mtime for p in paths if (ROOT / p).exists()), default=0)
    return newest < started


def check_static(paths: list[str]) -> list[str]:
    if not DATA_MARKER.exists():
        return []  # cloud session: no corpus data, the tier cannot run here
    if not any(p.endswith(CODE_EXT) or p in ("RELEASES.md",) for p in paths):
        return []  # docs-only commit
    # The tier takes ~9.5 min (2026-11-01: 25 suites, ~15 s of library imports each), past
    # this hook's 240 s and the harness's 300 s. A green run that started after the newest
    # committed file was saved already answers the question; otherwise run it here.
    if _fresh_green_static(paths):
        return []
    py = str(MEWPDF) if MEWPDF.exists() else sys.executable
    try:
        r = subprocess.run([py, "eval/run_all.py", "--static"], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=240)
    except subprocess.TimeoutExpired:
        return ["static tier did not finish in 240 s — run `python eval/run_all.py --static` "
                "(~10 min); once it is green, commit again and this hook reuses that run"]
    if r.returncode != 0:
        tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
        return [f"static tier FAILED (eval/run_all.py --static):\n{tail}"]
    return []


def check_release_record(paths: list[str], diff: str) -> list[str]:
    bumped = re.search(r"^\+ENGINE_VERSION\s*=", diff, re.M) or (
        "RELEASES.md" in paths and re.search(r"^\+## \d+\.\d+\.\d+", diff, re.M))
    if bumped and "docs/SESSION_HANDOFF.md" not in paths:
        return ["this commit changes the release (ENGINE_VERSION or a RELEASES.md heading) but not "
                "docs/SESSION_HANDOFF.md — add the handoff entry the next session will read"]
    return []


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    cmd = (payload.get("tool_input") or {}).get("command") or ""
    if not COMMIT_RE.search(cmd):
        return 0
    paths, diff = what_would_be_committed(cmd)
    if not paths:
        return 0
    problems = check_secrets(paths, diff) + check_release_record(paths, diff)
    if not problems:  # the slow check last, and only when the fast ones pass
        problems = check_static(paths)
    if problems:
        print("Commit blocked by .claude/hooks/pre_commit_check.py:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
