"""
describe.py — the plain statistics shown first on every data-based result (owner, 2026-11-08, E10, R1).

n, arithmetic mean, geometric mean, SD, CV, minimum and maximum by product (and batch and life stage
for PBE, by time for f2), both T/R ratios, a Shapiro-Wilk check on raw and ln values, and a note on
possible outliers. It describes the data; it never changes what a method computes.

Outliers: Tukey's fences on the log scale, Q1 - 1.5 IQR to Q3 + 1.5 IQR within a product (and life
stage, or time), quartiles by linear interpolation as numpy and Excel's QUARTILE.INC do. A group with
a value at or below zero has no logarithm, as with a fall from baseline, so it is fenced on the raw
scale and the note says so (owner, 2026-11-09). A flagged
value is a note: nothing is excluded here. After the primary analysis the user may exclude what a
flagged value belongs to, which is `drop_key`: the subject, the container or the unit, because each
of those methods needs all of its values.

Plain numbers in, plain numbers out: no model, no I/O.
"""
from __future__ import annotations

import math

from scipy import stats

from .intake import MISSING

FAMILY = {"abe": "pk", "mixed": "pk", "rsabe": "pk", "nti": "pk", "pbe": "pbe", "f2": "f2", "bootf2": "f2", "ratio": "ratio",
          "langmuir": "binding", "emd": "psd", "ivrt": "ivrt"}
BY_LEVEL = ("f2", "binding", "psd")  # described by time point, binding concentration or size bin
MAX_POINTS = 3000           # beyond this a chart of single points says nothing and slows the page
MIN_FENCE = 4               # quartiles of fewer values are not quartiles
MIN_NORMAL = 8


UNIT_NAME = {"pk": "subject", "pbe": "container", "f2": "unit", "ratio": "value", "binding": "replicate set", "psd": "sample", "ivrt": "cell"}


def drop_key(method: str, r: dict) -> str:
    """What is removed when the user excludes this row's flagged value."""
    family = FAMILY[method]
    if family == "pk":
        return str(r["subject"]).strip()
    if family == "pbe":
        return f"{r['product']}|{r['batch']}|{r['container']}"
    if family == "ratio":
        return f"{r['product']}|{r.get('batch', '')}|{r.get('container') or r['value']}"
    if family == "binding":                       # a set's constants need all its concentrations
        return f"{r['product']}|{str(r['replicate']).strip()}"
    if family == "psd":                           # a sample's distance needs its whole profile, every replicate
        return f"{r['product']}|{r['batch']}|{r['container']}"
    if family == "ivrt":                          # a cell's release rate needs all its sampling times
        return f"{r['product']}|{str(r['cell']).strip()}"
    return f"{r['product']}|{r['unit']}"


def drop_label(method: str, r: dict) -> str:
    family = FAMILY[method]
    if family == "pk":
        return f"subject {str(r['subject']).strip()}"
    if family == "pbe":
        return f"{r['product']}, batch {r['batch']}, container {r['container']}"
    if family == "ratio":
        return f"{r['product']}, " + _ratio_id(r)
    if family == "binding":
        return f"{r['product']}, set {str(r['replicate']).strip()}"
    if family == "psd":
        return f"{r['product']}, batch {r['batch']}, sample {r['container']}"
    if family == "ivrt":
        return f"{r['product']}, cell {str(r['cell']).strip()}"
    return f"{r['product']}, unit {r['unit']}"


def _ratio_id(r: dict) -> str:
    bits = ([f"batch {r['batch']}"] if r.get("batch") else []) + ([f"unit {r['container']}"] if r.get("container") else [])
    return ", ".join(bits) or f"value {r['value']}"


def _number(v):
    s = str(v).strip()
    if s.upper() in MISSING:
        return None
    try:
        x = float(s)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def _order(v):
    """Numbers in numeric order, then text."""
    x = _number(v)
    return (0, x, "") if x is not None else (1, 0.0, str(v))


