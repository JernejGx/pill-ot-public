"""
ivrt.py — in vitro release test (IVRT) comparison of release rates, the two-stage nonparametric procedure of SUPAC-SS (1997,
section VII) and USP <1724>, which FDA's IVRT guidance (2022) and its statistics guidance (2026, III.A.3) point to
(owner, 2026-11-09: build order, IVRT first; built 2026-11-15).

    release rate     the slope of the cumulative amount released per area against the square root of time, per diffusion
                     cell (least squares with an intercept); or the slopes as the user gives them
    stage 1          6 slopes per product: all 36 T/R ratios, ordered; the 8th and 29th are the 90% confidence interval of the
                     ratio of the median release rates
    stage 2          when stage 1 fails, 12 more slopes per product, 18 in all: 324 ratios, the 110th and 215th
    criterion        the interval within 75% to 133.33%
    missing slopes   the ranks follow the same rule for any m x n: the k-th and (mn + 1 - k)-th ratio, k one more than the
                     largest c with P(U <= c) <= 0.05 under the exact Mann-Whitney distribution (SUPAC-SS: 5 x 6 gives the 6th
                     and 25th). It is the distribution-free interval for a shift in the log slopes (Moses; Hodges-Lehmann).

Status: checked. It reproduces SUPAC-SS's worked example (stage 1: 103.43% to 128.63%), and the ranks it computes equal those
SUPAC-SS and USP <1724> print (8/29 at 6 x 6, 110/215 at 18 x 18, 6/25 at 5 x 6). A second published dataset has not been
found (USP prints a template; Tiffner 2021 prints no slopes).

Plain numbers in, plain numbers out: no model, no I/O.
"""
from __future__ import annotations

import math
from functools import lru_cache

from .intake import MISSING
from .report import Result

ALPHA = 0.05                          # each tail of the 90% interval
LIMITS = (0.75, 1.3333)               # 75.00% to 133.33%
STAGE1, STAGE2 = 6, 18
R2_MIN = 0.97                         # FDA's IVRT guidance: a suitably linear release rate

REFERENCES = [
    "FDA, SUPAC-SS: Nonsterile Semisolid Dosage Forms (1997), section VII, In Vitro Release Test: the two-stage procedure, "
    "the T/R slope ratios, the 8th and 29th (stage 1) and 110th and 215th (stage 2) ordered ratios, 75% to 133.33%, a worked "
    "example and the ranks with a missing slope.",
    "USP General Chapter <1724> Semisolid Drug Products - Performance Tests: the same procedure.",
    "FDA, In Vitro Release Test Studies for Topical Drug Products Submitted in ANDAs (draft, 2022): the pivotal comparison by "
    "USP <1724>; slopes against the square root of time with r^2 >= 0.97.",
    "FDA, Statistical Approaches to Establishing Bioequivalence (2026), III.A.3: the two-stage nonparametric approach for IVRT.",
]
FORMULAS = [
    ("release rate", "slope b of Q = a + b sqrt(t) by least squares, Q the cumulative amount released per area"),
    ("ratios", "r_ij = T_i / R_j for every test slope i and reference slope j, m x n of them, ordered r_(1) <= ... <= r_(mn)"),
    ("ranks", "k = 1 + max{c : P(U <= c) <= 0.05}, U the Mann-Whitney statistic for m and n under the null hypothesis"),
    ("90% interval", "r_(k) to r_(mn + 1 - k)"),
    ("criterion", "the interval within 75% to 133.33%; stage 2 uses all 18 slopes per product"),
]


@lru_cache(maxsize=None)
def _counts(m: int, n: int) -> tuple:
    """Number of arrangements giving each value of U for sample sizes m and n (exact null distribution)."""
    if m == 0 or n == 0:
        return (1,)
    a, b = _counts(m - 1, n), _counts(m, n - 1)
    size = m * n + 1
    out = [0] * size
    for u, c in enumerate(a):            # the largest observation belongs to the first sample: it exceeds all n of the second
        out[u + n] += c
    for u, c in enumerate(b):
        out[u] += c
    return tuple(out)


def ranks(m: int, n: int, alpha: float = ALPHA) -> tuple:
    """The ranks (k, mn + 1 - k) of the ordered ratios that bound the 100(1 - 2 alpha)% interval."""
    c = _counts(m, n)
    total = math.comb(m + n, m)
    cum, k = 0, 0
    for u, x in enumerate(c):
        cum += x
        if cum / total <= alpha:
            k = u + 1
        else:
            break
    if k < 1:
        raise ValueError(f"with {m} and {n} slopes no 90% interval exists: more cells are needed")
    return k, m * n + 1 - k


