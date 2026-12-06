"""
report.py — every calculation comes out as a report a checker can redo on their own
(owner, 2026-11-05): what was used, the data, the procedure, the formulas, every
intermediate value, the output.

A method returns a `Result` with all of these filled; `to_markdown()` renders it for the
answer and the download, `to_dict()` gives the same content as JSON, `data_csv()` the data
exactly as it entered the calculation. The data's SHA-256 is printed so a checker can tell
they are working on the same numbers.

Sections, always in this order:
  1 Result        verdict against the criterion, the numbers that decide it; the plain
                  statistics of the data when the app supplies them
  2 Method        name, the guidance or PSG it follows, references
  3 Data          source, columns, counts, what was excluded and why, SHA-256; the full
                  table at the end (Appendix A) and as a CSV
  4 Settings      every constant and choice (alpha, limits, log-transform, rules)
  5 Procedure     numbered steps in words
  6 Formulas      each formula used, in the notation of the calculation table
  7 Calculation   every intermediate value, full precision, how it was obtained
  8 Notes         warnings, limits of the method, "a check, not a validated analysis"
  9 Reproduce     the same analysis in SAS / R / Excel, where a standard form exists
 10 Software      Python, numpy, scipy versions and the method's module
"""
from __future__ import annotations

import csv
import hashlib
import math
import io
import platform
from dataclasses import asdict, dataclass, field

# Wording approved by the owner on 2026-11-07 (review page "Pill-ot Stats Wording", W1, W3).
# The lead sentence, approved 2026-11-10 (interface consistency with Knows, S4); the page shows it in bold.
DISCLAIMER_LEAD = "Not validated for GxP use or for regulatory submissions."
DISCLAIMER = (DISCLAIMER_LEAD + " A check of the calculation, not a validated analysis for a regulatory submission. "
              "Every input, formula and intermediate value is listed so it can be redone "
              "independently. It does not replace review by a qualified statistician.")
# "PASS" could read as an approval; the verdict names what was checked (W3). A plan has no verdict.
VERDICT = {True: "Meets the criterion", False: "Does not meet the criterion", None: None}


@dataclass
class Result:
    method: str
    passed: bool | None
    summary: dict
    worksheet: list = field(default_factory=list)     # (name, value, how it was computed)
    notes: list = field(default_factory=list)
    criterion: str = ""
    references: list = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    procedure: list = field(default_factory=list)
    formulas: list = field(default_factory=list)      # (name, formula)
    data: list = field(default_factory=list)          # rows as they entered the calculation
    excluded: list = field(default_factory=list)      # (row, reason)
    reproduce: dict = field(default_factory=dict)     # tool -> code
    module: str = ""


def geometric_means(data) -> dict:
    """Geometric mean of T and of R from (subject, period, treatment, ln value) rows."""
    out = {}
    for t in ("T", "R"):
        vals = [d[3] for d in data if d[2] == t]
        out[f"geometric_mean_{t}"] = math.exp(sum(vals) / len(vals)) if vals else None
    return out


def data_csv(res: Result) -> str:
    if not res.data:
        return ""
    cols = list(res.data[0].keys())
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r in res.data:
        w.writerow({c: _plain(r.get(c)) for c in cols})
    return buf.getvalue()


def data_sha256(res: Result) -> str:
    return hashlib.sha256(data_csv(res).encode("utf-8")).hexdigest()


def software() -> dict:
    import numpy
    import scipy
    return {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__}


def _plain(v):
    return "" if v is None else (repr(v) if isinstance(v, float) else str(v))


def _num(v):
    if isinstance(v, bool) or v is None:
        return str(v)
    if isinstance(v, float):
        return f"{v:.10g}"
    return str(v)


def to_dict(res: Result, *, source: str = "data supplied by the user") -> dict:
    d = asdict(res)
    d.update(source=source, data_sha256=data_sha256(res), software=software(), disclaimer=DISCLAIMER)
    return d