def _stage_order(v):
    """Beginning, middle, end, in a container's order of life; anything else after them."""
    rank = {"B": 0, "BEGINNING": 0, "BOL": 0, "M": 1, "MIDDLE": 1, "MOL": 1, "E": 2, "END": 2, "EOL": 2}.get(str(v).strip().upper())
    return (0, rank, 0.0, "") if rank is not None else (1, 0, *_order(v)[1:])


def _quantile(xs, p):
    s = sorted(xs)
    i = (len(s) - 1) * p
    lo = math.floor(i)
    return s[lo] + (s[min(lo + 1, len(s) - 1)] - s[lo]) * (i - lo)


def _mean(xs):
    return sum(xs) / len(xs)


def _sd(xs):
    if len(xs) < 2:
        return None
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def _row(label, recs):
    xs = [r["x"] for r in recs]
    lns = [r["ln"] for r in recs if r["ln"] is not None]
    m, s = _mean(xs), _sd(xs)
    return {"label": label, "n": len(xs), "mean": m, "gm": math.exp(_mean(lns)) if len(lns) == len(xs) else None,
            "sd": s, "cv": 100 * s / abs(m) if s is not None and m else None, "min": min(xs), "max": max(xs)}


def _ratio(label, t, r):
    gm_ok = t["gm"] is not None and r["gm"]
    return {"label": label, "arithmetic": t["mean"] / r["mean"] if r["mean"] else None,
            "geometric": t["gm"] / r["gm"] if gm_ok else None}


def _records(family, rows, already_log, method):
    """One record per measured value: product, the level it belongs to, a name for it, value and ln."""
    out, no_log = [], 0
    for r in rows:
        v = _number(r["value"])
        if v is None:
            continue
        if family == "f2" and _number(r["time"]) == 0:      # time zero is nothing dissolved, by definition
            continue
        if already_log:
            x, ln = math.exp(v), v
        else:
            x, ln = v, math.log(v) if v > 0 else None
            no_log += ln is None
        if family == "pk":
            rec = {"p": r["treatment"], "batch": None, "stage": None, "time": None,
                   "id": f"subject {r['subject']}, period {r['period']}",
                   "match": {"subject": str(r["subject"]).strip(), "period": str(r["period"]).strip()}}
        elif family == "ratio":
            rec = {"p": r["product"], "batch": str(r["batch"]) if r.get("batch") else None, "stage": None, "time": None,
                   "id": _ratio_id(r),
                   "match": {"product": r["product"], **({"batch": str(r["batch"])} if r.get("batch") else {}),
                             **({"container": str(r["container"])} if r.get("container") else {"value": r["value"]})}}
        elif family == "pbe":
            st = r.get("stage")
            rec = {"p": r["product"], "batch": str(r["batch"]), "stage": None if st in (None, "") else str(st), "time": None,
                   "id": f"batch {r['batch']}, container {r['container']}" + (f", stage {st}" if st not in (None, "") else ""),
                   "match": {"product": r["product"], "batch": str(r["batch"]), "container": str(r["container"]),
                             **({} if st in (None, "") else {"stage": str(st)})}}
        elif family == "ivrt":                      # one row per cell: its release rate
            st = r.get("stage")
            rec = {"p": r["product"], "batch": None, "stage": None, "time": None,
                   "id": f"cell {r['cell']}" + (f", stage {st}" if st not in (None, "") else ""),
                   "match": {"product": r["product"], "cell": str(r["cell"])}}
        elif family == "psd":                       # one row per profile: its distance to the reference centre
            st = r.get("stage")
            rec = {"p": r["product"], "batch": str(r["batch"]), "stage": None, "time": None,
                   "id": f"batch {r['batch']}, sample {r['container']}" + (f", replicate {st}" if st not in (None, "") else ""),
                   "match": {"product": r["product"], "batch": str(r["batch"]), "container": str(r["container"]),
                             **({} if st in (None, "") else {"stage": str(st)})}}
        elif family == "binding":
            lvl = r.get("conc") if r.get("conc") not in (None, "") else None
            rec = {"p": r["product"], "batch": None, "stage": None, "time": None if lvl is None else str(lvl),
                   "id": f"set {r['replicate']}" + (f", concentration {lvl}" if lvl is not None else f", unbound {r['ceq']}"),
                   "match": {"product": r["product"], "replicate": str(r["replicate"]), "ceq": str(r["ceq"])}}
        else:
            rec = {"p": r["product"], "batch": None, "stage": None, "time": str(r["time"]),
                   "id": f"unit {r['unit']}, time {r['time']}",
                   "match": {"product": r["product"], "unit": str(r["unit"]), "time": str(r["time"])}}
        rec.update(x=x, ln=ln, drop=drop_key(method, r), drop_label=drop_label(method, r))
        out.append(rec)
    return out, no_log


