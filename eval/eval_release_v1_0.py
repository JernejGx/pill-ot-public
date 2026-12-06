#!/usr/bin/env python3
"""
eval_release_v1_0.py — one release number everywhere.

A release is recorded in RELEASES.md before it is bundled, and the number the server reports
(ENGINE_VERSION) and the number baked into the app bundle (package.json) must both match it.
They once disagreed in production: a browser served last release's bundle, nothing looked
broken, and the numbers were quietly wrong. Pill-ot Stats has its own number, checked the
same way (its suite also checks RELEASES.md).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    checks = []
    engine = (ROOT / "webapp" / "backend" / "engine.py").read_text(encoding="utf-8")
    ev = re.search(r'^ENGINE_VERSION(?:: str)? = "([^"]+)"', engine, re.M)
    fv = json.loads((ROOT / "webapp" / "frontend" / "package.json").read_text(encoding="utf-8"))["version"]
    notes = (ROOT / "RELEASES.md").read_text(encoding="utf-8")
    heads = re.findall(r"^## (\d+\.\d+\.\d+) — ", notes, re.M)
    checks.append(("engine and app bundle carry the same version",
                   bool(ev) and ev.group(1) == fv, f"engine {ev and ev.group(1)} · app {fv}"))
    checks.append(("RELEASES.md's newest entry is that version",
                   bool(heads) and heads[0] == fv, f"newest entry {heads[:1]}"))

    svc = (ROOT / "pillot" / "be_calc" / "service.py").read_text(encoding="utf-8")
    sv = re.search(r'^STATS_VERSION = "([^"]+)"', svc, re.M)
    sp = json.loads((ROOT / "webapp" / "stats" / "frontend" / "package.json").read_text(encoding="utf-8"))["version"]
    checks.append(("Pill-ot Stats service and page carry the same version",
                   bool(sv) and sv.group(1) == sp, f"service {sv and sv.group(1)} · page {sp}"))

    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  ({detail})")
    passed = sum(ok for _, ok, _ in checks)
    print(f"\n{passed}/{len(checks)} passed.")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
