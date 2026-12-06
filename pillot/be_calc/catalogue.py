"""
catalogue.py — the parameter-first view of the Stats catalogue (owner, 2026-11-09).

Reads `data/index/stats_catalogue.json`, written by pipeline/enrichment/build_stats_catalogue_v1_0.py.
For one PSG it gives what the screens need: FDA's options, the studies under each, and for every
parameter what FDA states, with the sentence, link and page, and what Stats does with it.

A method is pre-filled only where FDA or a reference it cites states one. Where FDA states no
statistic the view says so and the user chooses; nothing here infers a method from what is usual.

Plain data in, plain data out: no model, no writing.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

CATALOGUE = Path(__file__).resolve().parents[2] / "data" / "index" / "stats_catalogue.json"
_cache: dict = {}

METHOD = {"pbe": "pbe", "abe": "abe", "rsabe": "rsabe", "nti": "nti", "f2": "f2", "clinical": "clinical", "ratio_gm": "ratio", "ratio": "ratio", "clinical_ratio": "ratio"}
THROUGH_RATIO = {"RES.CI", "REL.T50", "FEED.RR", "BIND.PT", "PD.TR"}
NOTHING_TO_CALCULATE = ("qualitative comparison", "descriptive", "compendial and toxicological limits", "compendial limit")
NOTHING_PREFIX = ("limit against", "test not above", "T/R ratio", "data rule", "profile comparison")
USER_PICKS_F2 = {"REL.ANY", "DISS.QC"}
# Equilibrium binding (owner, 2026-11-14): k1 and k2 come from the binding data in one calculation.
# Size distributions that may not be monomodal (owner, 2026-11-14): EMD to the RLD centre, then PBE.
# IVRT by SUPAC-SS and USP <1724> (owner, 2026-11-15).
IVRT = {"IVRT.RATE": "The two-stage procedure of USP <1724>: the 90% interval of the T/R slope ratios within 75-133.33%."}
EMD = {"PSD.EMD": "FDA's suggested approach: the EMD of each sample to the RLD centre, then PBE on the distances. FDA allows "
                  "another justified approach."}
LANGMUIR = {"BIND.K2": "From the binding data: k1 and k2 per replicate set, then the 90% CI of the T/R ratio of k2. Geometric means by "
                       "default, as FDA's statistics guidance; arithmetic is one choice away.",
            "BIND.K2.NL": "From the binding data: k1 and k2 per replicate set, then the 90% CI of the T/R ratio of k2. This PSG "
                          "states no limits, so the interval is reported without a verdict; 80-120%, as the other binding PSGs, "
                          "can be chosen.",
            "BIND.K1": "Calculated with k2 from the same binding data. FDA asks for the T/R ratio of k1 without a limit."}


def _data() -> dict:
    if "d" not in _cache:
        try:
            d = json.loads(CATALOGUE.read_text(encoding="utf-8"))
            _cache["d"] = {"psgs": d["psgs"], "rows": {r["id"]: r for r in d["rows"]}, "notes": d.get("option_notes") or {},
                           "borrows": d.get("option_borrows") or {}, "urls": d.get("urls") or {}}
        except (OSError, ValueError, KeyError):
            _cache["d"] = {"psgs": {}, "rows": {}, "notes": {}, "urls": {}}
    return _cache["d"]


def available() -> bool:
    return bool(_data()["psgs"])


def status(r: dict) -> str:
    """run: Stats can pre-fill it today. fix: runs through Ratio with a choice to make. build: FDA states it, Stats has
    no method. show: nothing to calculate."""
    st, m, rid = r["statistic"], r["method"], r["id"]
    if rid in USER_PICKS_F2 or rid in LANGMUIR or rid in EMD or rid in IVRT:
        return "run"
    if m == "clinical_ratio" or rid in THROUGH_RATIO:
        return "fix"
    if m in METHOD:
        return "run"
    if st == "not stated" or st in NOTHING_TO_CALCULATE or r["role"] in ("characterization", "design") or st.startswith(NOTHING_PREFIX):
        return "show"
    return "build"


def _test_status(params: list) -> str:
    """How far Stats gets with a study: part means some parameters run and at least one is not built."""
    s = {p["status"] for p in params}
    if "build" in s:
        return "part" if s & {"run", "fix"} else "build"
    return "fix" if "fix" in s else "run" if "run" in s else "show"


def _fda_key(row: dict, p: dict, table: dict) -> str | None:
    rid = row["id"]
    if rid == "RES.CI":
        nums = re.findall(r"\d+(?:\.\d+)?", p["criterion"] or "")
        rid = f"RES.CI:{nums[0]}-{nums[1]}" if len(nums) >= 2 else rid
    return rid if rid in table else None


def _param(p: dict, row: dict, t: dict, table: dict, labels: dict) -> dict:
    st = status(row)
    m = row["method"]
    mid = METHOD.get(m)
    if mid == "abe" and re.search(r"(?i)replicate", t.get("design") or ""):
        mid = "mixed"                                       # the design line in the PSG decides (F4)
    through_ratio = row["id"] in THROUGH_RATIO
    if through_ratio:
        mid = "ratio"
    if row["id"] in LANGMUIR:
        mid = "langmuir"
    if row["id"] in EMD:
        mid = "emd"
    if row["id"] in IVRT:
        mid = "ivrt"
    fda_key = _fda_key(row, p, table)
    choice = "f2" if row["id"] in USER_PICKS_F2 else None
    prefill = st != "show" and not choice and mid is not None and st != "build"
    note = {"run": "", "fix": ""}.get(st, "")
    if row["id"] in LANGMUIR:
        note = LANGMUIR[row["id"]]
    elif row["id"] in EMD:
        note = EMD[row["id"]]
    elif row["id"] in IVRT:
        note = IVRT[row["id"]]
    elif choice:
        note = "FDA names no statistic. You can pick f2; it is not pre-filled."
    elif through_ratio and not (fda_key and table[fda_key]["scale_stated"]):
        note = "FDA does not say arithmetic or geometric. Geometric by default; arithmetic is one choice away."
    elif m == "clinical_ratio":
        note = "Two negative means are accepted, as for a fall from baseline. The difference of means is shown beside it."
    elif m == "rsabe":
        note = "Optional: FDA says applicants may consider it. ABE stays the default."
    elif "example" in row["statistic"]:
        note = "FDA's example; another appropriate method can be used."
    elif "another" in row["statistic"]:
        note = "FDA allows another analysis, which needs a written justification."
    elif st == "build":
        note = "FDA states this method. Stats does not have it yet."
    elif row.get("choices"):
        note = f"FDA states no statistic. Offered as your choice when built: {row['choices'][0]}."
    elif row["statistic"] == "not stated":
        note = "FDA states no statistic. You choose how to compare."
    elif row["statistic"].startswith("T/R ratio"):
        note = "FDA asks for the ratio and sets no limit, so nothing is tested. Ratio of means gives it."
    elif st == "show":
        note = "Nothing to calculate."
    settings = {"one_sided": True} if row["id"] == "SMALL.PBE1" else {}
    name = p["name"]
    if name == "Analytes as listed":
        name, note = "AUC and Cmax", (note + " FDA names only the analyte here; AUC and Cmax are the usual metrics, not named by this PSG.").strip()
    fda = table.get(fda_key) if fda_key else None
    return {"row": row["id"], "name": name, "stages": p["stages"], "statistic": p["statistic"], "criterion": p["criterion"] or "", "quote": p["quote"] or "",
            "page": p["page"] or 0, "url": p["url"] or "", "source": p["source"], "own": re.sub(r"^[^.]{0,60}?Additional comments:\s*", "", p.get("own") or ""), "own_page": p.get("own_page") or 0, "status": st, "role": row["role"],
            "method": mid if prefill or through_ratio else None, "choice": choice, "label": labels.get(mid, ""), "prefill": bool(prefill or through_ratio), "note": note,
            "settings": settings, "fda_row": fda_key, "fda": {"criteria": fda["criteria"], "scale_stated": fda["scale_stated"]} if fda else None}


def _option_labels(raw: str) -> list:
    """Options a study belongs to. ';' separates options only: "Ombitasvir; paritaprevir; ritonavir tablets" is one."""
    parts = [re.sub(r"\s*\(.*\)", "", o).strip() for o in raw.split(";") if o.strip() and o.strip() != "None"]
    if len(parts) > 1 and not all(re.match(r"(?i)^(?:[ivx\d]+\.\s*)?(?:option|in vi|waiver)", p) for p in parts):
        return [re.sub(r"\s*\(.*\)", "", raw).strip()]
    return parts


_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5}


def _option_order(label: str):
    """FDA's own number for an option ("II. In vivo option", "Option 2", "1) In vitro option"), then the label."""
    m = re.match(r"(?i)^\s*([ivx]+|\d+)[.)]\s", label) or re.search(r"(?i)option\s+([ivx]+|\d+)", label)
    n = None
    if m:
        g = m.group(1).lower()
        n = int(g) if g.isdigit() else _ROMAN.get(g)
    return (n if n is not None else 99, label)