def _flag(recs, family):
    """Mark values outside Tukey's fences, on the log scale or, for a group with no logarithm, the raw
    scale; return the flagged records."""
    groups: dict = {}
    for r in recs:
        groups.setdefault((r["p"], r["stage"], r["time"]), []).append(r)
    flagged = []
    for g in groups.values():
        if len(g) < MIN_FENCE:
            continue
        key = "x" if any(r["ln"] is None for r in g) else "ln"
        q1, q3 = _quantile([r[key] for r in g], .25), _quantile([r[key] for r in g], .75)
        w = 1.5 * (q3 - q1)
        for r in g:
            if r[key] < q1 - w or r[key] > q3 + w:
                r["out"] = True
                r["fence"] = "raw" if key == "x" else "log"
                flagged.append(r)
    return flagged


def plain_statistics(method: str, rows: list, *, already_log: bool = False, locations: str = "log") -> dict | None:
    family = FAMILY.get(method)
    if family is None:
        return None
    profiles = None
    if family == "ivrt" and any(r.get("time") not in (None, "") for r in rows):   # release data: describe each cell's slope
        from .ivrt import slope
        by: dict = {}
        for r in rows:
            if str(r["value"]).strip().upper() in MISSING or str(r.get("time", "")).strip().upper() in MISSING:
                continue
            by.setdefault((r["product"], str(r["cell"]).strip(), str(r.get("stage") or "")), []).append((float(r["time"]), float(r["value"])))
        rows = [{"product": k[0], "cell": k[1], "stage": k[2], "value": slope([t for t, _ in v], [a for _, a in v])[0]}
                for k, v in by.items() if len(v) >= 3]
    if family == "psd":            # a size profile is described by its EMD to the reference centre, as the method uses it
        from .emd import distances
        info = distances(rows, locations)
        rows = [{"product": k[0], "batch": k[1], "container": k[2], "stage": k[3], "value": d} for k, d in info["dist"].items()]
        profiles = {"sizes": info["sizes"], "T": [100 * v for v in info["mean"]["T"]], "R": [100 * v for v in info["mean"]["R"]],
                    "log": all(s > 0 for s in info["sizes"])}
    recs, no_log = _records(family, rows, already_log, method)
    for r in recs:
        r["out"] = False
    flagged = _flag(recs, family)
    stages = sorted({r["stage"] for r in recs if r["stage"] is not None}, key=_stage_order)
    batches = sorted({r["batch"] for r in recs if r["batch"] is not None}, key=_order)
    times = sorted({r["time"] for r in recs if r["time"] is not None}, key=_order)
    many_stages = len(stages) > 1
    word = {"binding": "concentration", "psd": "size"}.get(family, "time")
    by_level = family in BY_LEVEL and bool(times)          # binding with no concentration column is described as a whole

    def pick(p, batch=None, stage=None, time=None):
        return [r for r in recs if r["p"] == p and (batch is None or r["batch"] == batch)
                and (stage is None or r["stage"] == stage) and (time is None or r["time"] == time)]

    groups, ratios, cats = [], [], []
    for p in ("T", "R"):
        if family in ("pk", "ivrt") or (family == "ratio" and not batches) or (family == "binding" and not times):
            cats.append({"key": (p,), "label": p, "short": p, "p": p, "recs": pick(p)})
        for b in batches:
            for st in stages if many_stages else [None]:
                g = pick(p, batch=b, stage=st)
                if g:
                    tail = f", stage {st}" if st else ""
                    groups.append(_row(f"{p}, batch {b}{tail}", g))
                    cats.append({"key": (p, b, st), "label": f"{p}, batch {b}{tail}",
                                 "short": f"{p}{b}" + (f" {st}" if st else ""), "p": p, "recs": g})
        for st in stages if many_stages else []:
            groups.append(_row(f"{p}, stage {st}, all batches", pick(p, stage=st)))
        for t in times:
            g = pick(p, time=t)
            if g:
                groups.append(_row(f"{p}, {word} {t}", g))
                cats.append({"key": (p, t), "label": f"{p}, {word} {t}", "short": f"{p} {t}", "p": p, "recs": g})
        if not by_level and pick(p):
            groups.append(_row(f"{p}, all", pick(p)))
    tr, rr = pick("T"), pick("R")
    if not by_level and tr and rr:
        ratios.append(_ratio("All", _row("", tr), _row("", rr)))
    for st in stages if many_stages else []:
        if pick("T", stage=st) and pick("R", stage=st):
            ratios.append(_ratio(f"Stage {st}", _row("", pick("T", stage=st)), _row("", pick("R", stage=st))))
    for t in times:
        if pick("T", time=t) and pick("R", time=t):
            ratios.append(_ratio(f"{word.capitalize()} {t}", _row("", pick("T", time=t)), _row("", pick("R", time=t))))

    normality = []
    if family not in BY_LEVEL:
        for p in ("T", "R"):
            for st in stages if many_stages else [None]:
                g = pick(p, stage=st)
                lns = [r["ln"] for r in g if r["ln"] is not None]
                if MIN_NORMAL <= len(g) <= 5000 and len(lns) == len(g) and len(set(lns)) > 2:
                    normality.append({"label": p + (f", stage {st}" if st else ""),
                                      "raw_p": float(stats.shapiro([r["x"] for r in g]).pvalue),
                                      "ln_p": float(stats.shapiro(lns).pvalue)})

    notes = []
    if already_log:
        notes.append("The values were read as natural logs: arithmetic statistics are on the back-transformed values.")
    if family == "ivrt":
        notes.append("Each value below is one diffusion cell's release rate (slope against the square root of time), as the method uses it.")
    if family == "psd":
        notes.append(f"Each value below is one profile's earth mover's distance to the reference centre ({'ln' if locations == 'log' else 'linear'} "
                     "size locations), as the method uses it; possible outliers are flagged on these distances.")
    if no_log:
        notes.append(f"{no_log} value(s) at or below zero have no logarithm and are left out of the ln chart; "
                     "their groups show no geometric mean.")
    if flagged:
        names = "; ".join(f"{r['p']}, {r['id']}" for r in flagged[:20])
        more = f" and {len(flagged) - 20} more" if len(flagged) > 20 else ""
        fences = {r["fence"] for r in flagged}
        where = "the log scale" if fences == {"log"} else "the raw scale, because these groups have values with no logarithm" if fences == {"raw"} \
            else "the log scale, or the raw scale for groups with values that have no logarithm"
        notes.append(f"{len(flagged)} possible outlier{'s' if len(flagged) != 1 else ''} by Tukey's fences on {where} "
                     f"(1.5 x IQR): {names}{more}. Nothing was excluded.")
    index = {id(r): i for i, c in enumerate(cats) for r in c["recs"]}
    points = [] if len(recs) > MAX_POINTS else [
        {"c": index[id(r)], "p": r["p"], "x": r["x"], "ln": r["ln"], "id": r["id"], "out": r["out"]}
        for r in recs if id(r) in index]
    categories = []
    for c in cats:
        lns = [r["ln"] for r in c["recs"] if r["ln"] is not None]
        categories.append({"label": c["label"], "short": c["short"], "p": c["p"],
                           "mean": _mean([r["x"] for r in c["recs"]]), "mean_ln": _mean(lns) if lns else None})
    return {"groups": groups, "ratios": ratios, "normality": normality, "notes": notes, "categories": categories,
            "points": points, "unit_name": UNIT_NAME[family],
            "outliers": [{"p": r["p"], "id": r["id"], "value": r["x"], "drop": r["drop"], "drop_label": r["drop_label"],
                          "match": r["match"]} for r in flagged],
            "too_many_points": len(recs) > MAX_POINTS, "profiles": profiles}