def slope(times, amounts) -> tuple:
    """Least-squares slope of amount against sqrt(time), and r^2."""
    x = [math.sqrt(t) for t in times]
    n = len(x)
    mx, my = sum(x) / n, sum(amounts) / n
    sxx = sum((v - mx) ** 2 for v in x)
    if sxx == 0:
        raise ValueError("every sampling time is the same, so no release rate can be fitted")
    sxy = sum((u - mx) * (v - my) for u, v in zip(x, amounts))
    syy = sum((v - my) ** 2 for v in amounts)
    b = sxy / sxx
    return b, (sxy * sxy / (sxx * syy) if syy > 0 else 1.0)


def _num(v, what):
    s = str(v).strip()
    if s.upper() in MISSING:
        return None
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"{what} {s!r} is not a number") from None


def interval(T, R, alpha: float = ALPHA) -> dict:
    ratios = sorted(t / r for t in T for r in R)
    lo_k, hi_k = ranks(len(T), len(R), alpha)
    return {"lower": ratios[lo_k - 1], "upper": ratios[hi_k - 1], "lo_rank": lo_k, "hi_rank": hi_k, "n_ratios": len(ratios),
            "median_ratio": _median(ratios)}


def _median(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def ivrt(rows, *, limits=LIMITS) -> Result:
    """rows: product, cell, value, and either time (value = cumulative amount per area) or none (value = the cell's slope);
    stage (1 or 2) optional."""
    timed = any(r.get("time") not in (None, "") for r in rows)
    cells, used = {}, []
    for r in rows:
        p = r["product"]
        if p not in ("T", "R"):
            raise ValueError(f"product must be T or R, got {p!r}")
        cell = str(r.get("cell", "")).strip()
        if not cell:
            raise ValueError("every row needs a diffusion cell")
        v = _num(r["value"], f"{p}, cell {cell}: the value")
        if v is None:
            continue
        st = str(r.get("stage") or "1").strip()
        if st not in ("1", "2"):
            raise ValueError(f"{p}, cell {cell}: the stage is 1 or 2, got {st!r}")
        e = cells.setdefault((p, cell), {"stage": st, "pts": []})
        if e["stage"] != st:
            raise ValueError(f"{p}, cell {cell} appears in both stages")
        if timed:
            t = _num(r.get("time"), f"{p}, cell {cell}: the time")
            if t is None or t < 0:
                raise ValueError(f"{p}, cell {cell}: every row needs a time of zero or more")
            e["pts"].append((t, v))
        else:
            if e["pts"]:
                raise ValueError(f"{p}, cell {cell} has more than one slope; give a time column for release data")
            e["pts"].append((None, v))
        used.append(r)
    notes, ws = [], []
    slopes = {}
    low_r2 = []
    for (p, cell), e in sorted(cells.items(), key=lambda kv: (kv[0][0] != "T", kv[1]["stage"], kv[0][1])):
        if timed:
            pts = sorted(e["pts"])
            if len(pts) < 3:
                raise ValueError(f"{p}, cell {cell}: at least 3 sampling times are needed for a release rate")
            b, r2 = slope([t for t, _ in pts], [a for _, a in pts])
            ws += [(f"{p} cell {cell}: slope", b, f"{len(pts)} times, against sqrt(time)"), (f"{p} cell {cell}: r^2", r2, "")]
            if r2 < R2_MIN:
                low_r2.append(f"{p} cell {cell} ({r2:.3f})")
        else:
            b = e["pts"][0][1]
            ws.append((f"{p} cell {cell}: slope", b, "as given"))
        if b <= 0:
            raise ValueError(f"{p}, cell {cell}: the release rate is {b:g}; a ratio needs rates above zero")
        slopes[(p, cell)] = (b, e["stage"])
    if low_r2:
        notes.append(f"FDA's IVRT guidance expects each cell's release to be linear against the square root of time, r^2 >= {R2_MIN}; "
                     "below it: " + ", ".join(low_r2) + ".")
    by = {(p, st): [b for (pp, _), (b, s) in slopes.items() if pp == p and s == st] for p in ("T", "R") for st in ("1", "2")}
    T1, R1 = by[("T", "1")], by[("R", "1")]
    T2, R2 = T1 + by[("T", "2")], R1 + by[("R", "2")]
    if len(T1) < 2 or len(R1) < 2:
        raise ValueError("at least 2 test and 2 reference slopes are needed at the first stage")
    lo_lim, hi_lim = limits
    first = interval(T1, R1)
    pass1 = lo_lim <= first["lower"] and first["upper"] <= hi_lim
    has2 = bool(by[("T", "2")] or by[("R", "2")])
    ws += [("stage 1: slopes T, R", f"{len(T1)}, {len(R1)}", ""), ("stage 1: ratios", first["n_ratios"], "m x n"),
           ("stage 1: ranks", f"{first['lo_rank']} and {first['hi_rank']}", "exact Mann-Whitney, 5% each tail"),
           ("stage 1: CI lower", first["lower"], f"ratio {first['lo_rank']}"), ("stage 1: CI upper", first["upper"], f"ratio {first['hi_rank']}")]
    if (len(T1), len(R1)) != (STAGE1, STAGE1):
        notes.append(f"The first stage has {len(T1)} test and {len(R1)} reference slopes; SUPAC-SS and USP <1724> use 6 of each. "
                     f"The ranks follow the same rule for {len(T1)} x {len(R1)} ({first['lo_rank']} and {first['hi_rank']}).")
    stage, res_i = 1, first
    if pass1 and has2:
        notes.append("The first stage already meets the criterion, so the second-stage slopes are not used.")
    elif not pass1 and has2:
        stage, res_i = 2, interval(T2, R2)
        ws += [("stage 2: slopes T, R", f"{len(T2)}, {len(R2)}", "all slopes, both stages"), ("stage 2: ratios", res_i["n_ratios"], ""),
               ("stage 2: ranks", f"{res_i['lo_rank']} and {res_i['hi_rank']}", "exact Mann-Whitney, 5% each tail"),
               ("stage 2: CI lower", res_i["lower"], ""), ("stage 2: CI upper", res_i["upper"], "")]
        if (len(T2), len(R2)) != (STAGE2, STAGE2):
            notes.append(f"The second stage has {len(T2)} test and {len(R2)} reference slopes in all; SUPAC-SS and USP <1724> use 18 "
                         "of each.")
    elif not pass1:
        notes.append("The first stage does not meet the criterion. SUPAC-SS and USP <1724>: run 4 more runs (12 more slopes per "
                     "product) and compute the interval on all 18 slopes of each, with stage 2 marked in a stage column.")
    passed = lo_lim <= res_i["lower"] and res_i["upper"] <= hi_lim
    data = []
    for r in used:
        d = {"product": r["product"], "cell": str(r["cell"])}
        if r.get("stage") not in (None, ""):
            d["stage"] = str(r["stage"])
        if timed:
            d["time"] = r["time"]
        d["amount released per area" if timed else "slope"] = r["value"]
        data.append(d)
    return Result(
        method="In vitro release test (IVRT): ratio of median release rates, two-stage nonparametric procedure",
        passed=passed,
        summary={"ci_lower": res_i["lower"], "ci_upper": res_i["upper"], "median_ratio": res_i["median_ratio"], "stage": stage,
                 "lower_rank": res_i["lo_rank"], "upper_rank": res_i["hi_rank"], "n_T": len(T2 if stage == 2 else T1),
                 "n_R": len(R2 if stage == 2 else R1), "stage1_ci_lower": first["lower"], "stage1_ci_upper": first["upper"]},
        worksheet=ws, notes=notes,
        criterion=f"The 90% confidence interval of the ratio of the median release rates within {lo_lim:g} to {hi_lim:g} "
                  f"(stage {stage}: {res_i['lower']:.4f} to {res_i['upper']:.4f}, ratios {res_i['lo_rank']} and {res_i['hi_rank']} "
                  f"of {res_i['n_ratios']}).",
        references=REFERENCES,
        settings={"release rate": "slope against the square root of time, per cell" if timed else "slopes as given",
                  "interval": "90%, ordered T/R ratios at the exact Mann-Whitney ranks", "limits": f"{lo_lim:g} to {hi_lim:g}",
                  "stages": "6 slopes each, then 18 in all if stage 1 fails"},
        procedure=([ "For each diffusion cell, fit the cumulative amount released per area against the square root of time; the "
                     "slope is the release rate."] if timed else ["Take each cell's release rate (slope) as given."]) +
                  ["Form every test/reference ratio of the first-stage slopes and order them.",
                   "Take the ratios at the exact Mann-Whitney ranks (8th and 29th of 36 for 6 x 6) as the 90% interval.",
                   "If it is within 75% to 133.33%, stop. Otherwise use all 18 slopes of each product (110th and 215th of 324)."],
        formulas=FORMULAS, data=data, module="pillot/be_calc/ivrt.py")
