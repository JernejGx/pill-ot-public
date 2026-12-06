#!/usr/bin/env python3
"""
run_all.py — one command, so nothing is missed.

The full project runs 688 static checks in 39 suites on every change, with no AI involved,
plus a paid answer benchmark and release gate before every deploy. This public build keeps
the suites whose subject is in this repository: Pill-ot Stats, the streaming contract and
the release record.

    python eval/run_all.py --static
    python eval/run_all.py --suites be_calc      # only matching suites

Each suite prints "N/M passed." as its last score line; a suite that does not report a
score counts as failed, because a runner that says "0 failed" when nothing ran is worse
than no runner.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]

# (script, what it guards)
SUITES = [
    ("eval_be_calc_v1_0.py",
     "BE methods reproduce published results (PBE, ABE, the FDA mixed model, RSABE and NTI, clinical "
     "endpoints, f2, bootstrap f2, sample size and power), every report can be redone from its own data, "
     "and pasted, CSV and Excel data give the same numbers"),
    ("eval_stats_app_v1_0.py",
     "Pill-ot Stats app: every method through HTTP equals the library, inputs with defaults and reasons, "
     "plain refusals, nothing logged or written, size and daily limits, no Knows or model imports"),
    ("eval_streaming_liveness_v1_0.py",
     "a slow answer never looks like a dead connection (the client sees no long silence)"),
    ("eval_release_v1_0.py",
     "one release number everywhere, RELEASES.md has the entry"),
]

_SCORE_RE = re.compile(r"^(\d+)/(\d+) passed\.", re.M)


def run(script: str) -> tuple[int, int, int, str]:
    t0 = time.time()
    proc = subprocess.run([sys.executable, str(ROOT / "eval" / script)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (proc.stdout or "") + (proc.stderr or "")
    m = None
    for m in _SCORE_RE.finditer(out):
        pass                                     # the LAST score line is the summary
    passed, total = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    tail = out.strip().splitlines()[-1] if out.strip() else "(no output)"
    if not m:
        tail = f"DID NOT REPORT A SCORE — {tail}"
    return passed, total, proc.returncode, f"{time.time() - t0:.0f}s · {tail}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--static", action="store_true", help="the free tier (the only one here)")
    ap.add_argument("--suites", default="", help="comma-separated substrings of suite names")
    args = ap.parse_args()
    picks = [x.strip().lower() for x in args.suites.split(",") if x.strip()]
    chosen = [(s, w) for s, w in SUITES if not picks or any(p in s.lower() for p in picks)]

    print(f"\n{'=' * 72}\nPill-ot eval — static (public build)\n{'=' * 72}")
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda c: run(c[0]), chosen))
    failed = 0
    for (script, what), (p, t, code, tail) in zip(chosen, results):
        ok = code == 0 and t > 0 and p == t
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {p:>4}/{t:<4} {script}\n        {what}\n        {tail}")
    print(f"\n{len(chosen) - failed}/{len(chosen)} suites passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