def _plain_md(p: dict) -> list:
    """The plain statistics table, the T/R ratios and the notes (`describe.plain_statistics`)."""
    L = ["### Plain statistics", "", "| Group | n | Arithmetic mean | Geometric mean | SD | CV % | Min | Max |",
         "|---|---|---|---|---|---|---|---|"]
    L += [f"| {g['label']} | {g['n']} | {_num(g['mean'])} | {_num(g['gm'])} | {_num(g['sd'])} | {_num(g['cv'])} | "
          f"{_num(g['min'])} | {_num(g['max'])} |" for g in p["groups"]]
    if p["ratios"]:
        L += ["", "| T/R | Arithmetic means | Geometric means |", "|---|---|---|"]
        L += [f"| {r['label']} | {_num(r['arithmetic'])} | {_num(r['geometric'])} |" for r in p["ratios"]]
    if p["normality"]:
        L += ["", "| Shapiro-Wilk p | Raw values | ln values |", "|---|---|---|"]
        L += [f"| {r['label']} | {_num(r['raw_p'])} | {_num(r['ln_p'])} |" for r in p["normality"]]
    L += [""] + [f"- {n}" for n in p["notes"]] + ([""] if p["notes"] else [])
    return L


def _same(a, b) -> bool:
    if str(a) == str(b):
        return True
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return False


def to_markdown(res: Result, *, source: str = "data supplied by the user", appendix_rows: int | None = None,
                plain: dict | None = None, marks: list | None = None) -> str:
    verdict = VERDICT[res.passed]
    L = [f"# {res.method} — {verdict}" if verdict else f"# {res.method}", ""]
    L += ["## 1. Result", "", (f"**{verdict}.** {res.criterion}" if verdict else res.criterion).rstrip(), ""]
    L += ["| Quantity | Value |", "|---|---|"] + [f"| {k} | {_num(v)} |" for k, v in res.summary.items()] + [""]
    if plain:
        L += _plain_md(plain)

    L += ["## 2. Method", "", f"{res.method}.", ""]
    L += [f"- {r}" for r in res.references] + [""]

    cols = list(res.data[0].keys()) if res.data else []
    L += ["## 3. Data", "", f"- Source: {source}",
          f"- Rows used: {len(res.data)}; columns: {', '.join(cols)}",
          f"- Rows excluded: {len(res.excluded)}",
          f"- SHA-256 of the data as used (CSV in Appendix A): `{data_sha256(res)}`", ""]
    for row, why in res.excluded:
        L.append(f"  - excluded {row}: {why}")
    if res.excluded:
        L.append("")

    L += ["## 4. Settings", "", "| Setting | Value |", "|---|---|"]
    L += [f"| {k} | {_num(v)} |" for k, v in res.settings.items()] + [""]

    L += ["## 5. Procedure", ""] + [f"{i}. {s}" for i, s in enumerate(res.procedure, 1)] + [""]

    L += ["## 6. Formulas", ""] + [f"- **{n}**: `{f}`" for n, f in res.formulas] + [""]

    L += ["## 7. Calculation", "", "| Quantity | Value | How |", "|---|---|---|"]
    L += [f"| {n} | {_num(v)} | {h} |" for n, v, h in res.worksheet] + [""]

    L += ["## 8. Notes", ""] + [f"- {n}" for n in res.notes] + [f"- {DISCLAIMER}", ""]

    L += ["## 9. Reproduce", ""]
    if res.reproduce:
        for tool, code in res.reproduce.items():
            L += [f"{tool}:", "", "```", code.strip(), "```", ""]
    else:
        L += ["Recompute with the formulas in section 6 on the data in Appendix A; every "
              "intermediate value is in section 7.", ""]

    sw = software()
    L += ["## 10. Software", "",
          f"Python {sw['python']}, numpy {sw['numpy']}, scipy {sw['scipy']}; method `{res.module}`.", ""]

    L += ["## Appendix A. Data as used", ""]
    rows = res.data if appendix_rows is None else res.data[:appendix_rows]
    flagged = (marks if marks is not None else (plain or {}).get("outliers")) or []
    flagged = [o["match"] for o in flagged]

    def is_flagged(r):
        return any(all(_same(r.get(k), v) for k, v in m.items()) for m in flagged)

    if cols and flagged:
        L += ["Flag: a possible outlier by Tukey's fences on the log scale, or on the raw scale where a group has values with no logarithm. A flagged value is in the calculation "
              "unless section 3 lists it as excluded.", ""]
    if cols:
        extra = ["Flag"] if flagged else []
        L += ["| " + " | ".join(cols + extra) + " |", "|" + "---|" * (len(cols) + len(extra))]
        L += ["| " + " | ".join([_plain(r.get(c)) for c in cols] + (["possible outlier" if is_flagged(r) else ""] if flagged else []))
              + " |" for r in rows]
        if len(rows) < len(res.data):
            L.append(f"\n({len(res.data) - len(rows)} more rows in the CSV download.)")
    return "\n".join(L) + "\n"
