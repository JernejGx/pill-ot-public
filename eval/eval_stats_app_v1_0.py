"""
eval_stats_app_v1_0.py — Pill-ot Stats v0.1, the web service (`webapp/stats/backend/app.py`
over `pillot/be_calc/service.py`). Static: no model, no network, a few seconds.

What it holds the app to (owner's plan 2026-11-07, S1-S12):

  catalogue   every library method is offered; every input has a default or is required, and
              always a reason (K19); labels are tested or checked (S8)
  parity      every method through HTTP gives exactly what the library gives on the same data
              (the sample datasets in eval/calc/samples/, pasted and as an Excel upload); the
              report is the library's report
  labels      tested / checked / adjusted as decided: an adjusted run lists each change and
              carries the standard result beside it (K8, S9)
  refusals    missing, unknown, out-of-range or unconfirmed inputs are refused with a plain
              message, never guessed
  K5 / S7     nothing the user sends is logged or written to disk, also when a request fails
  limits      the body cap, the 5 MB file cap and the per-email daily limit hold
  isolation   the Stats app imports neither Knows' backend nor its answer path

    python eval/eval_stats_app_v1_0.py
"""
from __future__ import annotations

import base64
import csv
import io
import json
import logging
import math
import os
import re
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pillot"))
sys.path.insert(0, str(ROOT / "webapp" / "stats" / "backend"))

warnings.filterwarnings("ignore", category=DeprecationWarning)
from fastapi.testclient import TestClient  # noqa: E402

import app as A  # noqa: E402
from be_calc import service  # noqa: E402
from be_calc.abe import abe  # noqa: E402
from be_calc.bootf2 import boot_f2  # noqa: E402
from be_calc.clinical import diff_rates  # noqa: E402
from be_calc.f2 import f2  # noqa: E402
from be_calc.mixed import mixed_abe  # noqa: E402
from be_calc.pbe import pbe  # noqa: E402
from be_calc.ratio import ratio_of_means  # noqa: E402
from be_calc.power import sample_size_abe  # noqa: E402
from be_calc.power_scaled import sample_size_scaled  # noqa: E402
from be_calc.describe import plain_statistics  # noqa: E402
from be_calc.report import to_markdown  # noqa: E402
from be_calc.rsabe import nti, rsabe  # noqa: E402

SAMPLES = ROOT / "eval" / "calc" / "samples"
LIBRARY = {"abe", "mixed", "rsabe", "nti", "pbe", "f2", "bootf2", "clinical", "ratio", "langmuir", "emd", "ivrt", "plan_abe", "plan_rsabe", "plan_nti"}
MARK = "ZQXMARK"            # a subject id and a code no log may ever show
MARK_VALUE = "987.6543219"


def _plain(obj):
    """What a library result looks like after the app's JSON."""
    return json.loads(json.dumps(A._clean(obj)))


def _rows(name):
    return list(csv.DictReader((SAMPLES / name).read_text(encoding="utf-8").splitlines()))


def _f2_args(rows):
    times = sorted({float(r["time"]) for r in rows})
    prof = []
    for p in ("T", "R"):
        units = {}
        for r in rows:
            if r["product"] == p:
                units.setdefault(r["unit"], {})[float(r["time"])] = float(r["value"])
        prof.append({u: [v[t] for t in times] for u, v in units.items()})
    return times, prof[0], prof[1]