def view(key: str, table: dict, labels: dict) -> dict:
    """{options: [...], tests: [{id, title, opts, page, status, params: [...]}]} for one PSG."""
    d = _data()
    if key not in d["psgs"]:
        raise ValueError(f"no catalogue entry for {key!r}" if available() else "the catalogue is not available here")
    tests = []
    for i, t in enumerate(d["psgs"][key]):
        params = [_param(p, d["rows"][p["row"]], t, table, labels) for p in t["parameters"]]
        opts = _option_labels(t["option"])
        tests.append({"id": i, "title": t["test"], "opts": opts, "page": t.get("page") or 0, "params": params,
                      "status": _test_status(params)})
    # A study FDA borrows into another option shows there too, marked with the option it is described under (2026-11-13).
    for opt, b in d["borrows"].get(key, {}).items():
        for i in b["tests"]:
            if opt not in tests[i]["opts"]:
                tests[i]["opts"].append(opt)
                tests[i].setdefault("from", {})[opt] = (b.get("from") or {}).get(str(i)) or b["source"]
    real = sorted({o for t in tests for o in t["opts"]})
    for t in tests:
        t["opts"] = t["opts"] or (real or ["All studies"])       # a study tied to no option applies under every option
    notes = d["notes"].get(key, {})
    # An option FDA heads but with no study tied to it stays visible, or a user could not know it exists.
    headed = sorted(set(notes) - set(real)) if len(notes) > 1 else []
    order = sorted(real + headed, key=_option_order)      # FDA's numbering first ("I. BCS option" before "II. In vivo option")
    return {"options": order or ["All studies"], "tests": tests, "url": d["urls"].get(key) or "",
            "option_notes": {o: {**notes.get(o, {"title": "", "text": "", "page": 0, "borrows": False}),
                                 **({"borrowed": d["borrows"][key][o]["source"]} if o in d["borrows"].get(key, {}) else {})}
                             for o in order}}


def what_fda_asks(key: str, test_id: int, names: list, table: dict, labels: dict) -> dict:
    """The sentences for the parameters run, for the report. Looked up here, never taken from the browser."""
    v = view(key, table, labels)
    t = next((x for x in v["tests"] if x["id"] == test_id), None)
    if t is None:
        raise ValueError("this study is not in the guidance's catalogue entry")
    ps = [p for p in t["params"] if p["name"] in names]
    return {"test": t["title"], "params": ps}