def main() -> int:
    checks = []
    c = TestClient(A.app)

    def card_run(method, fname, settings=None, data=None, **extra):
        body = {"data": data if data is not None else (SAMPLES / fname).read_text(encoding="utf-8"),
                "filename": fname, **extra}
        cd = c.post(f"/api/card/{method}", json=body).json()
        if "card" not in cd:
            return cd, None
        r = c.post(f"/api/run/{method}", json={**body, "columns": cd["card"]["columns"],
                                               "codes": cd["card"]["codes"], "settings": settings or {}})
        return cd, r.json()

    # ---- catalogue ------------------------------------------------------------------------
    cat = c.get("/api/methods").json()
    ids = {m["id"] for m in cat["methods"]}
    bad = [] if ids == LIBRARY else [f"methods {sorted(ids ^ LIBRARY)}"]
    for m in cat["methods"]:
        if m["label"] not in ("tested", "checked") or m["mode"] not in ("analyse", "plan"):
            bad.append(f"{m['id']}: label {m['label']}, mode {m['mode']}")
        for i in m["inputs"]:
            if not i["reason"].strip() or (i["default"] is None and not i["required"]
                                           and i["name"] != "cv_wt"):
                bad.append(f"{m['id']}.{i['name']}: no reason or no default")
    want_checked = {"nti", "ratio", "langmuir", "emd", "ivrt", "plan_rsabe", "plan_nti"}
    got_checked = {m["id"] for m in cat["methods"] if m["label"] == "checked"}
    if got_checked != want_checked:
        bad.append(f"checked methods {sorted(got_checked)}")
    idx = ROOT / "data" / "index" / "psg_index.json"
    if idx.exists():
        known = {a for v in json.loads(idx.read_text(encoding="utf-8")).values()
                 for a in v.get("statistical_approaches", [])} | {"clinical"}
        bad += [f"{m['id']}: PSG approach {a!r} unknown" for m in cat["methods"] for a in m["psg"] if a not in known]
    checks.append(("Catalogue: all 15 library methods offered; every input has a reason and a default or is "
                   "required (K19); NTI and scaled Plan labelled checked (S8); bootstrap f2 tested (Noce 2020)",
                   not bad, "; ".join(bad) or f"{len(ids)} methods, "
                   f"{sum(len(m['inputs']) for m in cat['methods'])} inputs, health {c.get('/api/health').json()}"))

    # ---- parity with the library --------------------------------------------------------------
    pk = [("abe", "abe_2x2_dataset_A.csv", {}, lambda r: abe(r)),
          ("abe", "abe_replicate_DS02_ema.csv", {}, lambda r: abe(r)),
          ("mixed", "mixed_fda_ema_set_I.csv", {"already_log": True}, lambda r: mixed_abe(r, log=False)),
          ("rsabe", "rsabe_ema_set_I.csv", {}, lambda r: rsabe(r)),
          ("nti", "nti_DS05.csv", {}, lambda r: nti(r)),
          ("pbe", "pbe_020929_example.csv", {"already_log": True}, lambda r: pbe(r, log=False)),
          ("f2", "f2_shah1998_test1.csv", {}, lambda r: f2(*_f2_args(r))),
          ("f2", "f2_shah1998_test1.csv", {"agency": "EMA"}, lambda r: f2(*_f2_args(r), rule="EMA")),
          ("bootf2", "f2_shah1998_test1.csv", {"B": 5000}, lambda r: boot_f2(*_f2_args(r), B=5000))]
    bad = []
    for meth, fname, st, lib in pk:
        cd, j = card_run(meth, fname, st)
        want = lib(_rows(fname))
        if j is None or "result" not in j:
            bad.append(f"{meth} {fname}: {cd if j is None else j}")
        elif j["result"]["summary"] != _plain(want.summary) or j["result"]["passed"] != want.passed:
            bad.append(f"{meth} {fname}: summary differs")
    forms = [("clinical", {"c_t": 60, "n_t": 100, "c_r": 55, "n_r": 100}, diff_rates(60, 100, 55, 100)),
             ("plan_abe", {"cv": 0.3}, sample_size_abe(0.3, 0.95)),
             ("plan_abe", {"cv": 0.45, "design": "2x2x4", "agency": "EMA", "dropout": 0.1},
              sample_size_abe(0.45, 0.95, design="2x2x4", agency="EMA", dropout=0.1)),
             ("plan_rsabe", {"cv_wr": 0.45}, sample_size_scaled("rsabe", 0.45, 0.90)),
             ("plan_nti", {"cv_wr": 0.10}, sample_size_scaled("nti", 0.10, 0.95))]
    for meth, st, want in forms:
        j = c.post(f"/api/run/{meth}", json={"settings": st}).json()
        if "result" not in j or j["result"]["summary"] != _plain(want.summary) or j["result"]["passed"] != want.passed:
            bad.append(f"{meth} {st}: {j.get('error') or 'summary differs'}")
    _, j = card_run("abe", "abe_2x2_dataset_A.csv")
    if j["report_md"] != to_markdown(abe(_rows("abe_2x2_dataset_A.csv")), source="abe_2x2_dataset_A.csv",
                                     plain=plain_statistics("abe", _rows("abe_2x2_dataset_A.csv"))):
        bad.append("ABE report is not the library's report")
    # the same table as an Excel upload (base64)
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    rows = list(csv.reader((SAMPLES / "abe_2x2_dataset_A.csv").read_text(encoding="utf-8").splitlines()))
    for r in rows:
        ws.append([r[0], int(r[1]), r[2], float(r[3])] if r[0] != "subject" else r)
    buf = io.BytesIO()
    wb.save(buf)
    xb = {"data_b64": base64.b64encode(buf.getvalue()).decode(), "filename": "study.xlsx"}
    cd = c.post("/api/card/abe", json=xb).json()
    jx = c.post("/api/run/abe", json={**xb, "columns": cd["card"]["columns"], "codes": cd["card"]["codes"]}).json()
    if jx.get("result", {}).get("summary") != j["result"]["summary"]:
        bad.append(f"Excel upload: {jx.get('error') or 'summary differs'}")
    checks.append(("Parity: every method through the app equals the library on the same data (9 table runs, "
                   "5 forms), pasted and as Excel; the report is the library's",
                   not bad, "; ".join(bad) or "ABE 2x2 + replicate, FDA mixed, RSABE, NTI, PBE, f2 FDA + EMA, "
                   "bootstrap f2, clinical, Plan ABE x2, RSABE, NTI: identical"))

    # ---- labels and adjustments ---------------------------------------------------------------
    bad = []
    plain = card_run("abe", "abe_2x2_dataset_A.csv")[1]
    adj = card_run("abe", "abe_2x2_dataset_A.csv", {"alpha": 0.10})[1]
    if not (adj["label"] == "adjusted" and adj["base_label"] == "tested" and len(adj["changes"]) == 1
            and adj["standard"]["summary"] == plain["result"]["summary"]
            and adj["report_md"].startswith("# Adjusted result") and "standard method gives" in adj["report_md"]):
        bad.append(f"alpha 0.10: {adj['label']}, {adj['changes']}")
    ex = card_run("abe", "abe_2x2_dataset_A.csv", {"exclude": [{"subject": "3", "reason": "vomited at 2 h"}]})[1]
    used = {str(r["subject"]) for r in ex["result"]["data"]}
    if not (ex["label"] == "adjusted" and "3" not in used and "vomited at 2 h" in ex["report_md"]
            and ex["standard"]["summary"] == plain["result"]["summary"]):
        bad.append(f"exclusion: {ex['label']}, subject 3 in data: {'3' in used}")
    either = card_run("f2", "f2_shah1998_test1.csv", {"fda_reading": "either"})[1]
    fda = card_run("f2", "f2_shah1998_test1.csv")[1]
    if not (either["label"] == "adjusted" and either["standard"]["summary"] == fda["result"]["summary"]
            and either["result"]["summary"]["rule"] == "FDA-either"):
        bad.append(f"f2 FDA either: {either['label']}")
    ema_either = card_run("f2", "f2_shah1998_test1.csv", {"agency": "EMA", "fda_reading": "either"})[1]
    if ema_either["label"] != "tested" or ema_either["changes"]:
        bad.append(f"f2 EMA ignores the FDA reading: {ema_either['label']} {ema_either['changes']}")
    for st, want_early, want_label in (({}, "15", "tested"), ({"agency": "EMA"}, "10", "tested"),
                                       ({"agency": "WHO"}, "10", "tested"),
                                       ({"agency": "EMA", "early": "15"}, "15", "adjusted"),
                                       ({"agency": "FDA", "early": "first"}, "first", "adjusted")):
        e_ = card_run("f2", "f2_shah1998_test1.csv", st)[1]
        if e_["settings"]["early"] != want_early or e_["label"] != want_label:
            bad.append(f"f2 early points {st}: {e_['settings']['early']}, {e_['label']}")
    bfda = card_run("bootf2", "f2_shah1998_test1.csv", {"agency": "FDA", "B": 5000})[1]
    if bfda["label"] != "adjusted" or bfda["base_label"] != "tested":
        bad.append(f"bootstrap f2 with FDA time points: {bfda['label']}")
    for st, want in (({"cv": 0.3, "design": "parallel"}, "checked"), ({"cv": 0.3, "design": "2x2x4", "agency": "EMA"},
                     "checked"), ({"cv": 0.3, "design": "2x2x4"}, "tested"), ({"cv": 0.3, "lower": 0.9, "upper": 1.11},
                     "adjusted")):
        got = c.post("/api/run/plan_abe", json={"settings": st}).json()["label"]
        if got != want:
            bad.append(f"Plan ABE {st}: {got} vs {want}")
    checks.append(("Labels (K7, S8, S9): adjusted lists each change and carries the standard result; FDA's "
                   "'either' reading is adjusted, EMA ignores it; Plan ABE is tested only where Davit 2012 is",
                   not bad, "; ".join(bad) or "alpha, exclusion, f2 reading, bootstrap time points, 4 Plan cells"))

    # ---- the criteria step and the explanations (owner, 2026-11-08, E5, E9, C1) ---------------
    bad = []
    n_inputs = 0
    for m in cat["methods"]:
        crit = [i for i in m["inputs"] if i["step"] == "criteria"]
        if not crit and not m["fixed"]:
            bad.append(f"{m['id']}: no criteria and nothing listed as fixed")
        for i in m["inputs"]:
            n_inputs += 1
            e = i.get("explain") or {}
            if not all((e.get(k) or "").strip() for k in ("what", "effect", "standard")) or not (e.get("source") or {}).get("text"):
                bad.append(f"{m['id']}.{i['name']}: explanation incomplete")
            elif e["source"]["url"] and not e["source"]["url"].startswith("https://"):
                bad.append(f"{m['id']}.{i['name']}: source link")
    by = {m["id"]: m for m in cat["methods"]}
    if any(i["step"] == "criteria" for k in ("rsabe", "nti") for i in by[k]["inputs"]):
        bad.append("RSABE or NTI criteria are changeable")
    if {"alpha", "sigma_t0"} & {i["name"] for i in by["pbe"]["inputs"]}:
        bad.append("alpha or the scaling constant is changeable for PBE")
    pb = "pbe_020929_example.csv"
    std = {"already_log": True}
    e_ = card_run("pbe", pb, {**std, "epsilon": 0.02})[1]
    if not (e_["label"] == "adjusted" and any("variance term" in x for x in e_["changes"]) and e_["standard"] is not None
            and abs(e_["result"]["settings"]["theta_p"] - ((math.log(1.11) ** 2 + 0.02) / 0.01)) < 1e-12):
        bad.append(f"PBE epsilon 0.02: {e_.get('error') or e_['label']}")
    l_ = card_run("pbe", pb, {**std, "limit": 1.25})[1]
    if l_.get("label") != "adjusted":
        bad.append(f"PBE common limit 1.25: {l_}")
    r_ = card_run("pbe", pb, {**std, "limit": 1.2})[1]
    if "justification" not in r_.get("error", ""):
        bad.append(f"PBE limit 1.2 without a justification: {r_.get('label')}")
    w_ = card_run("pbe", pb, {**std, "limit": 1.2, "justification": "Agreed with the agency"})[1]
    if w_.get("label") != "adjusted" or "Agreed with the agency" not in w_["report_md"]:
        bad.append("the justification is not in the report")
    ab = "abe_2x2_dataset_A.csv"
    for st, want in (({"lower": 0.85, "upper": 1.1765}, "adjusted"), ({"lower": 0.82, "upper": 1.22}, "refused"),
                     ({"lower": 0.82, "upper": 1.22, "justification": "x"}, "adjusted"), ({"alpha": 0.1}, "adjusted")):
        g_ = card_run("abe", ab, st)[1]
        if ("refused" if "error" in g_ else g_["label"]) != want:
            bad.append(f"ABE {st}: {g_.get('error') or g_['label']}")
    f_ = "f2_shah1998_test1.csv"
    if "justification" not in card_run("f2", f_, {"limit": 55})[1].get("error", ""):
        bad.append("f2 limit 55 without a justification")
    if card_run("f2", f_, {"early_cv": 25})[1].get("label") != "adjusted":
        bad.append("f2 CV limit not adjusted")
    if card_run("bootf2", f_, {"B": 5000, "level": 0.95})[1].get("label") != "adjusted":
        bad.append("bootstrap level not adjusted")
    cl = {"c_t": 60, "n_t": 100, "c_r": 55, "n_r": 100}
    for st in ({"yates": False}, {"z": 1.96}):
        if c.post("/api/run/clinical", json={"settings": {**cl, **st}}).json().get("label") != "adjusted":
            bad.append(f"clinical {st} not adjusted")
    if c.post("/api/run/plan_abe", json={"settings": {"cv": 0.3, "lower": 0.82, "upper": 1.22}}).json().get("label") != "adjusted":
        bad.append("Plan asks for a justification")
    checks.append(("Criteria step: every input has the four-line explanation; RSABE, NTI, PBE's alpha and scaling fixed; any change "
                   "to a criterion, the variance term allowance included, is adjusted; a limit outside the common ones needs a "
                   "justification, printed in the report", not bad, "; ".join(bad) or f"{n_inputs} inputs explained"))

    # ---- one PBE per distance (F3); FDA's own limits and a negative mean through the app (F7, F6) ----
    bad = []
    lines = ["product,batch,unit,Distance,D50"]
    for p, sh in (("T", 0.02), ("R", 0.0)):
        for b in (1, 2, 3):
            for u in range(1, 11):
                for d in (3, 6):
                    lines.append(f"{p},{b},{u},{d},{30 + d + sh * 30 + 1.5 * math.sin(3 * b + 5 * u + d):.4f}")
    dist = "\n".join(lines)
    cd3 = c.post("/api/card/pbe", json={"data": dist}).json()["card"]
    if cd3["questions"] or cd3["columns"]["distance"] != "Distance" or cd3["columns"]["value"] != ["D50"]:
        bad.append(f"distance card: {cd3}")
    body3 = {"data": dist, "columns": cd3["columns"], "codes": cd3["codes"], "values": ["D50"]}
    split = c.post("/api/run/pbe", json=body3).json()
    if [e["endpoint"] for e in split.get("endpoints", [])] != ["D50, Distance: 3", "D50, Distance: 6"]:
        bad.append(f"distance runs: {split.get('error') or list(split)}")
    else:
        for e, d in zip(split["endpoints"], ("3", "6")):
            lib_rows = [{"product": r["product"], "batch": r["batch"], "container": r["unit"], "value": r["D50"]} for r in csv.DictReader(io.StringIO(dist)) if r["Distance"] == d]
            if e["result"]["summary"] != _plain(pbe(lib_rows).summary):
                bad.append(f"distance {d}: differs from the library")
    if c.post("/api/run/pbe", json={**body3, "columns": {**cd3["columns"], "distance": None}}).status_code != 422:
        bad.append("both distances pooled without a distance column")
    blank = dist.replace("T,1,1,3,", "T,1,1,,", 1)
    if c.post("/api/run/pbe", json={**body3, "data": blank}).status_code != 422:
        bad.append("a blank distance accepted")
    tbl = "product,value\n" + "\n".join(f"{p},{v}" for p, vs in (("T", (101.0, 98.0, 104.0, 99.0, 102.0, 97.0)), ("R", (100.0, 103.0, 96.0, 99.0, 101.0, 98.0))) for v in vs)
    cd4 = c.post("/api/card/ratio", json={"data": tbl}).json()["card"]
    base = {"data": tbl, "columns": cd4["columns"], "codes": cd4["codes"], "values": ["value"]}
    if c.post("/api/run/ratio", json={**base, "settings": {"lower": 0.80, "upper": 1.20, "decision": "interval"}}).status_code != 422:
        bad.append("0.80 to 1.20 accepted with no justification and no FDA row")
    k2 = c.post("/api/run/ratio", json={**base, "fda_row": "BIND.K2"}).json()
    if k2.get("label") != "checked" or k2.get("changes") or "0.8 to 1.2" not in k2.get("result", {}).get("criterion", "") \
            or not any("does not state whether" in n for n in k2["result"]["notes"]):
        bad.append(f"BIND.K2: {k2.get('label')} {k2.get('changes')}")
    ar = c.post("/api/run/ratio", json={**base, "fda_row": "BIND.K2", "settings": {"scale": "arithmetic"}}).json()
    if ar.get("label") != "checked" or ar["settings"]["scale"] != "arithmetic":
        bad.append("arithmetic counted as a change where FDA states no scale")
    if c.post("/api/run/ratio", json={**base, "fda_row": "BIND.K2", "settings": {"lower": 0.85}}).status_code != 422:
        bad.append("a limit changed from FDA's without a justification")
    if c.post("/api/run/ratio", json={**base, "fda_row": "NOPE"}).status_code != 422 or c.post("/api/run/pbe", json={**body3, "fda_row": "BIND.K2"}).status_code != 422:
        bad.append("an unknown row, or a row for another method, accepted")
    fall = "product,value\n" + "\n".join(f"{p},{v}" for p, vs in (("T", (-3.1, -2.8, -3.4, -2.9, -3.0, -3.2)), ("R", (-3.0, -3.3, -2.7, -3.1, -2.9, -3.0))) for v in vs)
    cd5 = c.post("/api/card/ratio", json={"data": fall}).json()["card"]
    cl = c.post("/api/run/ratio", json={"data": fall, "columns": cd5["columns"], "codes": cd5["codes"], "values": ["value"], "fda_row": "CL.ABS.REF"}).json()
    rows_ = [{"product": r["product"], "value": r["value"]} for r in csv.DictReader(io.StringIO(fall))]
    if cl.get("label") != "checked" or cl.get("result", {}).get("summary") != _plain(ratio_of_means(rows_, scale="arithmetic", decision="interval", limits=(0.80, 1.25)).summary):
        bad.append(f"a fall from baseline: {cl.get('error') or cl.get('label')}")
    # outliers where no logarithm exists (owner, 2026-11-09)
    fall_v = [-3.1, -2.8, -3.4, -2.9, -3.0, -3.2, -30.0, -2.7]
    fr = [{"product": "T", "value": v} for v in fall_v] + [{"product": "R", "value": v} for v in (-3.0, -3.3, -2.7, -3.1, -2.9, -3.0, -3.2, -2.8)]
    pl_ = plain_statistics("ratio", fr)
    s_ = sorted(fall_v)
    q_ = lambda p: s_[int((len(s_) - 1) * p)] + (s_[min(int((len(s_) - 1) * p) + 1, len(s_) - 1)] - s_[int((len(s_) - 1) * p)]) * ((len(s_) - 1) * p - int((len(s_) - 1) * p))
    q1_, q3_ = q_(.25), q_(.75)
    hand_ = [v for v in fall_v if v < q1_ - 1.5 * (q3_ - q1_) or v > q3_ + 1.5 * (q3_ - q1_)]
    if [o["value"] for o in pl_["outliers"]] != hand_ or hand_ != [-30.0] or not any("the raw scale" in n and "possible outlier" in n for n in pl_["notes"]):
        bad.append(f"no logarithm: {pl_['outliers']} against {hand_}")
    pos_ = plain_statistics("ratio", [{"product": x["product"], "value": -x["value"]} for x in fr])
    if not any("the log scale" in n and "possible outlier" in n and "raw" not in n for n in pos_["notes"]):
        bad.append("positive data no longer fenced on the log scale")
    checks.append(("Distance and FDA's limits: one PBE per distance equals the library and is reported side by side; two distances are never pooled; FDA's limits for a catalogue row need "
                   "no justification and are not an adjustment; the same limits without the row, or a change from them, do need one; a fall from baseline runs",
                   not bad, "; ".join(bad) or "2 distances, 60 rows each"))

    # ---- equilibrium binding, Langmuir (owner, 2026-11-14) -----------------------------------------
    bad = []
    from be_calc.langmuir import langmuir
    lg = (SAMPLES / "langmuir_simulated_sevelamer.csv").read_text(encoding="utf-8")
    cdl = c.post("/api/card/langmuir", json={"data": lg, "filename": "b.csv"}).json()["card"]
    want_cols = {"product": "product", "replicate": "set", "conc": "initial_mM", "ceq": "unbound_mM", "value": ["bound_mmol_per_g"]}
    if any(cdl["columns"].get(k) != v for k, v in want_cols.items()) or cdl["questions"]:
        bad.append(f"card: {cdl['columns']} {cdl['questions']}")
    lrows = [{"product": r["product"], "replicate": r["set"], "conc": r["initial_mM"], "ceq": r["unbound_mM"], "value": r["bound_mmol_per_g"]}
             for r in csv.DictReader(io.StringIO(lg))]
    basel = {"data": lg, "columns": cdl["columns"], "codes": cdl["codes"], "values": ["bound_mmol_per_g"]}
    one = c.post("/api/run/langmuir", json=basel).json()
    if one.get("label") != "checked" or one["result"]["summary"] != _plain(langmuir(lrows).summary):
        bad.append(f"parity: {one.get('error') or one.get('label')}")
    if not any(g["label"].startswith("T, concentration") for g in (one.get("plain") or {}).get("groups", [])):
        bad.append("plain statistics not by concentration")
    fda_ = c.post("/api/run/langmuir", json={**basel, "fda_row": "BIND.K2"}).json()
    if fda_.get("label") != "checked" or fda_.get("changes") or "0.8 to 1.2" not in fda_["result"]["criterion"]:
        bad.append(f"BIND.K2 row: {fda_.get('label')} {fda_.get('changes')}")
    if c.post("/api/run/langmuir", json={**basel, "settings": {"scale": "arithmetic", "fit": "nonlinear"}}).json().get("label") != "checked":
        bad.append("arithmetic or the nonlinear fit counted as an adjustment")
    la_ = c.post("/api/run/langmuir", json={**basel, "fda_row": "BIND.K2.NL"}).json()
    if la_.get("label") != "checked" or la_["result"]["passed"] is not None or "No limits stated" not in la_["result"]["criterion"]:
        bad.append(f"lanthanum (no limits): {la_.get('error') or la_.get('label')} {la_.get('result', {}).get('passed')}")
    ema_ = c.post("/api/run/langmuir", json={**basel, "settings": {"lower": 0.90, "upper": 1.10}}).json()
    if ema_.get("label") != "adjusted" or ema_.get("standard") is None:
        bad.append(f"EMA +/-10% preset: {ema_.get('error') or ema_.get('label')}")
    if c.post("/api/run/ratio", json={**basel, "fda_row": "BIND.K2.NL"}).status_code != 422:
        bad.append("the no-limits row accepted by the ratio method")
    if c.post("/api/run/langmuir", json={**basel, "fda_row": "PD.TR"}).status_code != 422:
        bad.append("a non-binding FDA row accepted")
    two = "\n".join([lg.splitlines()[0] + ",pH"] + [ln + ",4.0" for ln in lg.splitlines()[1:]] + [ln + ",7.0" for ln in lg.splitlines()[1:]])
    cd2 = c.post("/api/card/langmuir", json={"data": two}).json()["card"]
    sp = c.post("/api/run/langmuir", json={"data": two, "columns": cd2["columns"], "codes": cd2["codes"], "values": ["bound_mmol_per_g"]}).json()
    if cd2["columns"].get("condition") != "pH" or [e["endpoint"] for e in sp.get("endpoints", [])] != ["bound_mmol_per_g, pH: 4.0", "bound_mmol_per_g, pH: 7.0"] \
            or any(e["result"]["summary"] != one["result"]["summary"] for e in sp["endpoints"]):
        bad.append(f"conditions: {cd2['columns'].get('condition')} {sp.get('error') or [e['endpoint'] for e in sp.get('endpoints', [])]}")
    flagged = (one.get("plain") or {}).get("outliers") or []
    if flagged:
        pick_ = flagged[0]
        ex_ = c.post("/api/run/langmuir", json={**basel, "picked": {"": [{"key": pick_["drop"], "reason": "assay failure"}]}}).json()
        prod_, set_ = pick_["drop"].split("|")
        kept_ = [r for r in lrows if not (r["product"] == prod_ and r["replicate"] == set_)]
        if ex_.get("label") != "adjusted" or ex_["result"]["summary"] != _plain(langmuir(kept_).summary):
            bad.append(f"excluding {pick_['drop_label']}: {ex_.get('error') or ex_.get('label')}")
    else:
        bad.append("the example flags no value, so exclusion is not exercised")
    checks.append(("Equilibrium binding: the card finds product, set, initial and unbound concentration and the amount bound; the run equals "
                   "the library; plain statistics by concentration; FDA's k2 row (80-120%) is no adjustment, nor is arithmetic or the "
                   "nonlinear fit; lanthanum's row (no limits) gives the interval with no verdict; EMA's +/-10% runs as an adjusted preset; a "
                   "condition column gives one analysis each; excluding a flagged value drops its whole set",
                   not bad, "; ".join(bad) or f"k2 ratio {one['result']['summary']['ratio']:.4f}, {len(flagged)} flagged"))

    # ---- size distribution profiles, EMD then PBE (owner, 2026-11-14) -----------------------------
    bad = []
    from be_calc.emd import emd_pbe
    ps = (SAMPLES / "emd_simulated_bimodal.csv").read_text(encoding="utf-8")
    cde = c.post("/api/card/emd", json={"data": ps, "filename": "p.csv"}).json()["card"]
    want_e = {"product": "product", "batch": "batch", "container": "sample", "stage": "replicate", "size": "size_um", "value": ["volume_pct"]}
    if any(cde["columns"].get(k) != v for k, v in want_e.items()) or cde["questions"]:
        bad.append(f"card: {cde['columns']} {cde['questions']}")
    erows = [{"product": r["product"], "batch": r["batch"], "container": r["sample"], "stage": r["replicate"], "size": r["size_um"],
              "value": r["volume_pct"]} for r in csv.DictReader(io.StringIO(ps))]
    basee = {"data": ps, "columns": cde["columns"], "codes": cde["codes"], "values": ["volume_pct"]}
    eo = c.post("/api/run/emd", json=basee).json()
    if eo.get("label") != "checked" or eo["result"]["summary"] != _plain(emd_pbe(erows).summary):
        bad.append(f"parity: {eo.get('error') or eo.get('label')}")
    pl_ = eo.get("plain") or {}
    if [g["label"] for g in pl_.get("groups", [])][:4] != ["T, batch 1", "T, batch 2", "T, batch 3", "T, all"]             or abs(next(g["mean"] for g in pl_["groups"] if g["label"] == "T, all") - eo["result"]["summary"]["mean_emd_T"]) > 1e-12             or len((pl_.get("profiles") or {}).get("T", [])) != 40 or not any("distance to the reference centre" in n for n in pl_.get("notes", [])):
        bad.append("plain statistics do not describe the distances, or no mean profiles")
    if c.post("/api/run/emd", json={**basee, "settings": {"locations": "linear"}}).json().get("label") != "checked":
        bad.append("linear locations counted as an adjustment")
    os_ = c.post("/api/run/emd", json={**basee, "settings": {"one_sided": True}}).json()
    if os_.get("label") != "adjusted" or os_.get("standard") is None or os_["result"]["summary"] != _plain(emd_pbe(erows, one_sided=True).summary):
        bad.append(f"one-sided PBE: {os_.get('error') or os_.get('label')}")
    ad = c.post("/api/run/emd", json={**basee, "settings": {"epsilon": 0.02}}).json()
    if ad.get("label") != "adjusted" or ad.get("standard") is None:
        bad.append(f"epsilon 0.02: {ad.get('error') or ad.get('label')}")
    from be_calc import catalogue as CGe
    if CGe.available():          # the catalogue is built from the corpus; a checkout without data/ skips this part
        v_e = c.post("/api/catalogue/psg", json={"key": "050790"}).json()
        pe_ = [p for t in v_e["tests"] for p in t["params"] if p["row"] == "PSD.EMD"]
        if not pe_ or pe_[0]["method"] != "emd" or not pe_[0]["prefill"]:
            bad.append(f"cyclosporine 050790: {[(p['method'], p['prefill']) for p in pe_]}")
    checks.append(("Size distribution profiles: the card finds product, batch, sample, replicate, size and amount; the run equals the "
                   "library; plain statistics describe each profile's distance by batch, with the mean profiles; log or linear locations are not adjustments, a PBE change or FDA's one-sided PBE is; the EMD rows of the "
                   "guidances pre-fill it", not bad, "; ".join(bad) or f"upper bound {eo['result']['summary']['upper_bound_95']:.4f}"))

    # ---- IVRT by USP <1724> (owner, 2026-11-15) -------------------------------------------------------
    bad = []
    from be_calc.ivrt import ivrt as ivrt_lib
    ex_ = c.get("/api/example/ivrt").json()
    cdi = c.post("/api/card/ivrt", json={"data": ex_["data"], "filename": ex_["filename"]}).json()["card"]
    ri = c.post("/api/run/ivrt", json={"data": ex_["data"], "columns": cdi["columns"], "codes": cdi["codes"], "values": cdi["columns"]["value"]}).json()
    lrows_ = [{"product": r["product"], "cell": r["cell"], "value": r["slope"]} for r in csv.DictReader(io.StringIO(ex_["data"]))]
    if ri.get("label") != "checked" or ri["result"]["summary"] != _plain(ivrt_lib(lrows_).summary)             or round(ri["result"]["summary"]["ci_lower"], 4) != 1.0343:
        bad.append(f"SUPAC-SS example through the app: {ri.get('error') or ri.get('label')}")
    adj_ = c.post("/api/run/ivrt", json={"data": ex_["data"], "columns": cdi["columns"], "codes": cdi["codes"], "values": cdi["columns"]["value"],
                                        "settings": {"lower": 0.80, "upper": 1.25, "justification": "check"}}).json()
    if adj_.get("label") != "adjusted" or adj_.get("standard") is None:
        bad.append(f"80-125% for IVRT: {adj_.get('error') or adj_.get('label')}")
    from be_calc import catalogue as CG_
    keys_ = sorted({k_ for k_, ts in CG_._data()["psgs"].items() for t in ts for p_ in t["parameters"] if p_["row"] == "IVRT.RATE"})[:5]
    ivr_ = [p_ for k_ in keys_ for t_ in (c.post("/api/catalogue/psg", json={"key": k_}).json().get("tests") or [])
            for p_ in t_["params"] if p_["row"] == "IVRT.RATE"]
    if CG_.available() and (len(ivr_) < 5 or any(p_["method"] != "ivrt" or not p_["prefill"] for p_ in ivr_)):
        bad.append(f"IVRT.RATE parameters of {keys_} not all pre-filled with IVRT")
    n_rate = sum(1 for ts in CG_._data()["psgs"].values() for t in ts for p_ in t["parameters"] if p_["row"] == "IVRT.RATE")
    checks.append(("IVRT: SUPAC-SS's example runs through the app and equals the library; another limit is adjusted with the standard "
                   "beside it; the catalogue's IVRT.RATE parameters pre-fill IVRT", not bad, "; ".join(bad) or f"{n_rate} IVRT.RATE parameters"))

    # ---- parameter first: the catalogue through the app (owner, 2026-11-09) -----------------------
    bad = []
    from be_calc import catalogue as CG
    if CG.available():
        key_ = json.loads((ROOT / "eval" / "stats_catalogue" / "pilot_answer_key_v2.json").read_text(encoding="utf-8"))
        n_p = 0
        for k_ in key_:
            v_ = c.post("/api/catalogue/psg", json={"key": k_}).json()
            if not v_.get("options") or not v_.get("tests"):
                bad.append(f"{k_}: no view")
                continue
            for t_ in v_["tests"]:
                if not set(t_["opts"]) <= set(v_["options"]):
                    bad.append(f"{k_}: study under an unknown option")
                for p_ in t_["params"]:
                    n_p += 1
                    if not isinstance(p_["stages"], list) or not isinstance(p_["quote"], str) or not isinstance(p_["page"], int):
                        bad.append(f"{k_} {p_['name']}: field of the wrong type for the screen")
                    if p_["prefill"] and p_["method"] not in service.METHODS:
                        bad.append(f"{k_} {p_['name']}: pre-fills {p_['method']}")
                    if p_["status"] in ("build", "show") and p_["prefill"]:
                        bad.append(f"{k_} {p_['name']}: pre-filled with nothing to run")
        if c.get("/api/catalogue/psg").status_code not in (404, 405):
            bad.append("the product can be sent in a GET")
        if c.post("/api/catalogue/psg", json={"key": "nope"}).status_code != 422:
            bad.append("an unknown product accepted")
        v_ = c.post("/api/catalogue/psg", json={"key": "020762"}).json()
        o1 = [t for t in v_["tests"] if "Option 1" in t["opts"]]
        drop_ = next(t for t in o1 if t["title"].startswith("Droplet"))
        if [p["method"] for p in drop_["params"]] != ["pbe", "pbe"] or not drop_["params"][0]["quote"] or drop_["params"][0]["page"] < 1:
            bad.append(f"Nasonex droplet: {drop_['params'][0]}")
        small_ = next(t for t in o1 if t["title"].startswith("Drug in small"))
        if not small_["params"][0]["settings"].get("one_sided"):
            bad.append("one-sided PBE is not pre-filled")
        clin_ = next(t for t in v_["tests"] if "clinical" in t["title"].lower())
        if clin_["params"][0]["fda_row"] != "CL.ABS.REF" or clin_["params"][0]["fda"]["criteria"]["scale"] != "arithmetic":
            bad.append(f"Nasonex clinical: {clin_['params'][0]['fda_row']}")
        cho = c.post("/api/catalogue/psg", json={"key": "016640_019669"}).json()
        k2_ = next(p for t in cho["tests"] for p in t["params"] if p["row"] == "BIND.K2")
        if k2_["method"] != "langmuir" or k2_["fda"]["scale_stated"] or k2_["fda"]["criteria"]["upper"] != 1.20:
            bad.append(f"cholestyramine k2: {k2_['method']} {k2_['fda']}")
        na_ = v_["option_notes"]
        if "In vitro bioequivalence studies" not in na_["Option 1"]["title"] or "Q1" not in na_["Option 1"]["text"] or not na_["Option 2"]["borrows"] or na_["Option 1"]["borrows"]:
            bad.append(f"Nasonex option notes: {na_}")
        if "Refer to" in na_["Option 2"]["title"] or "**" in str(na_) or "[1]" in str(na_):
            bad.append("option notes carry markup")
        co_ = c.post("/api/catalogue/psg", json={"key": "206619"}).json()
        if "paritaprevir" in co_["options"] or not any("paritaprevir" in o for o in co_["options"]):
            bad.append(f"a co-packaged name split into options: {co_['options']}")
        va_ = c.post("/api/catalogue/psg", json={"key": "003444"}).json()
        # Since 0.2.3 (owner's option review, 2026-11-13) the in vitro option carries the QCRT study FDA describes.
        if "In Vitro Option" not in va_["options"] or not any("In Vitro Option" in t["opts"] and "QCRT" in t["title"] for t in va_["tests"]):
            bad.append(f"003444: the in vitro option without its QCRT study: {va_['options']}")
        nv_ = c.post("/api/catalogue/psg", json={"key": "020762"}).json()
        if sum(1 for t in nv_["tests"] if (t.get("from") or {}).get("Option 2") == "Option 1") != 6:
            bad.append("Nasonex Option 2 does not show the six studies it borrows from Option 1")
        ad_ = next(p for t in c.post("/api/catalogue/psg", json={"key": "017874"}).json()["tests"] for p in t["params"] if p["row"] == "ADH.MEAN")
        if ad_["prefill"] or ad_["method"] is not None:
            bad.append("a method that is not built is pre-filled")
        rep_ = c.post("/api/run/ratio", json={**base, "fda_row": "BIND.K2", "guided": {"key": "016640_019669", "test": next(t["id"] for t in cho["tests"] if any(p["row"] == "BIND.K2" for p in t["params"])), "params": [k2_["name"]]}}).json()
        if not rep_.get("report_md", "").startswith("# What FDA asks") or k2_["quote"] not in rep_["report_md"]:
            bad.append(f"the report does not carry FDA's sentence: {rep_.get('error')}")
        if c.post("/api/run/ratio", json={**base, "guided": {"key": "016640_019669", "test": 999, "params": []}}).status_code != 422:
            bad.append("an unknown study accepted")
        detail_ = f"{len(key_)} guidances, {n_p} parameters"
    else:
        detail_ = "skipped: no catalogue in this checkout"
    checks.append(("Parameter first: every pilot guidance gives options, studies and parameters by POST only; only built methods are pre-filled; one-sided PBE, the design and FDA's limits carry "
                   "through; the report carries FDA's sentence, looked up on the server", not bad, "; ".join(bad) or detail_))

    # ---- finding the product: Knows' search, run on the real list (owner, 2026-11-09) ---------------
    bad = []
    detail_ = "ok"
    ps_src = (ROOT / "webapp" / "stats" / "frontend" / "src" / "productSearch.js")
    if "frontend/src/search.js" not in ps_src.read_text(encoding="utf-8") or "editDist" in (ROOT / "webapp" / "stats" / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8"):
        bad.append("Stats no longer uses Knows' search.js")
    if c.post("/api/psg/search", json={"q": "warfarin"}).status_code not in (404, 405):
        bad.append("a typed search can still reach the server")
    import shutil
    import subprocess
    if service._psgs() and shutil.which("node"):
        list_ = c.get("/api/psg/list").json()["psgs"]
        qs_ = ["Nasonex", "020762", "NDA 020762", "N020762", "mometasone, Nasonex", "MOMETASONE furoate nasal", "hydrocodone/acetaminophen", "hydrocodone acetaminophen",
               "016640", "estradiol", "budesonide", "amlodipine", "mometazone", "corticosteroids", "999999", "zzzzqqq", ""]
        js_ = ("import { prepare, findProducts } from " + json.dumps(ps_src.as_uri()) + ";let s='';for await(const x of process.stdin)s+=x;const {list,qs}=JSON.parse(s);const P=prepare(list);"
               "const o={};for(const q of qs){const r=findProducts(P,q);o[q]={keys:r.rows.map(x=>x.psg.k),names:r.rows.slice(0,1).map(x=>x.psg.d),note:r.note}};console.log(JSON.stringify(o))")
        run_ = subprocess.run(["node", "--input-type=module", "-e", js_], input=json.dumps({"list": list_, "qs": qs_}), capture_output=True, text=True, encoding="utf-8", timeout=120)
        if run_.returncode:
            bad.append(run_.stderr[:300])
        else:
            o_ = json.loads(run_.stdout)
            for q_ in ("Nasonex", "020762", "NDA 020762", "N020762", "mometasone, Nasonex", "MOMETASONE furoate nasal"):
                if "020762" not in o_[q_]["keys"]:
                    bad.append(f"{q_!r} does not find 020762")
            if not o_["hydrocodone/acetaminophen"]["keys"] or o_["hydrocodone/acetaminophen"]["keys"] != o_["hydrocodone acetaminophen"]["keys"]:
                bad.append("a slash changes the result")
            if o_["016640"]["keys"] != ["016640_019669"]:
                bad.append("part of a multi-RLD key not found")
            if len(o_["estradiol"]["keys"]) < 54:
                bad.append(f"estradiol cut to {len(o_['estradiol']['keys'])}")
            if o_["budesonide"]["names"] != ["Budesonide"]:
                bad.append(f"budesonide is not first: {o_['budesonide']['names']}")
            if not any(k for k in o_["amlodipine"]["keys"]):
                bad.append("a name without its salt finds nothing")
            if "020762" not in o_["mometazone"]["keys"] or "mometasone" not in o_["mometazone"]["note"]:
                bad.append(f"a misspelt name: {o_['mometazone']['note']!r}")
            if len(o_["corticosteroids"]["keys"]) < 50:
                bad.append("the drug class is not searched")
            if o_["999999"]["keys"] or o_["zzzzqqq"]["keys"]:
                bad.append("a wrong number or nonsense returned products")
            if len(o_[""]["keys"]) != len(list_) or len(list_) != len(service._psgs()):
                bad.append("the empty box does not list every guidance")
            detail_ = f"{len(list_)} guidances, {len(qs_)} queries"
    else:
        detail_ = "skipped: no index or no node here"
    checks.append(("Finding the product is Knows' search, in the browser: the typed words never reach the server; commas, slashes, NDA and N prefixes, salts, classes and capitals work; "
                   "a misspelt name says what it shows instead; a wrong number is never corrected; no cut-off", not bad, "; ".join(bad) or detail_))

    # ---- several endpoints, the plain statistics, outliers (E8, E10, R1) ------------------------
    bad = []
    lines = ["product,batch,unit,Ovality,Area"]
    for p, sh in (("T", 0.03), ("R", 0.0)):
        for b in (1, 2, 3):
            for u in range(1, 11):
                lines.append(f"{p},{b},{u},{1.2 + sh + 0.02 * math.sin(3 * b + 5 * u):.5f},"
                             f"{400 + 40 * sh + 9 * math.sin(7 * b + 11 * u) + (600 if p == 'R' and b == 2 and u == 7 else 0):.3f}")
    two = "\n".join(lines)
    cd2 = c.post("/api/card/pbe", json={"data": two}).json()["card"]
    if cd2["questions"] or cd2["columns"]["value"] != ["Ovality", "Area"] or cd2["columns"]["container"] != "unit":
        bad.append(f"no-stage card: {cd2}")
    body2 = {"data": two, "columns": cd2["columns"], "codes": cd2["codes"], "values": ["Ovality", "Area"]}
    multi = c.post("/api/run/pbe", json=body2).json()
    if [e["endpoint"] for e in multi.get("endpoints", [])] != ["Ovality", "Area"]:
        bad.append(f"two endpoints: {multi.get('error') or list(multi)}")
    else:
        for e in multi["endpoints"]:
            col = e["endpoint"]
            lib_rows = [{"product": r["product"], "batch": r["batch"], "container": r["unit"], "value": r[col]}
                        for r in csv.DictReader(io.StringIO(two))]
            if e["result"]["summary"] != _plain(pbe(lib_rows).summary):
                bad.append(f"{col}: differs from the library")
            if f"column {col}" not in e["report_md"] or f"column {col}" not in multi["report_md"]:
                bad.append(f"{col}: the report does not name the column")
        if len(multi["overview"]) != 2 or "T/R (geometric)" not in multi["overview_columns"] \
                or not multi["report_md"].startswith("# Results by endpoint"):
            bad.append("the overview of endpoints")
        area = multi["endpoints"][1]
        pl = area["plain"]
        sm = area["result"]["summary"]
        rt = pl["ratios"][0]["geometric"]
        if abs(rt - sm["geometric_mean_ratio"]) > 1e-9:
            bad.append(f"plain T/R {rt} vs the method's {sm['geometric_mean_ratio']}")
        ta = next(g for g in pl["groups"] if g["label"] == "T, all")
        if abs(ta["gm"] - sm["geometric_mean_T"]) > 1e-9 or ta["n"] != 30:
            bad.append("plain geometric mean vs the method's")
        if [o["id"] for o in pl["outliers"]] != ["batch 2, container 7"] or "Nothing was excluded" not in " ".join(pl["notes"]):
            bad.append(f"the planted outlier: {pl['outliers']}")
        if area["result"]["settings"]["life stages m"] != 1 or len(area["result"]["data"]) != 60:
            bad.append("the outlier was excluded, or the stage invented")
        if "### Plain statistics" not in area["report_md"]:
            bad.append("the report has no plain statistics")
        if len(pl["points"]) != 60 or {x["c"] for x in pl["points"]} != set(range(6)):
            bad.append("the chart points")
    # the picker: only what the primary analysis flagged, with a reason, and the primary result stays beside it
    area_col = {**body2, "values": ["Ovality", "Area"]}
    prim = c.post("/api/run/pbe", json=area_col).json()["endpoints"]
    pick = {"Area": [{"key": "R|2|7", "reason": "actuator fault"}]}
    redo = c.post("/api/run/pbe", json={**area_col, "picked": pick}).json()
    if "endpoints" not in redo:
        bad.append(f"picker: {redo}")
    else:
        ov2, ar2 = redo["endpoints"]
        if ov2["label"] != "tested" or ov2["result"]["summary"] != prim[0]["result"]["summary"]:
            bad.append("a pick on Area changed Ovality")
        if not (ar2["label"] == "adjusted" and ar2["picked"] and len(ar2["result"]["data"]) == 59
                and ar2["standard"]["summary"] == prim[1]["result"]["summary"] and "actuator fault" in ar2["report_md"]
                and [x["key"] for x in ar2["picker"]] == ["R|2|7"] and ar2["picker"][0]["picked"]):
            bad.append("the picked container: not adjusted, not removed, or the primary result missing")
    if "possible outlier" not in prim[1]["report_md"].split("## Appendix A")[1]:
        bad.append("Appendix A does not mark the flagged value")
    if "possible outlier" in prim[0]["report_md"].split("## Appendix A")[1]:
        bad.append("Appendix A marks a value nothing flagged")
    for name_, p_, word in (("not flagged", {"Area": [{"key": "T|1|1", "reason": "x"}]}, "flagged"),
                            ("no reason", {"Area": [{"key": "R|2|7", "reason": " "}]}, "reason")):
        rr = c.post("/api/run/pbe", json={**area_col, "picked": p_})
        if rr.status_code != 422 or word not in rr.json().get("error", ""):
            bad.append(f"picker, {name_}: {rr.status_code}")
    rt_ = c.post("/api/card/ratio", json={"data": "product,Angle\nT,50\nT,52\nR,49\nR,51\nT,51\nR,50"}).json()["card"]
    if rt_["questions"] or rt_["columns"]["value"] != ["Angle"]:
        bad.append(f"ratio of means needs only a product and values: {rt_}")
    rrun = c.post("/api/run/ratio", json={"data": "product,Angle\nT,50\nT,52\nR,49\nR,51\nT,51\nR,50", "columns": rt_["columns"],
                                          "codes": rt_["codes"]}).json()
    if rrun.get("label") != "checked" or "ci_lower" not in rrun["result"]["summary"] or rrun["plain"] is None:
        bad.append(f"ratio of means run: {rrun.get('error') or rrun.get('label')}")
    ex3 = card_run("abe", ab, {"exclude": [{"subject": "3", "reason": "vomited"}]})[1]
    if ex3["plain"]["groups"][0]["n"] != plain["plain"]["groups"][0]["n"] - 1:
        bad.append("an excluded subject is still in the plain statistics")
    stg = card_run("pbe", pb, std)[1]["plain"]
    if [g["label"] for g in stg["groups"][:3]] != ["T, batch 4, stage B", "T, batch 4, stage M", "T, batch 4, stage E"]:
        bad.append(f"life stages out of order: {[g['label'] for g in stg['groups'][:3]]}")
    fp = card_run("f2", f_)[1]["plain"]
    if not fp["groups"] or fp["ratios"][0]["label"][:4] != "Time":
        bad.append("f2 plain statistics")
    if c.post("/api/run/pbe", json={**body2, "values": []}).status_code != 422:
        bad.append("no endpoint accepted")
    checks.append(("Endpoints and plain statistics: several endpoints each equal the library, with one report; no life stage needed; "
                   "plain T/R and geometric means equal the method's; a planted outlier is noted and not excluded; stages in order B, M, E",
                   not bad, "; ".join(bad) or "2 endpoints, 60 rows; 1 outlier noted"))

    # ---- refusals ------------------------------------------------------------------------------
    bad = []
    data = (SAMPLES / "abe_2x2_dataset_A.csv").read_text(encoding="utf-8")
    cd = c.post("/api/card/abe", json={"data": data}).json()["card"]
    tries = {
        "missing CV": ("plan_abe", {"settings": {}}, "needed"),
        "unknown setting": ("plan_abe", {"settings": {"cv": 0.3, "power": 0.9}}, "unknown setting"),
        "out of range": ("plan_abe", {"settings": {"cv": 0.3, "target": 1.5}}, "between"),
        "not a number": ("plan_abe", {"settings": {"cv": "thirty"}}, "a number"),
        "half a patient": ("clinical", {"settings": {"c_t": 60.5, "n_t": 100, "c_r": 55, "n_r": 100}}, "whole number"),
        "unknown method": ("anova", {"settings": {}}, "unknown method"),
        "no column card": ("abe", {"data": data}, "column card"),
        "unconfirmed code": ("abe", {"data": data.replace(",R,", ",REF?,"), "columns": cd["columns"],
                                     "codes": {"T": "T"}}, "not confirmed"),
        "exclusion without reason": ("abe", {"data": data, "columns": cd["columns"], "codes": cd["codes"],
                                             "settings": {"exclude": [{"subject": "3", "reason": " "}]}}, "reason"),
        "exclusion of nobody": ("abe", {"data": data, "columns": cd["columns"], "codes": cd["codes"],
                                        "settings": {"exclude": [{"subject": "999", "reason": "x"}]}}, "no subject"),
        "no data": ("abe", {"columns": cd["columns"]}, "no data"),
        "old Excel": ("abe", {"data_b64": base64.b64encode(b"\xd0\xcf\x11\xe0rest").decode(), "columns": cd["columns"]},
                      ".xls"),
    }
    for name, (meth, body, word) in tries.items():
        r = c.post(f"/api/run/{meth}", json=body)
        if r.status_code != 422 or word not in r.json().get("error", ""):
            bad.append(f"{name}: {r.status_code} {r.json()}")
    r = c.post("/api/card/clinical", json={"data": "a,b\n1,2"})
    if r.status_code != 422:
        bad.append(f"card for a form method: {r.status_code}")
    if c.post("/api/run/abe", content=b"not json", headers={"content-type": "application/json"}).status_code != 422:
        bad.append("bad JSON accepted")
    checks.append(("Refusals: missing, unknown, out-of-range, unconfirmed or malformed input is refused (422) "
                   "with a plain message, never guessed",
                   not bad, "; ".join(bad) or f"{len(tries) + 2} bad requests refused"))

    # ---- K5 / S7: nothing logged, nothing written ------------------------------------------------
    records, writes = [], []

    class Grab(logging.Handler):
        def emit(self, rec):
            records.append(rec.getMessage() + " " + str(rec.args) + " " + str(rec.exc_text or ""))

    watching = [False]

    def audit(event, args):
        if not watching[0]:
            return
        if event == "open" and len(args) >= 2:
            mode, flags = args[1], (args[2] if len(args) > 2 else 0) or 0
            if (isinstance(mode, str) and any(ch in mode for ch in "wax+")) or \
                    (flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND)):
                writes.append(str(args[0]))
        elif event in ("os.rename", "os.remove", "shutil.copyfile", "os.mkdir"):
            writes.append(f"{event} {args[0]}")

    sys.addaudithook(audit)
    root = logging.getLogger()
    old = root.level
    h = Grab(level=logging.DEBUG)
    root.addHandler(h)
    root.setLevel(logging.DEBUG)
    marked = data.replace("181.09", MARK_VALUE).replace("\n2,", f"\n{MARK},", 1)
    real_compute = service._compute
    try:
        watching[0] = True
        c.post("/api/psg/facts", json={"key": MARK})                             # a product looked at
        c.post("/api/psg/facts", json={"key": MARK})
        cdm = c.post("/api/card/abe", json={"data": marked}).json()["card"]
        c.post("/api/run/abe", json={"data": marked, "columns": cdm["columns"], "codes": cdm["codes"]})
        c.post("/api/run/abe", json={"data": marked.replace(",T,", f",{MARK},"), "columns": cdm["columns"],
                                     "codes": cdm["codes"]})                       # 422 quoting the code
        service._compute = lambda *a, **k: (_ for _ in ()).throw(RuntimeError(f"boom {MARK} {MARK_VALUE}"))
        r500 = c.post("/api/run/abe", json={"data": marked, "columns": cdm["columns"], "codes": cdm["codes"]})
    finally:
        watching[0] = False
        service._compute = real_compute
        root.removeHandler(h)
        root.setLevel(old)
    leaks = [x for x in records if MARK in x or MARK_VALUE in x]
    bad = []
    if leaks:
        bad.append(f"logged: {leaks[:2]}")
    if writes:
        bad.append(f"written: {writes[:3]}")
    if r500.status_code != 500 or MARK in r500.text:
        bad.append(f"500 response: {r500.status_code} {r500.text[:80]}")
    if not any("RuntimeError" in x for x in records):
        bad.append("the failure was not logged by type")
    src = (ROOT / "pillot" / "be_calc" / "service.py").read_text(encoding="utf-8")
    if re.search(r"\bprint\(|\blogging\b|\bopen\(|write_text|write_bytes", src):
        bad.append("service.py prints, logs or writes")
    checks.append(("K5 / S7: nothing the user sends is logged or written, also on a 422 that quotes a value and "
                   "on an internal failure (logged by type only)",
                   not bad, "; ".join(bad) or f"{len(records)} log records, none with the data; 0 file writes; "
                   "500 says nothing of the data"))

    # ---- limits --------------------------------------------------------------------------------
    bad = []
    big = c.post("/api/run/abe", content=b"{" + b" " * (A.MAX_BODY + 10) + b"}",
                 headers={"content-type": "application/json"})
    if big.status_code != 413:
        bad.append(f"body over the cap: {big.status_code}")
    over = "x" * (service.intake.MAX_BYTES + 1)
    r = c.post("/api/card/abe", json={"data": over})
    if r.status_code != 422 or "limit" not in r.json()["error"]:
        bad.append(f"file over 5 MB: {r.status_code}")
    old_cap, A.DAILY_CAP = A.DAILY_CAP, 2
    A._counts.clear()
    try:
        hdr = {"cf-access-authenticated-user-email": "Tester@Example.com"}
        codes = [c.post("/api/run/plan_abe", json={"settings": {"cv": 0.3}}, headers=hdr).status_code
                 for _ in range(3)]
        other = c.post("/api/run/plan_abe", json={"settings": {"cv": 0.3}},
                       headers={"cf-access-authenticated-user-email": "other@example.com"}).status_code
        kept = [k for k in A._counts if "tester" in str(k).lower()]
    finally:
        A.DAILY_CAP = old_cap
        A._counts.clear()
    if codes != [200, 200, 429] or other != 200:
        bad.append(f"daily limit: {codes}, other user {other}")
    if kept:
        bad.append("the email is kept in clear")
    checks.append(("Limits: 8 MB body cap (413), 5 MB file cap, per-email daily limit (429) keyed on a hash, "
                   "not the email",
                   not bad, "; ".join(bad) or "413; 5 MB refused; 200, 200, 429, another email 200"))

    # ---- Cloudflare Access (S2): only a verified token signs a user in --------------------------------
    import time as _time
    from cryptography.hazmat.primitives import hashes as _h
    from cryptography.hazmat.primitives.asymmetric import padding as _pad, rsa as _rsa
    import access as ACC

    def b64(b):
        return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

    def token(key, kid="k1", aud="AUD1", team="team1", exp=None, email="Tester@Example.com"):
        head = b64(json.dumps({"alg": "RS256", "kid": kid}).encode())
        body = b64(json.dumps({"aud": [aud], "iss": f"https://{team}.cloudflareaccess.com", "email": email,
                               "exp": exp or _time.time() + 600}).encode())
        sig = key.sign(f"{head}.{body}".encode(), _pad.PKCS1v15(), _h.SHA256())
        return f"{head}.{body}.{b64(sig)}"

    good_key = _rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_key = _rsa.generate_private_key(public_exponent=65537, key_size=2048)
    saved = (ACC.TEAM, ACC.AUD, ACC._fetch_keys, dict(ACC._keys))
    ACC.TEAM, ACC.AUD = "team1", "AUD1"
    ACC._fetch_keys = lambda: {"k1": good_key.public_key()}
    ACC._keys.update(at=0.0, keys={})
    bad = []
    try:
        hj = lambda t: {"cf-access-jwt-assertion": t}  # noqa: E731
        if c.get("/api/methods", headers=hj(token(good_key))).status_code != 200:
            bad.append("valid token refused")
        for name, hdr in (("no token", {}),
                          ("forged signature", hj(token(other_key))),
                          ("wrong audience", hj(token(good_key, aud="OTHER"))),
                          ("wrong team", hj(token(good_key, team="evil"))),
                          ("expired", hj(token(good_key, exp=_time.time() - 5))),
                          ("unknown key", hj(token(good_key, kid="k9"))),
                          ("email header only", {"cf-access-authenticated-user-email": "x@example.com"}),
                          ("garbage", hj("not.a.token"))):
            if c.get("/api/methods", headers=hdr).status_code != 401:
                bad.append(f"{name} accepted")
        if c.get("/api/health").status_code != 200:
            bad.append("health needs a token")
        # the daily limit counts the email inside the token, not a header beside it
        old_cap, A.DAILY_CAP = A.DAILY_CAP, 1
        A._counts.clear()
        h1 = {**hj(token(good_key, email="one@example.com")), "cf-access-authenticated-user-email": "spoof@example.com"}
        h2 = {**hj(token(good_key, email="one@example.com")), "cf-access-authenticated-user-email": "spoof2@example.com"}
        r1 = c.post("/api/run/plan_abe", json={"settings": {"cv": 0.3}}, headers=h1).status_code
        r2 = c.post("/api/run/plan_abe", json={"settings": {"cv": 0.3}}, headers=h2).status_code
        A.DAILY_CAP = old_cap
        A._counts.clear()
        if (r1, r2) != (200, 429):
            bad.append(f"limit keyed on the header, not the token: {r1}, {r2}")
    finally:
        ACC.TEAM, ACC.AUD, ACC._fetch_keys = saved[:3]
        ACC._keys.clear()
        ACC._keys.update(saved[3])
    if ACC.enabled():
        bad.append("Access left switched on")
    checks.append(("Cloudflare Access (S2): with the team and AUD set, API calls need a token signed by the team's key "
                   "for this app and not expired; a faked email header is not a sign-in; the limit counts the token's "
                   "email; off without settings",
                   not bad, "; ".join(bad) or "valid 200; no token, forged, wrong audience, wrong team, expired, "
                   "unknown key, header only, garbage: 401; health open; limit 200 then 429 across spoofed headers"))

    # ---- isolation -------------------------------------------------------------------------------
    app_src = (ROOT / "webapp" / "stats" / "backend" / "app.py").read_text(encoding="utf-8")
    imports = re.findall(r"^\s*(?:from|import)\s+([\w.]+)", app_src + "\n" + src, re.M)
    forbidden = [m for m in imports if re.search(r"hybrid|rag_query|engine|webapp\.backend|openai|anthropic|voyage", m)]
    checks.append(("Isolation (S3): the Stats app imports neither Knows' backend nor its answer path, nor a model "
                   "client", not forbidden, ", ".join(forbidden) or f"imports: {', '.join(sorted(set(imports)))}"))

    # ---- the PSG panel (S6): labelled fields only, POST only, the chosen method checked ----------
    bad = []
    if (ROOT / "data" / "index" / "psg_index.json").exists():
        w = c.post("/api/psg/facts", json={"key": "009218"}).json()
        if "nti_scaled_abe" not in [a["id"] for a in w["approaches"]]:
            bad.append(f"warfarin facts: {w['approaches']}")
        mx = c.post("/api/psg/facts", json={"key": "009048", "method": "abe"}).json()
        if "rsabe" not in mx["methods"] or "abe" in mx["methods"] or "RSABE" not in (mx.get("note") or ""):
            bad.append(f"methoxsalen 009048: {mx['methods']}, note {mx.get('note')}")
        wf = c.post("/api/psg/facts", json={"key": "009218", "method": "abe"}).json()
        if "NTI" not in (wf.get("note") or ""):
            bad.append(f"warfarin with ABE: note {wf.get('note')}")
        if c.post("/api/psg/facts", json={"key": "009218", "method": "nti"}).json().get("note"):
            bad.append("warfarin with NTI: a note where none is due")
        rs = (SAMPLES / "rsabe_ema_set_I.csv").read_text(encoding="utf-8")
        cdr = c.post("/api/card/rsabe", json={"data": rs}).json()["card"]
        jr = c.post("/api/run/rsabe", json={"data": rs, "columns": cdr["columns"], "codes": cdr["codes"],
                                            "psg": "009048"}).json()
        ja = c.post("/api/run/abe", json={"data": rs, "columns": cdr["columns"], "codes": cdr["codes"],
                                          "psg": "009048"}).json()
        if jr.get("psg_note") or not jr["report_md"].startswith("# Guidance checked") or "009048" not in jr["report_md"]:
            bad.append("RSABE run on 009048: guidance block missing or a note where none is due")
        if not ja.get("psg_note") or "Differs from the guidance" not in ja["report_md"]:
            bad.append("ABE run on 009048: the difference is not said")
        if c.post("/api/psg/facts", json={"key": "000000"}).status_code != 422:
            bad.append("unknown PSG not refused")
        if c.get("/api/psg/facts?key=009218").status_code not in (404, 405):
            bad.append("the search answers a GET (a product name in a URL)")
        detail = "warfarin 009218 NTI; methoxsalen 009048 RSABE; ABE flagged on both; report says which PSG"
    else:
        detail = "PSG index not in this checkout: skipped"
    checks.append(("PSG panel (S6): search and facts from the labelled fields, POST only; the chosen method is "
                   "checked against the PSG and the report says which guidance it was checked against",
                   not bad, "; ".join(bad) or detail))

    # ---- method sheets (owner 2026-11-07: every method fully explained, with its sources) ------------
    heads = ["## What it answers", "## When to use it", "## How it works", "## Assumptions and limits",
             "## Choices made in Pill-ot Stats", "## Options and alternatives", "## Sources"]
    lib = cat.get("references", "")
    bad = [] if "## Regulatory" in lib and "## Papers" in lib else ["reference library incomplete"]
    # Public text (owner, 2026-11-08): every reference a link, no internal working language.
    internal = re.compile(r"(?i)\bowner\b|eval/calc|\bcopy:|\[(held|knows|data|online|not held)\]|wanted|not held|"
                          r"answer key|stored locally|2026-11-0")
    if internal.search(lib):
        bad.append(f"library: internal language: {internal.search(lib).group(0)}")
    for row in [ln for ln in lib.splitlines() if ln.startswith("| ") and not ln.startswith("| Source")]:
        if "](http" not in row:
            bad.append(f"library row without a link: {row[:50]}")
    for m in cat["methods"]:
        sh = m.get("sheet") or ""
        miss = [h for h in heads if h not in sh]
        if miss:
            bad.append(f"{m['id']}: no {', '.join(miss)}")
        status = re.search(r"\*\*Status: (tested|checked)", sh)
        if not status or status.group(1) != service.label_for(m["id"], {"design": "2x2", "agency": "FDA"}, []):
            bad.append(f"{m['id']}: sheet status {status and status.group(1)} vs label {m['label']}")
        srcs = [ln for ln in sh.split("## Sources")[-1].splitlines() if ln.startswith("- ")]
        if len(srcs) < 2 or any(not re.match(r"- \[[^\]]+\]\(https?://", ln) for ln in srcs):
            bad.append(f"{m['id']}: a source without a link")
        if internal.search(sh):
            bad.append(f"{m['id']}: internal language: {internal.search(sh).group(0)}")
        ex_ = m.get("example") or {}
        if not ex_.get("title") or (m["roles"] and not ex_.get("url")):
            bad.append(f"{m['id']}: example source missing")
    checks.append(("Method sheets: every method has the seven sections, a status that matches its label and sources "
                   "that are all links; library rows all links; no internal language anywhere; examples say their source",
                   not bad, "; ".join(bad) or f"{len(cat['methods'])} sheets; {lib.count('](http')} links in the library"))

    # ---- the page: version and examples --------------------------------------------------------
    bad = []
    pkg = json.loads((ROOT / "webapp" / "stats" / "frontend" / "package.json").read_text(encoding="utf-8"))
    if pkg["version"] != service.STATS_VERSION:
        bad.append(f"page {pkg['version']} vs service {service.STATS_VERSION}")
    stats_heads = re.findall(r"^## Pill-ot Stats (\d+\.\d+\.\d+)\b", (ROOT / "RELEASES.md").read_text(encoding="utf-8"), re.M)
    if not stats_heads or stats_heads[0] != service.STATS_VERSION:
        bad.append(f"RELEASES.md newest Stats entry {stats_heads[:1]} vs {service.STATS_VERSION}")
    for m in sorted(LIBRARY):
        ex = c.get(f"/api/example/{m}").json()
        body = {"settings": ex["settings"]}
        if ex["data"]:
            cd = c.post(f"/api/card/{m}", json={"data": ex["data"], "filename": ex["filename"]}).json()
            if cd["card"]["questions"]:
                bad.append(f"{m} example: the card asks {cd['card']['questions']}")
            body.update(data=ex["data"], columns=cd["card"]["columns"], codes=cd["card"]["codes"])
        if m == "bootf2":
            body["settings"] = {**body["settings"], "B": 5000}
        j = c.post(f"/api/run/{m}", json=body).json()
        if "result" not in j or j["label"] == "adjusted":
            bad.append(f"{m} example: {j.get('error') or j['label']}")
    # Further examples that show other layouts (owner, 2026-11-15: people prepare their own data from them).
    n_more, bm = 0, []
    for m in cat["methods"]:
        if m["roles"] and not m.get("layout"):
            bm.append(f"{m['id']}: no layout line for the data step")
        for x in m.get("more_examples") or []:
            n_more += 1
            ex = c.get(f"/api/example/{m['id']}?variant={x['id']}").json()
            if not ex.get("data") or "Simulated" not in ex["title"] and not ex.get("url"):
                bm.append(f"{m['id']}/{x['id']}: no data, or a simulated example that does not say so")
                continue
            cd = c.post(f"/api/card/{m['id']}", json={"data": ex["data"], "filename": ex["filename"]}).json()["card"]
            if cd["questions"]:
                bm.append(f"{m['id']}/{x['id']}: the card asks {cd['questions']}")
            body = {"data": ex["data"], "columns": cd["columns"], "codes": cd["codes"], "values": cd["columns"]["value"],
                    "settings": ex["settings"]}
            if m["id"] == "ratio":
                body["fda_row"] = "CL.ABS.REF"            # the arithmetic example belongs to an arithmetic row
            j = c.post(f"/api/run/{m['id']}", json=body).json()
            if "error" in j or j.get("label", (j.get("endpoints") or [{}])[0].get("label")) == "adjusted":
                bm.append(f"{m['id']}/{x['id']}: {j.get('error') or 'adjusted'}")
    if c.get("/api/example/ratio?variant=nope").status_code != 404:
        bm.append("an unknown example variant answered")
    ex = c.get("/api/example/ratio?variant=arithmetic").json()
    cd = c.post("/api/card/ratio", json={"data": ex["data"]}).json()["card"]
    alone = c.post("/api/run/ratio", json={"data": ex["data"], "columns": cd["columns"], "codes": cd["codes"], "values": cd["columns"]["value"],
                                           "settings": {"scale": "arithmetic"}}).json()
    if alone.get("label") != "adjusted" or "cannot be run" not in (alone.get("standard") or {}).get("criterion", ""):
        bm.append(f"arithmetic change from baseline without an FDA row: {alone.get('error') or alone.get('label')}")
    checks.append((f"Further examples ({n_more}): each reads without a question and runs as FDA's row would; every table method says how "
                   "to lay out the table; a standard result that cannot run on the data says why instead of failing",
                   not bm, "; ".join(bm) or f"{n_more} examples"))

    checks.append(("The page: its version equals the service's; every method's example data reads without a "
                   "question and runs unadjusted",
                   not bad, "; ".join(bad) or f"version {pkg['version']}; {len(LIBRARY)} examples run"))

    # ---- interface consistency with Knows (owner, 2026-11-10: S2, S3, S4, C1, C2) -------------------
    bad = []
    from be_calc.report import DISCLAIMER, DISCLAIMER_LEAD
    jsx = (ROOT / "webapp" / "stats" / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8")
    html = (ROOT / "webapp" / "stats" / "frontend" / "index.html").read_text(encoding="utf-8")
    if not DISCLAIMER.startswith(DISCLAIMER_LEAD + " "):
        bad.append("the report disclaimer does not start with the GxP sentence")
    if f"<strong>{DISCLAIMER_LEAD}</strong>" not in jsx:
        bad.append("the page notice is not the report's GxP sentence")
    if cat.get("disclaimer_lead") != DISCLAIMER_LEAD or (cat["disclaimer_lead"] + " " + cat["disclaimer_rest"]) != DISCLAIMER:
        bad.append("the catalogue's disclaimer parts do not add up to the disclaimer")
    header = jsx[jsx.index('<header className="topbar">'):jsx.index("</header>")]
    if "__BUILD_VERSION__" in header or "Bioequivalence statistics" not in header:
        bad.append("header: the version is still there, or the subtitle is missing")
    links = re.findall(r'<a [^>]*href="https://pill-ot\.com"[^>]*>', jsx)
    if not links or any('target="_blank"' not in a or "noopener" not in a for a in links):
        bad.append(f"a link to Knows opens in the same tab: {links}")
    if "Pill-ot Knows ↗" not in jsx or "Knows ↗" not in jsx:
        bad.append("the product switch label")
    if "pillot_theme" not in html or "setTheme" not in jsx:
        bad.append("the light/dark toggle")
    if "mailto:" not in jsx or "Disclaimer" not in jsx:
        bad.append("footer: contact or Disclaimer link missing")
    css_ = (ROOT / "webapp" / "stats" / "frontend" / "src" / "styles.css").read_text(encoding="utf-8")
    if "prefers-reduced-motion" not in css_ or "Loading" not in jsx:
        bad.append("the loader, or its still form for reduced motion")
    checks.append(("Interface as in Knows: GxP notice equals the report's lead sentence; no version in the header; every "
                   "link to Knows opens a new tab; switch, theme toggle, contact and Disclaimer present; loader with a "
                   "reduced-motion form", not bad, "; ".join(bad) or "all present"))

    failed = 0
    for name, ok, detail in checks:
        print(f"  [{'ok ' if ok else 'BAD'}] {name}\n        {detail}")
        failed += not ok
    print(f"\n{len(checks) - failed}/{len(checks)} passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
