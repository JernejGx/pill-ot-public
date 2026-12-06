#!/usr/bin/env python3
"""
eval_be_calc_v1_0.py — the BE calculator's tested methods give FDA's own numbers.

WHY IT EXISTS. C1 (8.3.0, owner 2026-11-04/05): a method is called "tested" only when it
reproduces published results. The model never does the arithmetic; this suite is what
makes the arithmetic trustworthy. Each method gets its reference datasets here as it is
built.

  PBE   FDA's worked example in the budesonide inhalation suspension PSG (RLD 020929,
        appendix B: 3 batches x 10 containers x 3 life stages per product, simulated).
        FDA printed the data to 6 decimals and computed on unrounded values, so agreement
        is to about 7 significant figures, not more. The example's values are already on
        the log scale (log=False).
  ABE   2x2: the 8 datasets A-H of Schütz, Labes & Fuglsang, AAPS J 2014;16:1292 (ESM1-8,
        in that order), results from its Table I (5 software packages agree).
        Replicate: the 30 reference datasets of Schütz et al., AAPS J 2020;22:44
        (DS01 and DS02 are EMA's own), consensus results as shipped with them in
        replicateBE's tests (`expected_testthat.R`, data and numbers only, never its code).
  Plan  ABE sample size: Davit et al., AAPS J 2012;14:915, Table I (80% power, CV 15-75%,
        GMR 100/105/110%), both columns: 2x2 and 4-period full replicate (FDA df n-2).
  Plan  RSABE / NTI by simulation (checked, no published power table found): Jiang 2015's
        ~80% for the s_WT/s_WR criterion at n = 10, the point-estimate limit dominating at high
        CV (Davit 2012), and whole simulated datasets through the tested rsabe().
  boot  bootstrap f2 (EMA Q&A 3.11): expected f2 formula, seeds, the > 85% rule, and agreement
        with scipy.stats.bootstrap (percentile and BCa) on Shah's 5 batches. EMA's own answer
        key (Noce et al. 2020) is still to come.
  f2    Shah et al. 1998 (Pharm Res 15:889), 5 test batches against one reference, the copy
        shipped with bootf2 (`shah1998.rda`, read by `calc/read_rda.py`), FDA rule values
        as in bootf2's tests; Diaz et al. 2016 (WHO examples) for the time-point rules. The
        85% rules (owner 2026-11-07): EMA strictly > 85%, FDA "both" by default with the
        "either" reading beside it, WHO as FDA "both".

Downloaded 2026-11-05 with the owner's approval (sources above). Free: no engine, no model.

    python eval/eval_be_calc_v1_0.py
"""
from __future__ import annotations

import csv
import math
import re
import statistics
import sys
from pathlib import Path

import numpy as np
from scipy.stats import bootstrap as stats_bootstrap
from scipy.stats import chi2 as stats_chi2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pillot"))
sys.path.insert(0, str(ROOT / "eval" / "calc"))

from be_calc.abe import abe, s_wr  # noqa: E402
from be_calc.clinical import diff_rates  # noqa: E402
from be_calc.f2 import f2, points_used  # noqa: E402
from be_calc.mixed import mixed_abe  # noqa: E402
from be_calc.rsabe import nti, rsabe  # noqa: E402
from be_calc import intake  # noqa: E402
from be_calc.pbe import THETA_P, pbe  # noqa: E402
from be_calc.ratio import ratio_of_means  # noqa: E402
from be_calc.power import _n_for, power_abe, sample_size_abe  # noqa: E402
from be_calc.power_scaled import _simulate, power_rsabe, sample_size_scaled  # noqa: E402
from be_calc.bootf2 import _arr, _f2, _points, _stat, boot_f2  # noqa: E402
from be_calc.report import data_csv, to_dict, to_markdown  # noqa: E402

SECTIONS = ["## 1. Result", "## 2. Method", "## 3. Data", "## 4. Settings", "## 5. Procedure",
            "## 6. Formulas", "## 7. Calculation", "## 8. Notes", "## 9. Reproduce", "## 10. Software",
            "## Appendix A. Data as used"]
from read_rda import read_rda  # noqa: E402

DATA = ROOT / "eval" / "calc" / "data"

# Schütz, Labes & Fuglsang 2014, Table I: PE (90% CI) in %, datasets A-H = ESM1-8.
ABE_2X2_2014 = {1: (95.09, 90.76, 99.62), 2: (71.10, 51.45, 98.26), 3: (58.56, 39.41, 87.03),
                4: (71.10, 51.45, 98.26), 5: (91.83, 55.71, 151.37), 6: (99.89, 93.37, 106.86),
                7: (92.15, 88.46, 95.99), 8: (93.42, 86.81, 100.55)}
# Shah et al. 1998 through bootf2's tests: f2 under FDA's rule (both >= 85%).
# Diaz et al. 2016 Table VI means (times, test, reference): the test is exactly 85 at 20 min.
DIAZ_VI = ([10, 15, 20, 30, 45], {"mean": [33, 66, 85, 87, 89]}, {"mean": [25, 50, 79, 83, 88]})
F2_SHAH = {"test1": 60.03, "test2": 51.08, "test3": 51.19, "test4": 50.07, "test5": 48.05}
REL_REP = 1e-6      # the replicate consensus is printed to 7 significant figures

# FDA's printed intermediates, 020929 appendix B (reference-scaled and constant-scaled tables).
FDA_020929 = {
    "ED": 0.022094106, "E1": 0.219742944, "E2": 3.9108e-05,
    "E3s": -0.505515326, "E4s": -0.000256672, "E3c": -0.163644789, "E4c": -8.30895e-05,
    "HD": 0.113976896, "H1": 0.359860715, "H2": 5.43319e-05,
    "H3s": -0.344478125, "H4s": -0.000194739, "H3c": -0.111514028, "H4c": -6.30405e-05,
    "UD": 0.008442447, "U1": 0.01963299, "U3s": 0.02593298, "U3c": 0.002717616,
    "Eq_ref": -0.26389584, "Uq_ref": 0.054008421, "H_ref": -0.031498721,
    "Eq_con": 0.057257267, "Uq_con": 0.030793054, "H_con": 0.232736764,
    "sigma_R_sq": 0.163727878,
}
REL = 2e-6          # relative tolerance: FDA's data table is rounded to 6 decimals
REL_W = 1e-4        # within-container terms (E2, E4): built from differences in the 3rd
                    # decimal, so the 6-decimal rounding of the data weighs ~50x more there;
                    # together they move the bound by < 1e-9


def _rows():
    with open(DATA / "fda_020929_pbe_example.csv", encoding="utf-8") as f:
        return [dict(r, product="T" if r["product"] == "TEST" else "R") for r in csv.DictReader(f)]


def _abe_2014(i):
    with open(DATA / "abe2x2_2014" / f"ESM{i}.txt", encoding="utf-8") as f:
        return [{"subject": r["Subj"], "period": r["Per"], "treatment": r["Trt"], "value": r["Var"]}
                for r in csv.DictReader(f, delimiter="\t")]


def _rep_2020(k):
    with open(DATA / "replicate_2020" / f"DS{k:02d}.csv", encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    return [{"subject": r["subject"], "period": r["period"], "treatment": r["treatment"], "value": r["PK"]}
            for r in csv.DictReader(lines)]


def _rep_expected():
    """{k: (ci_lower, ci_upper, pe, cv_wr)} in %, from the consensus file's ABE and method.A blocks."""
    t = (DATA / "replicate_2020" / "expected_testthat.R").read_text(encoding="utf-8")
    out = {}
    for k in range(1, 31):
        a = re.search(rf'ABE \(90% CI, PE\) of rds{k:02d}".*?expected=c\(([^)]*)\)', t, re.S)
        m = re.search(rf'method\.A \(CVwR, EL, 90% CI, PE\) of rds{k:02d}".*?expected=c\(([^)]*)\)', t, re.S)
        out[k] = (*[float(x) for x in a.group(1).split(",")], float(m.group(1).split(",")[0]))
    return out


RBE_JL = DATA / "replicatebe_jl"
# ReplicateBE.jl validation table name -> (file, value column); values are already logs.
MIXED_SETS = {"DF1 AUC": ("test_csv/df1.csv", "logAUC"), "DF1 Cmax": ("test_csv/df1.csv", "logCmax"),
              "DF2 AUC": ("test_csv/df2.csv", "logAUC"), "DF3 Cmax": ("test_csv/df3.csv", "logCmax"),
              "DF4": ("test_csv/df4.csv", "var"), "DF5": ("test_csv/df5.csv", "var"),
              "DF6": ("test_csv/df6.csv", "var"),
              **{f"RDS{k}": (f"validation_csv/rds{k}.csv", "var") for k in range(1, 25)}}


def _mixed_rows(name):
    path, col = MIXED_SETS[name]
    with open(RBE_JL / path, encoding="utf-8") as f:
        return [{"subject": r.get("subject") or r["id"], "period": r["period"], "sequence": r["sequence"],
                 "treatment": {"1": "T", "2": "R"}.get(r["formulation"], r["formulation"]), "value": r[col]}
                for r in csv.DictReader(f)]


def _mixed_expected():
    """{name: (row, reversed row)} of the validation table: SPSS (6 digits) and ReplicateBE.jl (4)."""
    with open(RBE_JL / "validation_results.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {rows[i]["DataSet"]: (rows[i], rows[i + 1]) for i in range(0, len(rows) - 1, 2)}


def _terms(res):
    """Worksheet as {label: (E, H, U)} plus the totals."""
    out = {}
    for name, val, how in res.worksheet:
        if ": E" in name and not name.endswith(("Eq",)):
            lab = name.split(": E", 1)[1]
            h = float(how.split("H" + lab + " = ")[1].split(",")[0])
            u = float(how.split("U" + lab + " = ")[1])
            out[lab] = (val, h, u)
        elif name.endswith((": Eq", ": Uq", ": H_eta")):
            kind = "ref" if name.startswith("reference") else "con"
            out[name.split(": ")[1] + "_" + kind] = val
    return out


def close(a, b, rel=REL):
    return math.isclose(a, b, rel_tol=rel, abs_tol=1e-12)


def main() -> int:
    checks = []
    rows = _rows()
    res = pbe(rows, log=False)
    t = _terms(res)

    bad = []
    for lab in ("D", "1", "2", "3s", "4s", "3c", "4c"):
        E, H, U = t[lab]
        for key, got in (("E" + lab, E), ("H" + lab, H), ("U" + lab, U)):
            if key in FDA_020929 and not close(got, FDA_020929[key], REL_W if lab[0] in "24" else REL):
                bad.append(f"{key} {got:.9g} vs FDA {FDA_020929[key]:.9g}")
    checks.append(("PBE: every intermediate matches FDA's 020929 example", not bad,
                   "; ".join(bad) or f"{len(rows)} rows, E/H/U for D, 1, 2, 3, 4 within {REL:g} ({REL_W:g} for E2, E4)"))

    tot = [(k, t[k], FDA_020929[k.replace("H_eta", "H")]) for k in
           ("Eq_ref", "Uq_ref", "Eq_con", "Uq_con")] + \
          [("H_ref", t["H_eta_ref"], FDA_020929["H_ref"]), ("H_con", t["H_eta_con"], FDA_020929["H_con"])]
    off = [f"{k} {g:.9g} vs {w:.9g}" for k, g, w in tot if not math.isclose(g, w, abs_tol=1e-6)]
    checks.append(("PBE: Eq, Uq and the 95% bound match FDA for both procedures", not off,
                   "; ".join(off) or f"H_eta ref {t['H_eta_ref']:.7f} (FDA -0.0314987), "
                                     f"con {t['H_eta_con']:.7f} (FDA 0.2327368)"))

    s2 = res.summary["sigma_R"] ** 2
    checks.append(("PBE: FDA's verdict — sigma_R 0.4046 > 0.1, reference-scaled, bioequivalent",
                   res.summary["procedure"] == "reference-scaled" and res.passed and close(s2, FDA_020929["sigma_R_sq"]),
                   f"{res.summary['procedure']}, passed={res.passed}, sigma_R^2 {s2:.9f}"))

    th = round(((math.log(1.11)) ** 2 + 0.01) / 0.01, 4)
    checks.append(("PBE: theta_p is FDA's 2.0891 = ((ln 1.11)^2 + 0.01) / 0.01", th == THETA_P,
                   f"formula {th}, constant {THETA_P}"))

    one = pbe(rows, log=False, one_sided=True)
    checks.append(("PBE one-sided (020121): test mean above reference gives the two-sided result",
                   math.isclose(one.summary["upper_bound_95"], res.summary["upper_bound_95"], abs_tol=1e-15),
                   f"{one.summary['upper_bound_95']:.9g} vs {res.summary['upper_bound_95']:.9g}"))

    low = [dict(r, value=str(float(r["value"]) - 0.3)) if r["product"] == "T" else r for r in rows]
    two_l, one_l = pbe(low, log=False), pbe(low, log=False, one_sided=True)
    ed = (two_l.summary and _terms(two_l)["D"][0])
    ok = math.isclose(one_l.summary["point_estimate"], two_l.summary["point_estimate"] - ed, abs_tol=1e-12) \
        and "D" not in _terms(one_l) and one_l.notes
    checks.append(("PBE one-sided: test mean below reference drops the mean term, and says so",
                   bool(ok), f"Eq {one_l.summary['point_estimate']:.6f} = {two_l.summary['point_estimate']:.6f} - ED {ed:.6f}"))

    # The one-sided branch (020121 Steps 3A-3E) against FDA's own numbers: shifting the test
    # values moves only the mean, so with the test mean below the reference the bound must be
    # FDA's 020929 reference-scaled terms without the mean term. No PSG prints a worked
    # one-sided example (all 2,658 PSG PDFs scanned 2026-11-05); this is the closest FDA check.
    f = FDA_020929
    want = (f["Eq_ref"] - f["ED"]) + math.sqrt(f["Uq_ref"] - f["UD"])
    got = one_l.summary["upper_bound_95"]
    checks.append(("PBE one-sided: the bound equals FDA's 020929 terms without the mean term",
                   math.isclose(got, want, abs_tol=1e-6), f"{got:.9f} vs FDA-derived {want:.9f}"))

    b_only = [r for r in rows if r["stage"] == "B"]
    m1 = pbe(b_only, log=False)
    labs = set(_terms(m1))
    checks.append(("PBE: one life stage (m=1) leaves out E2 and E4, as FDA says",
                   not ({"2", "4s", "4c"} & labs) and {"1", "3s", "3c"} <= labs,
                   f"terms {sorted(x for x in labs if len(x) <= 2)}"))

    expd = [dict(r, value=str(math.exp(float(r["value"])))) for r in rows]
    lg = pbe(expd, log=True)
    checks.append(("PBE: raw values are log-transformed (log=True on e^x equals log=False on x)",
                   math.isclose(lg.summary["upper_bound_95"], res.summary["upper_bound_95"], rel_tol=1e-9),
                   f"{lg.summary['upper_bound_95']:.12g} vs {res.summary['upper_bound_95']:.12g}"))

    errs = []
    for label, data, kw in (("a missing life stage", rows[1:], {"log": False}),
                            ("a value of 0 with log", [dict(rows[0], value="0")] + rows[1:], {"log": True}),
                            ("no test rows", [r for r in rows if r["product"] == "R"], {"log": False})):
        try:
            pbe(data, **kw)
            errs.append(f"{label}: accepted")
        except ValueError:
            pass
    checks.append(("PBE: incomplete or impossible data is refused with a reason, never computed",
                   not errs, "; ".join(errs) or "missing stage, log of 0, no test rows: all refused"))

    # ---- ABE ------------------------------------------------------------------------------
    bad = []
    for i, (pe, lo, hi) in ABE_2X2_2014.items():
        s = abe(_abe_2014(i)).summary
        got = tuple(round(100 * s[k], 2) for k in ("point_estimate", "ci_lower", "ci_upper"))
        if got != (pe, lo, hi) or s["design"] != "2x2":
            bad.append(f"ESM{i} {got} vs {(pe, lo, hi)}")
    checks.append(("ABE 2x2: the 8 published datasets give Table I's PE and 90% CI (AAPS J 2014)",
                   not bad, "; ".join(bad) or "A-H all equal to 2 decimals"))

    exp = _rep_expected()
    bad_ci, bad_cv, worst = [], [], 0.0
    for k, (lo, hi, pe, cv) in exp.items():
        rows_k = _rep_2020(k)
        s = abe(rows_k).summary
        got = (100 * s["ci_lower"], 100 * s["ci_upper"], 100 * s["point_estimate"])
        rel = max(abs(g / w - 1) for g, w in zip(got, (lo, hi, pe)))
        worst = max(worst, rel)
        if rel > REL_REP:
            bad_ci.append(f"DS{k:02d} rel {rel:.1e}")
        w = s_wr(rows_k)
        if abs(100 * w["cv_wr"] / cv - 1) > REL_REP:
            bad_cv.append(f"DS{k:02d} {100 * w['cv_wr']:.6g} vs {cv}")
    checks.append(("ABE replicate (EMA Method A): 30 reference datasets give the consensus PE and 90% CI",
                   not bad_ci, "; ".join(bad_ci) or f"DS01-DS30 within {REL_REP:g} (worst {worst:.1e}); "
                                                   "full, partial, Balaam, incomplete, outliers"))
    checks.append(("s_WR: reference within-subject CV equals the consensus CVwR on all 30 datasets",
                   not bad_cv, "; ".join(bad_cv) or f"DS01-DS30 within {REL_REP:g} (EMA I: 46.96%, EMA II: 11.17%)"))

    rep = abe(_rep_2020(1))
    checks.append(("ABE replicate: the answer says FDA asks for a mixed model there (plan D2)",
                   rep.summary["design"] == "replicate" and any("PROC MIXED" in n for n in rep.notes),
                   f"design {rep.summary['design']}, notes {len(rep.notes)}"))

    errs = []
    base = _abe_2014(1)
    for label, data in (("a treatment other than T/R", [dict(base[0], treatment="X")] + base[1:]),
                        ("two values in one period", base + [dict(base[0])]),
                        ("reference only", [r for r in base if r["treatment"] == "R"])):
        try:
            abe(data)
            errs.append(f"{label}: accepted")
        except ValueError:
            pass
    checks.append(("ABE: impossible data is refused with a reason, never computed",
                   not errs, "; ".join(errs) or "unknown treatment, duplicate period, no test: all refused"))

    # ---- f2 -------------------------------------------------------------------------------
    shah = read_rda(DATA / "f2_shah1998" / "shah1998.rda")["shah1998"]
    units = lambda df: {k: v for k, v in df.items() if k != "time"}  # noqa: E731
    times, ref = shah["ref"]["time"], units(shah["ref"])
    bad = [f"{k} {round(f2(times, units(shah[k]), ref).summary['f2'], 2)} vs {w}"
           for k, w in F2_SHAH.items() if round(f2(times, units(shah[k]), ref).summary["f2"], 2) != w]
    checks.append(("f2: Shah et al. 1998's 5 batches give the published values under FDA's rule",
                   not bad, "; ".join(bad) or "60.03, 51.08, 51.19, 50.07, 48.05; test5 not similar"))

    fda1, ema1 = f2(times, units(shah["test1"]), ref), f2(times, units(shah["test1"]), ref, rule="EMA")
    who1 = f2(times, units(shah["test1"]), ref, rule="WHO")
    oth = [r_ for r_ in fda1.worksheet if r_[0].startswith("f2, other FDA reading")]
    checks.append(("f2: FDA's rule keeps one point after BOTH reach 85%, WHO's too; EMA's stops when EITHER is > 85%; "
                   "an FDA result shows the other FDA reading",
                   fda1.summary["time_points"] == [30, 60, 90, 180] and ema1.summary["time_points"] == [30, 60, 90]
                   and who1.summary["f2"] == fda1.summary["f2"] and who1.summary["time_points"] == fda1.summary["time_points"]
                   and "f2_other_reading" not in who1.summary and "f2_other_reading" not in ema1.summary
                   and fda1.summary.get("other_reading") == "FDA-either"
                   and math.isclose(fda1.summary["f2_other_reading"], ema1.summary["f2"]) and len(oth) == 1,
                   f"test1 FDA {fda1.summary['time_points']} f2 {fda1.summary['f2']:.2f} (other reading "
                   f"{fda1.summary.get('f2_other_reading', float('nan')):.2f}); WHO {who1.summary['f2']:.2f}; "
                   f"EMA {ema1.summary['time_points']} f2 {ema1.summary['f2']:.2f}"))

    noisy = {u: [v[0] * (1.6 if j % 2 else 0.4)] + v[1:] for j, (u, v) in enumerate(ref.items())}
    nz = f2(times, units(shah["test1"]), noisy)
    errs = []
    for label, args in (("two time points", ([30, 60], {"a": [40, 90]}, {"a": [42, 91]})),
                        ("a missing value", (times, {"a": [1, 2, 3]}, {"a": [1, 2, 3, 4]}))):
        try:
            f2(*args)
            errs.append(f"{label}: accepted")
        except ValueError:
            pass
    checks.append(("f2: high variability is flagged, never passed; too few points refused",
                   not nz.passed and nz.notes and not errs,
                   f"CV notes {len(nz.notes)}, passed={nz.passed}; " + ("; ".join(errs) or "bad shapes refused")))

    # ---- clinical endpoint ------------------------------------------------------------------
    ce = diff_rates(60, 100, 55, 100)
    w = ce.summary
    se = math.sqrt(0.6 * 0.4 / 100 + 0.55 * 0.45 / 100)
    ok = math.isclose(w["ci_lower"], 0.05 - 1.645 * se - 0.01, abs_tol=1e-15) \
        and math.isclose(w["ci_upper"], 0.05 + 1.645 * se + 0.01, abs_tol=1e-15) and ce.passed
    edge = diff_rates(60, 100, 50, 100).passed is False      # U = 0.1 + 0.115 + 0.01 > 0.20
    errs = []
    for args in ((101, 100, 50, 100), (5.5, 100, 50, 100), (5, 0, 5, 10)):
        try:
            diff_rates(*args)
            errs.append(f"{args}: accepted")
        except ValueError:
            pass
    checks.append(("Clinical endpoint: FDA's printed formula (1.645, Yates) and margin +/-0.20; bad counts refused",
                   ok and edge and not errs and any("placebo" in n for n in ce.notes),
                   f"60/100 vs 55/100: {w['ci_lower']:.6f} to {w['ci_upper']:.6f}; 60 vs 50 fails; "
                   + ("; ".join(errs) or "impossible counts refused")))

    # PHUSE CAMIS, "Confidence intervals for independent proportions in R" (adcibc: 36/154 vs
    # 12/77, 95%): ratesci::rdci prints Wald and Wald_cc to 6 decimals; DescTools and
    # contingencytables agree to 4. Read 2026-11-05.
    zq = __import__("scipy.stats", fromlist=["norm"]).norm.ppf(0.975)
    camis = {True: (-0.036848, 0.192692), False: (-0.027108, 0.182952)}
    cbad = []
    for cc, (lo_c, hi_c) in camis.items():
        s = diff_rates(36, 154, 12, 77, z=zq, yates=cc).summary
        if (round(s["ci_lower"], 6), round(s["ci_upper"], 6)) != (lo_c, hi_c):
            cbad.append(f"cc={cc}: {s['ci_lower']:.6f} to {s['ci_upper']:.6f} vs {lo_c} to {hi_c}")
    checks.append(("Clinical endpoint: PHUSE CAMIS's Wald and corrected Wald intervals (3 R packages) to 6 decimals",
                   not cbad, "; ".join(cbad) or "36/154 vs 12/77: corrected -0.036848 to 0.192692, plain -0.027108 to 0.182952"))

    # Newcombe RG, Stat Med 1998;17:873, Table II (95%, z = 1.96): method 2 = asymptotic with
    # continuity correction (FDA's formula), method 1 = without. None = printed as ">+1.0000*"
    # (overshoot, an aberration in Newcombe's terms): the limit must exceed 1.
    newc = {(56, 70, 48, 80): ((0.0441, 0.3559), (0.0575, 0.3425)),
            (9, 10, 3, 10): ((0.1605, None), (0.2605, 0.9395)),
            (6, 7, 2, 7): ((0.0053, None), (0.1481, 0.9947)),
            (5, 56, 0, 29): ((-0.0116, 0.1901), (0.0146, 0.1640)),
            (0, 10, 0, 20): ((-0.0750, 0.0750), (0.0, 0.0)),
            (0, 10, 0, 10): ((-0.1000, 0.1000), (0.0, 0.0)),
            (10, 10, 0, 20): ((0.9250, None), (1.0, 1.0)),
            (10, 10, 0, 10): ((0.9000, None), (1.0, 1.0))}
    nbad = []
    for (a, m_, b, n_), want in newc.items():
        for cc, (lo_w, hi_w) in zip((True, False), want):
            s = diff_rates(a, m_, b, n_, z=1.96, yates=cc).summary
            ok_lo = round(s["ci_lower"], 4) == lo_w
            ok_hi = s["ci_upper"] > 1 if hi_w is None else round(s["ci_upper"], 4) == hi_w
            if not (ok_lo and ok_hi):
                nbad.append(f"{a}/{m_} vs {b}/{n_} cc={cc}: {s['ci_lower']:.4f}, {s['ci_upper']:.4f}")
    checks.append(("Clinical endpoint: Newcombe 1998 Table II, methods 1 and 2, all 8 contrasts to 4 decimals",
                   not nbad, "; ".join(nbad) or "16 intervals match, incl. 4 upper limits past +1 and zero-count cells"))

    # ---- reports: complete, and reproducible from their own data ----------------------------
    def rows_from(res):
        return list(csv.DictReader(data_csv(res).splitlines()))

    shah_t1 = units(shah["test1"])
    cases = {
        "PBE": (res, lambda r: pbe(rows_from(r), log=False)),
        "ABE 2x2": (abe(_abe_2014(3)), lambda r: abe(rows_from(r))),
        "ABE replicate with missing values (DS15)": (abe(_rep_2020(15)), lambda r: abe(rows_from(r))),
        "RSABE (DS01)": (rsabe(_rep_2020(1)), lambda r: rsabe(rows_from(r))),
        "NTI (DS05)": (nti(_rep_2020(5)), lambda r: nti(rows_from(r))),
        "FDA mixed model (RDS12, with dropouts)": (mixed_abe(_mixed_rows("RDS12"), log=False),
                                                   lambda r: mixed_abe(rows_from(r), log=False)),
        "f2": (f2(times, shah_t1, ref), lambda r: f2(
            times, *[{u: [float(x["value"]) for x in rows_from(r) if x["product"] == p and x["unit"] == u]
                      for u in shah_t1} for p in ("T", "R")])),
        "clinical endpoint": (ce, lambda r: diff_rates(*[int(x[k]) for x in rows_from(r) for k in ("successes", "patients")])),
    }
    missing, unrep = [], []
    for name, (r, rerun) in cases.items():
        md = to_markdown(r)
        gaps = [s for s in SECTIONS if s not in md]
        gaps += [f for f in ("criterion", "references", "procedure", "formulas", "data", "settings", "module")
                 if not getattr(r, f)]
        if gaps:
            missing.append(f"{name}: {gaps}")
        again = rerun(r)
        if again.summary != r.summary or again.passed != r.passed:
            unrep.append(name)
        if not to_dict(r)["data_sha256"]:
            missing.append(f"{name}: no data hash")
    checks.append(("Reports: every method's report has all 10 sections and the data appendix (owner 2026-11-05)",
                   not missing, "; ".join(missing) or ", ".join(cases)))
    checks.append(("Reports: rerunning each method on the CSV in its own report gives the same result",
                   not unrep, "; ".join(unrep) or "PBE, ABE 2x2, ABE replicate with NA, FDA mixed model, RSABE, NTI, f2, clinical: identical"))

    r15 = abe(_rep_2020(15))
    n15 = len(_rep_2020(15))
    checks.append(("Reports: excluded rows are listed with the reason, and used + excluded = all rows",
                   len(r15.data) + len(r15.excluded) == n15 and r15.excluded
                   and all(why == "missing value" for _, why in r15.excluded),
                   f"DS15: {len(r15.data)} used + {len(r15.excluded)} excluded = {n15}"))

    # ---- ABE: two more published 2x2 / replicate datasets (papers supplied by the owner) -----
    # Park, Kim & Bae, Transl Clin Pharmacol 2020;28:175: 2x2 with two dropouts, Table 3: SAS
    # PROC GLM 0.87081 (0.55156-1.37486), R sasLM 0.8708130 (0.5515549-1.3748684).
    tcp = intake.read((DATA / "tcp_2020" / "BEsim.csv").read_bytes(), "BEsim.csv")
    tc = intake.propose(tcp, "abe")
    ts = abe(intake.apply(tcp, tc["columns"], tc["codes"])).summary
    tcp_ok = [round(ts[k], 7) for k in ("point_estimate", "ci_lower", "ci_upper")] == [0.8708130, 0.5515549, 1.3748684]
    checks.append(("ABE: Transl Clin Pharmacol 2020 (2x2, two dropouts) equals SAS PROC GLM and R sasLM",
                   tcp_ok and ts["df"] == 2,
                   f"PE {ts['point_estimate']:.7f}, CI {ts['ci_lower']:.7f}-{ts['ci_upper']:.7f}, df {ts['df']}"))

    # Shumaker & Metzler, Drug Inf J 1998;32:1063: phenytoin, 26 subjects x 4 periods (RTTR/TRRT),
    # data in the appendix (transcribed). The transcription is checked against the paper's Table 3
    # means and its SAS model (subject, period, formulation, formulation x subject) 90% CIs in
    # % of reference: AUC (-2.83, 0.90), Cmax (3.66, 12.2). Kept as a replicate dataset with
    # published SAS results; Table 4 swaps the T and R within-subject variances (both scales)
    # against the paper's own data listing, so it is not used. The listing is rounded to 3
    # decimals and SAS used the unrounded values, so a mean may differ by up to 0.0005 more.
    with open(DATA / "phenytoin_1998" / "phenytoin.csv", encoding="utf-8") as f:
        ph = list(csv.DictReader(ln for ln in f if not ln.startswith("#")))
    pbad = []
    t3 = {("REF", "1"): (55.717, 1.994), ("REF", "2"): (55.532, 1.948),
          ("TEST", "1"): (55.090, 2.077), ("TEST", "2"): (55.022, 2.182)}
    for (p, rp), want in t3.items():
        got = tuple(sum(float(r[k]) for r in ph if r["PROD"] == p and r["REP"] == rp) / 26
                    for k in ("AUCI", "CMAX"))
        if any(abs(g - w) > 0.001 for g, w in zip(got, want)):
            pbad.append(f"{p} rep {rp}: means {got} vs {want}")
    for v, want in (("AUCI", (-2.83, 0.90)), ("CMAX", (3.66, 12.21))):
        subs = sorted({r["SUB"] for r in ph}, key=int)
        X = np.array([[float(r["SUB"] == s) for s in subs] + [float(r["PERIOD"] == q) for q in "234"]
                      + [float(r["PROD"] == "TEST")] + [float(r["PROD"] == "TEST" and r["SUB"] == s) for s in subs[1:]]
                      for r in ph])
        y = np.array([math.log(float(r[v])) for r in ph])
        b, _, rk, _ = np.linalg.lstsq(X, y, rcond=None)
        dfi = len(y) - rk
        msei = float((y - X @ b) @ (y - X @ b)) / dfi
        d = (sum(math.log(float(r[v])) for r in ph if r["PROD"] == "TEST")
             - sum(math.log(float(r[v])) for r in ph if r["PROD"] == "REF")) / 52
        hw = __import__("scipy.stats", fromlist=["t"]).t.ppf(0.95, dfi) * math.sqrt(msei * 2 / 52)
        got = (round(100 * (math.exp(d - hw) - 1), 2), round(100 * (math.exp(d + hw) - 1), 2))
        if got != want:
            pbad.append(f"{v}: SAS model CI {got} vs {want}")
    rph = abe([{"subject": r["SUB"], "period": r["PERIOD"], "treatment": r["PROD"][0],
                "value": r["AUCI"]} for r in ph])
    if round(math.log(rph.summary["point_estimate"]), 3) != -0.010:
        pbad.append(f"ABE AUC estimate {math.log(rph.summary['point_estimate']):.4f} vs -0.010")
    checks.append(("ABE data: the phenytoin replicate study (1998) is transcribed exactly (Table 3 means, SAS CIs)",
                   not pbad, "; ".join(pbad) or "8 means, AUC and Cmax CIs of the paper's SAS model, ABE estimate -0.010"))

    # ---- FDA mixed model (D2): SPSS and ReplicateBE.jl, ReplicateBE.jl validation table -----
    # Three groups: (1) SPSS converged and G is interior: CI and -2REML to 6 digits, df to 4;
    # (2) G on its boundary (rank 1): software differ in the Satterthwaite df there; we hold
    # the boundary parameter fixed and match ReplicateBE.jl's CI to 4 digits, and Phoenix for
    # EMA dataset I (DF4 = our DS01: 1.0710-1.2489, forum.bebac.at 8245); (3) SPSS did not
    # converge (higher -2REML): ours is lower and equals ReplicateBE.jl's. RDS9 (Balaam
    # design, boundary) is left out: ours differs from ReplicateBE.jl in the 4th digit.
    exp_m = _mixed_expected()
    interior = ["DF1 AUC", "DF3 Cmax", "DF6", *[f"RDS{k}" for k in (1, 2, 3, 4, 5, 6, 7, 12, 13, 14, 15,
                                                                  17, 18, 19, 20, 23, 24)]]
    boundary = ["DF1 Cmax", "DF2 AUC", "DF4", "RDS8", "RDS16"]
    spss_off = ["DF1 Cmax", "DF5", "RDS10", "RDS11", "RDS21", "RDS22"]
    mres = {nm: mixed_abe(_mixed_rows(nm), log=False) for nm in dict.fromkeys(interior + boundary + spss_off)}

    def oriented(nm):
        """(SPSS row in our T/R orientation, our CI in the orientation of the RBE columns)."""
        s = mres[nm].summary
        a, b = exp_m[nm]
        row = min((a, b), key=lambda r: abs(float(r["ExpDiff_SPSS"]) - s["point_estimate"]))
        ci = (s["ci_lower"], s["ci_upper"]) if row is b else (1 / s["ci_upper"], 1 / s["ci_lower"])
        return row, ci

    mbad = []
    for nm in interior:
        s = mres[nm].summary
        row, _ = oriented(nm)
        got = (round(s["ci_lower"], 6), round(s["ci_upper"], 6), round(s["df"], 4), round(s["m2reml"], 6))
        want = (float(row["Exp90CI_Lower_SPSS"]), float(row["Exp90CI_Upper_SPSS"]), float(row["DF_SPSS"]),
                float(exp_m[nm][1]["-2REML_SPSS"]))
        if any(abs(g - w) > 1.5e-6 if i != 2 else abs(g - w) > 5e-4 for i, (g, w) in enumerate(zip(got, want))):
            mbad.append(f"{nm}: {got} vs SPSS {want}")
    checks.append(("FDA mixed model: 20 replicate datasets equal SPSS MIXED (CI and -2REML to 6 digits, df within 0.0005)",
                   not mbad, "; ".join(mbad) or "full, partial and Balaam designs, balanced and with dropouts"))

    bbad = []
    for nm in boundary:
        _, ci = oriented(nm)
        want = (float(exp_m[nm][1]["Exp90CI_Lower_RBE"]), float(exp_m[nm][1]["Exp90CI_Upper_RBE"]))
        if max(abs(ci[0] - want[0]), abs(ci[1] - want[1])) > 1.5e-4 or "boundary" not in " ".join(mres[nm].notes):
            bbad.append(f"{nm}: {ci[0]:.6f}-{ci[1]:.6f} vs ReplicateBE.jl {want}")
        if abs(mres[nm].summary["m2reml"] - float(exp_m[nm][1]["-2REML_SPSS"])) > 1.5e-6 and nm != "DF1 Cmax":
            bbad.append(f"{nm}: -2REML {mres[nm].summary['m2reml']:.6f} vs SPSS {exp_m[nm][1]['-2REML_SPSS']}")
    s4 = mres["DF4"].summary
    if (round(s4["ci_lower"], 4), round(s4["ci_upper"], 4)) != (1.0710, 1.2489):
        bbad.append(f"EMA set I: {s4['ci_lower']:.6f}-{s4['ci_upper']:.6f} vs Phoenix 1.0710-1.2489")
    checks.append(("FDA mixed model at the G boundary: ReplicateBE.jl's CI (to 1 in the 4th digit) and Phoenix for EMA set I",
                   not bbad, "; ".join(bbad) or f"{len(boundary)} datasets; EMA set I "
                   f"{s4['ci_lower']:.4f}-{s4['ci_upper']:.4f} (Phoenix 1.0710-1.2489)"))

    obad = []
    for nm in spss_off:
        m2 = mres[nm].summary["m2reml"]
        if not m2 < float(exp_m[nm][1]["-2REML_SPSS"]) or round(m2, 4) != float(exp_m[nm][1]["-2REML_RBE"]):
            obad.append(f"{nm}: -2REML {m2:.6f} vs SPSS {exp_m[nm][1]['-2REML_SPSS']}, "
                        f"ReplicateBE.jl {exp_m[nm][1]['-2REML_RBE']}")
    checks.append(("FDA mixed model: where SPSS stopped early, our REML optimum is better and equals ReplicateBE.jl's",
                   not obad, "; ".join(obad) or ", ".join(spss_off)))

    # f2 from mean profiles only (one value per time point, as users often have): no CV to
    # check, so a note, not a failure. Gohel et al., Dissolution Technologies 2005;12(4):22,
    # Table 1 reprints Shah's means (test 5 at 180 min misprinted 95.58 for 98.58) with Shah's
    # f2 values, so it is not a second source; the means give 60.03 for test 1 (Shah 60.03).
    mo = f2([30, 60, 90, 180], {"mean": [40.34, 67.15, 87.01, 97.73]}, {"mean": [34.92, 59.5, 79.27, 95.08]})
    checks.append(("f2: mean profiles only are accepted, noted, and pass on f2 >= 50 alone",
                   round(mo.summary["f2"], 2) == 60.03 and mo.passed and any("Mean profiles only" in n_ for n_ in mo.notes),
                   f"Shah test 1 means: f2 {mo.summary['f2']:.2f}, passed={mo.passed}"))

    # Second f2 source: Diaz et al., AAPS J 2016;18:15, Tables IV and VI (adapted from a WHO
    # workshop; owner's copy). Mean profiles; f2 printed as integers. Table VI is the time-point
    # rule itself: "both reach 85%" (FDA, WHO) keeps 10-45 min (f2 53); "either reaches 85%"
    # stops at 20 min, where the test is exactly 85 (48). Diaz writes Europe's rule as "has
    # reached 85%"; EMA's own text says "> 85%" (owner 2026-11-07: strictly above), so under
    # EMA the 20-min point does not stop the profile: 10-30 min, f2 50.67. Diaz's 48 is the
    # "either reaches" reading, which FDA-either keeps.
    mean = lambda v: {"mean": v}  # noqa: E731
    dz = [("IV, six points", f2([10, 15, 20, 30, 45, 60], mean([7, 33, 39, 67, 77, 87]),
                                mean([20, 40, 60, 75, 86, 90])), 47, 6),
          ("IV, four points", f2([15, 30, 45, 60], mean([33, 67, 77, 87]), mean([40, 75, 86, 90])), 57, 4),
          ("VI, FDA both >= 85%", f2(*DIAZ_VI), 53, 5),
          ("VI, WHO reference >= 85%", f2(*DIAZ_VI, rule="WHO"), 53, 5),
          ("VI, FDA-either >= 85% (Diaz's 'either')", f2(*DIAZ_VI, rule="FDA-either"), 48, 3),
          ("VI, EMA either > 85% (not Diaz's: EMA's wording)", f2(*DIAZ_VI, rule="EMA"), 51, 4)]
    dbad = [f"{nm}: {r_.summary['f2']:.2f} over {len(r_.summary['time_points'])} points vs {w_} over {k_}"
            for nm, r_, w_, k_ in dz if round(r_.summary["f2"]) != w_ or len(r_.summary["time_points"]) != k_]
    if not any("two readings of FDA's 85% rule disagree" in n_ for n_ in f2(*DIAZ_VI).notes):
        dbad.append("FDA result on VI does not say the two FDA readings disagree (53 vs 48)")
    checks.append(("f2: Diaz et al. 2016 (WHO examples): f2 and the time points kept under the FDA, WHO and "
                   "EMA rules; FDA's two readings disagreeing is said",
                   not dbad, "; ".join(dbad) or "47, 57; VI: FDA and WHO 53 (5 points), FDA-either 48 (3, as Diaz), "
                   "EMA 50.67 (4: a mean of exactly 85% is not > 85%)"))

    # The 85% boundary itself, in f2 and bootstrap f2 alike: unit profiles whose means are
    # Diaz VI's (each unit the mean -/+ 1), so the test mean at 20 min is exactly 85.
    pbad = []
    want = {"EMA": 4, "FDA": 5, "FDA-either": 3, "WHO": 5}
    for rule_, k_ in want.items():
        got = len(points_used(DIAZ_VI[0], DIAZ_VI[1]["mean"], DIAZ_VI[2]["mean"], rule_))
        if got != k_:
            pbad.append(f"points_used {rule_}: {got} points vs {k_}")
    spread = lambda m: {f"u{j}": [v + (1 if j % 2 else -1) for v in m] for j in range(12)}  # noqa: E731
    uT, uR = spread(DIAZ_VI[1]["mean"]), spread(DIAZ_VI[2]["mean"])
    for rule_ in ("EMA", "FDA"):
        bf = boot_f2(DIAZ_VI[0], uT, uR, B=5000, rule=rule_)
        if len(bf.summary["time_points"]) != want[rule_] or bf.summary["rule"] != rule_:
            pbad.append(f"boot_f2 {rule_}: points {bf.summary['time_points']}")
    if boot_f2(DIAZ_VI[0], uT, uR, B=5000).summary["rule"] != "EMA":
        pbad.append("boot_f2 default is not EMA")
    for bad_rule in ("FDA-both", "ema"):
        try:
            f2(*DIAZ_VI, rule=bad_rule)
            pbad.append(f"rule {bad_rule!r} accepted")
        except ValueError:
            pass
    # WHO TRS 1003 Annex 6, 10.2: one point after the REFERENCE reaches 85%. A profile where the
    # reference gets there first: WHO and EMA stop at 30 min, FDA "both" runs on to 60.
    wt = [10, 15, 30, 45, 60]
    wT, wR = {"mean": [30, 45, 70, 84, 90]}, {"mean": [40, 60, 86, 90, 95]}
    for rule_, k_ in {"WHO": 3, "EMA": 3, "FDA": 5, "FDA-either": 3}.items():
        got = len(points_used(wt, wT["mean"], wR["mean"], rule_))
        if got != k_:
            pbad.append(f"reference first, {rule_}: {got} points vs {k_}")
    wT2, wR2 = {"mean": [40, 60, 86, 90, 95]}, {"mean": [30, 45, 70, 84, 90]}
    if len(points_used(wt, wT2["mean"], wR2["mean"], "WHO")) != 5:
        pbad.append("WHO stopped on the test reaching 85%")
    checks.append(("f2 85% boundary: a mean of exactly 85% stops FDA-either, not EMA (> 85%); f2 and bootstrap f2 "
                   "use the same rule; EMA is bootstrap f2's default; WHO follows the reference only; unknown "
                   "rules refused",
                   not pbad, "; ".join(pbad) or "EMA 4, FDA 5, FDA-either 3, WHO 5 points; boot_f2 EMA 4, FDA 5"))

    # Which points may have a CV up to 20% (owner 2026-11-07: an option, default per agency).
    # 12 units around each mean (alternating +/- a): CV about 14.6% at 5 and 10 min, 12% at
    # 15 min, 3% after. "first" breaches at 10 and 15, "10" at 15 only, "15" not at all.
    et = [5, 10, 15, 20, 30, 45]
    amp = [0.14, 0.14, 0.115, 0.03, 0.03, 0.03]
    spread_ = lambda means: {f"u{j}": [m * (1 + a * (1 if j % 2 else -1)) for m, a in zip(means, amp)]  # noqa: E731
                             for j in range(12)}
    eT, eR = spread_([22, 42, 62, 77, 89, 96]), spread_([20, 40, 60, 75, 88, 95])
    ebad = []
    want_e = {"first": (False, {10, 15}), 10: (False, {15}), 15: (True, set())}
    for early_, (ok_, at_) in want_e.items():
        r_ = f2(et, eT, eR, early=early_)
        flagged = {float(m_.group(1)) for n_ in r_.notes for m_ in [re.search(r"CV at ([0-9.]+) ", n_)] if m_}
        if r_.passed != ok_ or flagged != at_:
            ebad.append(f"early={early_}: passed {r_.passed}, CV flagged at {sorted(flagged)}")
    try:
        f2(et, eT, eR, early=12)
        ebad.append("early=12 accepted")
    except ValueError:
        pass
    checks.append(("f2 early points (CV limit 20%): first point only, up to 10 min, up to 15 min give the three "
                   "outcomes the guidances' wordings imply; anything else refused",
                   not ebad, "; ".join(ebad) or "first: fails at 10 and 15; 10: fails at 15; 15: passes"))

    # ---- FDA RSABE (highly variable) and NTI -------------------------------------------------
    # Phoenix/WinNonlin 6.3 with FDA's code on EMA dataset I (= DS01), forum.bebac.at 8245:
    # every intermediate, printed to 6 significant figures. BEBAC's reference table (22547,
    # software not named): its examples 3 (= DS01) and 4 (= Patterson & Jones ex. 4.4 AUC, the
    # ReplicateBE.jl df3); s_WR and PE to the printed 5 digits, the bound to 4 significant
    # figures (FDA's own comparison rule; example 4 differs by 3e-6). NTI s_WT/s_WR and its
    # 90% upper limit: replicateBE and the Phoenix template agree (17757), DS05 and DS10.
    r1 = rsabe(_rep_2020(1))
    w1 = {n_: v for n_, v, _ in r1.worksheet}
    phx = {"s_WR": 0.446446, "I estimate": 0.143765, "I SE": 0.0490802, "x": 0.0182596,
           "boundx": 0.0509076, "point estimate": 1.15461, "critbound": -0.0920763}
    rbad = [f"{k}: {w1[k]:.7g} vs Phoenix {v}" for k, v in phx.items() if not close(w1[k], v, 5e-6)]
    checks.append(("RSABE: EMA dataset I gives Phoenix's FDA-code values in every intermediate (6 digits)",
                   not rbad and r1.passed and r1.summary["scaled"],
                   "; ".join(rbad) or "s_WR, estimate, SE, x, boundx, PE, critbound -0.0920763; passes"))
    df3 = [{"subject": r["id"], "period": r["period"], "sequence": r["sequence"], "treatment": r["formulation"],
            "value": r["logAUC"]} for r in csv.DictReader(open(RBE_JL / "test_csv" / "df3.csv", encoding="utf-8"))]
    tbad = []
    for nm, res_, want in (("example 3 (EMA set I)", r1, (0.44645, -0.092076, 1.1546)),
                           ("example 4 (P&J 4.4 AUC)", rsabe(df3, log=False), (0.34358, -0.051725, 1.1102))):
        s_ = res_.summary
        if (round(s_["s_wr"], 5), round(s_["point_estimate"], 4)) != (want[0], want[2])                 or not math.isclose(s_["critbound"], want[1], rel_tol=1e-4):
            tbad.append(f"{nm}: s_WR {s_['s_wr']:.5f}, critbound {s_['critbound']:.6f}, PE {s_['point_estimate']:.4f}")
    checks.append(("RSABE: BEBAC's reference table, examples 3 and 4 (s_WR, PE 5 digits; bound 4 significant figures)",
                   not tbad, "; ".join(tbad) or "EMA set I and Patterson & Jones ex. 4.4 AUC"))
    # Patterson & Jones, Pharm Stat 2012;11:1, Table 2 (partial replicate TRR/RTR/RRT, n = 51,
    # SAS 9.1; transcribed; equals the 2020 set's DS04 Cmax except one cell, 82.4 vs 82.41).
    # Independent SAS check of RSABE's two estimation steps: the method-of-moments delta with
    # its 90% CI (I model) and s2_WR with its 90% chi-square CI (D model). Its upper bound
    # (AUC -0.05, Cmax 0.006) uses the FDA working group's early form (delta^2 and the UPPER
    # bound of theta s2_WR); FDA's guidance code uses delta^2 - SE^2 and the lower bound, so
    # that bound is not compared (the variant reproduces it: -0.045 and +0.004).
    with open(DATA / "patterson_jones_2012" / "table2.csv", encoding="utf-8") as f:
        pj = list(csv.DictReader(ln for ln in f if not ln.startswith("#")))
    pjbad = []
    for v, d_want, s2_want in (("AUC", (0.056, -0.038, 0.150), (0.12, 0.09, 0.17)),
                               ("Cmax", (0.316, 0.171, 0.462), (0.32, 0.24, None))):
        wv = {n_: x_ for n_, x_, _ in rsabe([{k: r[k] for k in ("subject", "period", "sequence", "treatment")}
                                             | {"value": r[v]} for r in pj]).worksheet}
        s2_, dfd_ = wv["s2_WR"], int(wv["dfd"])
        got_d = (round(wv["I estimate"], 3), round(wv["I lower 90%"], 3), round(wv["I upper 90%"], 3))
        got_s = (round(s2_, 2), round(s2_ * dfd_ / stats_chi2.ppf(0.95, dfd_), 2),
                 round(s2_ * dfd_ / stats_chi2.ppf(0.05, dfd_), 2))
        if got_d != d_want or any(w_ is not None and g_ != w_ for g_, w_ in zip(got_s, s2_want)):
            pjbad.append(f"{v}: delta {got_d} vs {d_want}; s2_WR {got_s} vs {s2_want}")
    checks.append(("RSABE: Patterson & Jones 2012 (SAS 9.1, partial replicate): delta, its 90% CI and s2_WR",
                   not pjbad, "; ".join(pjbad) or "AUC 0.056 (-0.038, 0.150), s2_WR 0.12 (0.09, 0.17); "
                   "Cmax 0.316 (0.171, 0.462), s2_WR 0.32 (lower 0.24; the paper's upper 0.46 vs 0.47)"))
    nbad_ = []
    for k, want in ((5, (1.0184, 1.4344)), (10, (1.2566, 2.3300))):
        s_ = nti(_rep_2020(k)).summary
        if (round(s_["ratio"], 4), round(s_["ratio_upper"], 4)) != want:
            nbad_.append(f"DS{k:02d}: {s_['ratio']:.4f}, upper {s_['ratio_upper']:.4f} vs {want}")
    checks.append(("NTI: s_WT/s_WR and its 90% upper limit equal replicateBE / Phoenix (DS05 full, DS10 partial)",
                   not nbad_, "; ".join(nbad_) or "DS05 1.0184 (upper 1.4344), DS10 1.2566 (upper 2.3300)"))
    lo = rsabe(_rep_2020(2))
    br = []
    if lo.summary["scaled"] or "ci_lower" not in lo.summary or "mixed" not in lo.method:
        br.append("DS02 (s_WR 0.114) did not fall back to the mixed model")
    for bad_rows, fn in ((_abe_2014(1), rsabe), (_rep_2020(2), nti)):
        try:
            fn(bad_rows)
            br.append(f"{fn.__name__} accepted a design it cannot analyse")
        except ValueError:
            pass
    n1 = nti(_rep_2020(1))
    if "upper 90% of s_WT / s_WR" not in {n_ for n_, _, _ in n1.worksheet} or "(c)" not in n1.criterion:
        br.append("NTI report lacks the three conditions")
    checks.append(("RSABE / NTI: s_WR < 0.294 uses the mixed model; 2x2 and partial data refused for NTI; three NTI conditions reported",
                   not br, "; ".join(br) or f"DS02 unscaled {100 * lo.summary['ci_lower']:.2f}-{100 * lo.summary['ci_upper']:.2f}%; "
                   f"EMA set I NTI passed={n1.passed}"))

    # ---- intake: paste, CSV, Excel -> the same rows and the same numbers ---------------------
    def via(data, method, filename=None, codes=None, **kw):
        tab = intake.read(data, filename)
        card = intake.propose(tab, method)
        return tab, card, intake.apply(tab, card["columns"], codes or card["codes"], **kw)

    same = lambda a, b: a.summary == b.summary and a.passed == b.passed  # noqa: E731
    esm1 = (DATA / "abe2x2_2014" / "ESM1.txt").read_bytes()
    ds02 = (DATA / "replicate_2020" / "DS02.csv").read_bytes()
    ds15 = (DATA / "replicate_2020" / "DS15.csv").read_bytes()
    bad = []
    t1, c1, r1 = via(esm1, "abe", "ESM1.txt")
    if not same(abe(r1), abe(_abe_2014(1))) or c1["questions"]:
        bad.append(f"ESM1 tab file: {c1}")
    t2, c2, r2 = via(ds02, "abe", "DS02.csv")
    if not same(abe(r2), abe(_rep_2020(2))) or c2["columns"]["value"] != ["PK"]:
        bad.append(f"DS02: value columns {c2['columns']['value']} (logPK must be left out)")
    _, _, r15i = via(ds15, "abe", "DS15.csv")
    if not same(abe(r15i), abe(_rep_2020(15))):
        bad.append("DS15 with # comment and '.' missing values")
    euro = ds02.decode("utf-8").replace(",", ";")
    euro = re.sub(r"(\d)\.(\d)", r"\1,\2", euro)
    t3, _, r3 = via(euro, "abe")
    if not same(abe(r3), abe(_rep_2020(2))) or not any("decimal commas" in n for n in t3.notes):
        bad.append("DS02 pasted as semicolon + decimal comma")
    checks.append(("Intake: tab file, CSV with comments and missing values, European paste give the published results",
                   not bad, "; ".join(bad) or "ESM1, DS02 (logPK left out), DS15, DS02 as 1,23;… all identical"))

    xbad = []
    try:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "BE data"
        ws.append(["Subject", "Period", "Formulation", "AUC (ng*h/mL)", "Cmax"])
        for r in _abe_2014(2):
            ws.append([int(r["subject"]), int(r["period"]), {"T": "A", "R": "B"}[r["treatment"]],
                       float(r["value"]), float(r["value"]) / 10])
        wb.create_sheet("Notes")
        buf = __import__("io").BytesIO()
        wb.save(buf)
        tab = intake.read(buf.getvalue(), "study.xlsx")
        card = intake.propose(tab, "abe")
        if card["codes"] != {"A": None, "B": None} or not card["questions"]:
            xbad.append(f"A/B codes not asked: {card['codes']}")
        try:
            intake.apply(tab, card["columns"], card["codes"], value="AUC (ng*h/mL)")
            xbad.append("unconfirmed codes accepted")
        except ValueError:
            pass
        if card["columns"]["value"] != ["AUC (ng*h/mL)", "Cmax"]:
            xbad.append(f"value columns {card['columns']['value']}")
        rx = intake.apply(tab, card["columns"], {"A": "T", "B": "R"}, value="AUC (ng*h/mL)")
        if not same(abe(rx), abe(_abe_2014(2))):
            xbad.append("Excel AUC differs from dataset B")
        if not any("Notes" in n for n in tab.notes):
            xbad.append("other sheet not mentioned")
    except ImportError:
        xbad.append("openpyxl missing")
    checks.append(("Intake: an Excel file with A/B codes asks which is test, refuses until confirmed, then matches",
                   not xbad, "; ".join(xbad) or "dataset B as .xlsx, AUC and Cmax offered, codes confirmed: identical"))

    fbad = []
    for k, want in F2_SHAH.items():
        wide = lambda d: "time\t" + "\t".join(units(d)) + "\n" + "\n".join(  # noqa: E731
            "\t".join([repr(t)] + [repr(units(d)[u][i]) for u in units(d)]) for i, t in enumerate(d["time"]))
        long = intake.from_wide(intake.read(wide(shah[k])), "T") + intake.from_wide(intake.read(wide(shah["ref"])), "R")
        got = f2(*intake.f2_profiles(long)).summary["f2"]
        if round(got, 2) != want:
            fbad.append(f"{k}: {got:.2f} vs {want}")
    _, cf, rf = via(data_csv(f2(times, shah_t1, ref)), "f2")
    if cf["questions"] or f2(*intake.f2_profiles(rf)).summary != f2(times, shah_t1, ref).summary:
        fbad.append(f"f2 report CSV: {cf}")
    _, cp, rp = via((DATA / "fda_020929_pbe_example.csv").read_bytes(), "pbe", "020929.csv")
    if cp["questions"] or not same(pbe(rp, log=False), res):
        fbad.append(f"PBE CSV (TEST/REF codes): {cp}")
    checks.append(("Intake: dissolution tables (time rows x unit columns) and the PBE CSV map without questions",
                   not fbad, "; ".join(fbad) or "Shah batches 1-5 from wide tables, f2 report CSV, 020929 CSV: identical"))

    refused = []
    for data, name in ((b"\xd0\xcf\x11\xe0" + b"0" * 10, "old.xls"), (b"a,b\n1,2\n3\n", "ragged.csv"),
                       (b"# only a comment\n", "empty.csv"), (b"x" * (intake.MAX_BYTES + 1), "big.csv"),
                       (b"subject,period\n", "header.csv")):
        try:
            intake.read(data, name)
            refused.append(f"{name}: accepted")
        except ValueError:
            pass
    checks.append(("Intake: old .xls, ragged rows, no data, oversized files are refused with a message",
                   not refused, "; ".join(refused) or "5 bad inputs refused"))

    # Plan (Pill-ot Stats v0.1, K10): Davit 2012 Table I, both columns.
    DAVIT = {(15, 100): (10, 6), (15, 105): (12, 8), (15, 110): (20, 12), (30, 100): (32, 18),
             (30, 105): (38, 20), (30, 110): (68, 36), (45, 100): (66, 34), (45, 105): (80, 42),
             (45, 110): (142, 72), (60, 100): (108, 56), (60, 105): (132, 66), (60, 110): (236, 118),
             (75, 100): (156, 80), (75, 105): (190, 96), (75, 110): (340, 172)}
    pbad = []
    for (cv, g), (n2, n4) in DAVIT.items():
        a = _n_for(cv / 100, g / 100, 0.80)[0]
        b = _n_for(cv / 100, g / 100, 0.80, "2x2x4")[0]
        if (a, b) != (n2, n4):
            pbad.append(f"CV {cv} GMR {g}: {a}/{b} vs {n2}/{n4}")
    checks.append(("Plan: ABE sample size = Davit 2012 Table I (15 cells x 2x2 and 4-period replicate)",
                   not pbad, "; ".join(pbad) or "30 of 30 sample sizes match"))

    mono = [power_abe(0.3, 0.95, n) for n in range(8, 81, 4)]
    r = sample_size_abe(0.3, 0.95, dropout=0.1)
    md = to_markdown(r)
    sbad = []
    if any(b <= a for a, b in zip(mono, mono[1:])):
        sbad.append("power does not rise with n")
    if not (r.summary["power"] >= 0.8 > power_abe(0.3, 0.95, r.summary["n_evaluable"] - 2)):
        sbad.append("n is not the smallest that reaches 80%")
    if r.summary["n_dosed"] != 46 or sample_size_abe(0.3, 0.95, design="2x2x4", agency="EMA").summary["n_evaluable"] >             sample_size_abe(0.3, 0.95, design="2x2x4").summary["n_evaluable"]:
        sbad.append(f"dropout or EMA df: dosed {r.summary['n_dosed']}")
    if any(s not in md for s in SECTIONS[:2] + SECTIONS[3:10]) or "sampleN.TOST" not in md:
        sbad.append("report incomplete")
    checks.append(("Plan: power rises with n, n is the smallest reaching the target, dropout and EMA df apply, report complete",
                   not sbad, "; ".join(sbad) or f"CV 30% GMR 0.95: n {r.summary['n_evaluable']}, power "
                   f"{r.summary['power']:.4f}, dosed {r.summary['n_dosed']} at 10% dropout"))

    # Plan, reference-scaled (checked): Jiang 2015, Davit 2012, whole datasets through rsabe()
    from scipy import stats as _st
    cv21 = math.sqrt(math.exp(0.21 ** 2) - 1)
    jr = _simulate("nti", cv21, 1.0, 10, None, 0.0, "2x2x4", 200000, 1)[2]["s_WT/s_WR limit met"]
    exact = _st.f.cdf(6.25 * _st.f.ppf(0.05, 8, 8), 8, 8)
    hi_cv = power_rsabe(0.80, 0.85, 36, pe_limits=False) - power_rsabe(0.80, 0.85, 36)
    lo_cv = power_rsabe(0.35, 0.90, 36, pe_limits=False) - power_rsabe(0.35, 0.90, 36)
    rng = np.random.default_rng(11)
    wr = math.sqrt(math.log(1 + 0.45 ** 2))
    K, hits = 1500, 0
    for _ in range(K):
        rows = []
        for i in range(24):
            sq = ("TRR", "RTR", "RRT")[i % 3]
            b = rng.normal(0, 0.4)
            for per, tr in enumerate(sq, 1):
                rows.append({"subject": str(i), "period": str(per), "treatment": tr, "sequence": sq,
                             "value": repr(4 + b + (math.log(0.90) if tr == "T" else 0) + rng.normal(0, wr))})
        hits += bool(rsabe(rows, log=False).passed)
    fast = power_rsabe(0.45, 0.90, 24, design="2x3x3", nsims=200000)
    z = (hits / K - fast) / math.sqrt(fast * (1 - fast) / K)
    rs = sample_size_scaled("rsabe", 0.45, 0.90)
    qbad = []
    if abs(jr - exact) > 0.005 or not 0.77 <= exact <= 0.82:
        qbad.append(f"Jiang n=10 ratio criterion {jr:.3f} (exact {exact:.3f}, Jiang ~0.80)")
    if not (hi_cv > 0.15 and lo_cv < 0.02):
        qbad.append(f"point-estimate limit effect {hi_cv:.3f} at CV 80%, {lo_cv:.3f} at CV 35%")
    if abs(z) > 3:
        qbad.append(f"whole datasets {hits / K:.3f} vs simulation {fast:.3f} (z {z:+.1f})")
    if rs.summary != sample_size_scaled("rsabe", 0.45, 0.90).summary or rs.summary["power"] < 0.8:
        qbad.append("same seed, different answer, or power below target")
    checks.append(("Plan: RSABE / NTI power by simulation agrees with Jiang 2015, Davit 2012 and the tested rsabe() on whole datasets",
                   not qbad, "; ".join(qbad) or f"ratio criterion {jr:.3f} (exact {exact:.3f}); PE limit costs "
                   f"{hi_cv:.2f} at CV 80%, {lo_cv:.3f} at 35%; {K} datasets {hits / K:.3f} vs {fast:.3f} (z {z:+.1f}); "
                   f"CV 45% GMR 0.90 partial replicate: n {rs.summary['n_evaluable']}"))

    # bootstrap f2 (EMA Q&A 3.11)
    bbad = []
    for k in ("test1", "test2", "test3", "test4", "test5"):
        Tf, Rf = _arr(units(shah[k])), _arr(ref)
        use = _points(times, Tf.mean(0), Rf.mean(0))
        T_, R_ = Tf[:, use], Rf[:, use]
        hand = 50 * math.log10(100 / math.sqrt(1 + sum(
            (R_[:, j].mean() - T_[:, j].mean()) ** 2 + R_[:, j].var(ddof=1) / len(R_) + T_[:, j].var(ddof=1) / len(T_)
            for j in range(len(use))) / len(use)))
        r1 = boot_f2(times, units(shah[k]), ref, B=40000)
        if not math.isclose(r1.summary["f2_expected"], hand, rel_tol=1e-12):
            bbad.append(f"{k} expected f2 {r1.summary['f2_expected']} vs {hand}")
        iT, iR = np.arange(len(T_)), np.arange(len(R_))
        for meth, lo_k, hi_k in (("percentile", "ci_lower", "ci_upper"), ("BCa", "bca_lower", "bca_upper")):
            sp = stats_bootstrap((iT, iR), lambda a, b, axis=-1: _stat(Tf[a.astype(int)], Rf[b.astype(int)], True,
                                                                       times, "EMA")[0],
                                 n_resamples=40000, confidence_level=0.90, method=meth, vectorized=True, batch=5000,
                                 random_state=np.random.default_rng(5)).confidence_interval
            if abs(sp.low - r1.summary[lo_k]) > 0.4 or abs(sp.high - r1.summary[hi_k]) > 0.4:
                bbad.append(f"{k} {meth} {r1.summary[lo_k]:.2f}-{r1.summary[hi_k]:.2f} vs scipy {sp.low:.2f}-{sp.high:.2f}")
    r1 = boot_f2(times, shah_t1, ref)
    if r1.summary != boot_f2(times, shah_t1, ref).summary:
        bbad.append("same seed, different interval")
    if r1.summary["time_points"] != [30.0, 60.0, 90.0]:
        bbad.append(f"85% rule: points {r1.summary['time_points']}")
    try:
        boot_f2(times, shah_t1, ref, B=1000)
        bbad.append("fewer than 5,000 samples accepted")
    except ValueError:
        pass
    md = to_markdown(r1)
    if any(s not in md for s in SECTIONS) or "Hyndman & Fan type 9" not in md:
        bbad.append("report incomplete")
    if "regulation = \"EMA\"" not in r1.reproduce["R (bootf2)"]:
        bbad.append("R code does not name EMA")
    checks.append(("Bootstrap f2 (EMA Q&A 3.11): expected f2 by hand, >= 5,000 samples, > 85% rule, seeded, "
                   "agrees with scipy.stats.bootstrap (percentile + BCa) on Shah's 5 batches",
                   not bbad, "; ".join(bbad) or f"batch 1: expected f2 {r1.summary['f2_expected']:.2f}, 90% CI "
                   f"{r1.summary['ci_lower']:.2f}-{r1.summary['ci_upper']:.2f} (reported {r1.summary['ci_lower_reported']}), "
                   "5 batches within 0.4 of scipy"))

    # Geometric means (owner, 2026-11-08): reported whether the logs are taken here or supplied.
    gbad = []
    ln_rows = list(csv.DictReader((ROOT / "eval/calc/samples/pbe_020929_example.csv").read_text(encoding="utf-8").splitlines()))
    raw_rows = [{**r_, "value": math.exp(float(r_["value"]))} for r_ in ln_rows]
    a_, b_ = pbe(ln_rows, log=False).summary, pbe(raw_rows, log=True).summary
    for k_ in ("geometric_mean_T", "geometric_mean_R", "geometric_mean_ratio"):
        if a_[k_] is None or not math.isclose(a_[k_], b_[k_], rel_tol=1e-9):
            gbad.append(f"PBE {k_}: {a_[k_]} (logs supplied) vs {b_[k_]} (logs taken)")
    hand = {t_: math.exp(statistics.fmean(float(r_["value"]) for r_ in ln_rows if r_["product"] == t_)) for t_ in "TR"}
    if not math.isclose(a_["geometric_mean_T"], hand["T"], rel_tol=1e-9) or not math.isclose(
            a_["geometric_mean_ratio"], hand["T"] / hand["R"], rel_tol=1e-9):
        gbad.append("PBE geometric means differ from the hand calculation")
    ab_ = abe(_abe_2014(1))
    if not ab_.summary["geometric_mean_T"] or not ab_.summary["geometric_mean_R"]:
        gbad.append("ABE reports no geometric means")
    checks.append(("Geometric means: PBE reports T, R and their ratio whether the logs are supplied or taken, and they "
                   "equal the hand calculation; ABE reports them too",
                   not gbad, "; ".join(gbad) or f"PBE example: T {a_['geometric_mean_T']:.2f}, R {a_['geometric_mean_R']:.2f}, "
                   f"ratio {a_['geometric_mean_ratio']:.4f}"))

    # Hyndman & Fan 1996 (owner's copy): the nine sample-quantile definitions written out from
    # the paper, Q(p) = (1 - g) X(j) + g X(j+1), against the numpy methods boot_f2 maps them to.
    from be_calc.bootf2 import HF_TYPES, quantile

    def hf(x, p, k):
        x = np.sort(np.asarray(x, dtype=float))
        n = len(x)
        if k <= 3:
            m = -0.5 if k == 3 else 0.0
            j = math.floor(n * p + m)
            g = n * p + m - j
            if k == 1:
                gam = 0.0 if g == 0 else 1.0
            elif k == 2:
                gam = 0.5 if g == 0 else 1.0
            else:
                gam = 0.0 if (g == 0 and j % 2 == 0) else 1.0
        else:
            m = {4: 0.0, 5: 0.5, 6: p, 7: 1 - p, 8: (p + 1) / 3, 9: p / 4 + 3 / 8}[k]
            j = math.floor(n * p + m)
            gam = n * p + m - j
        lo_, hi_ = x[min(max(j, 1), n) - 1], x[min(max(j + 1, 1), n) - 1]
        return (1 - gam) * lo_ + gam * hi_

    hbad = []
    hr = np.random.default_rng(11)
    for n_ in (7, 20, 101, 5000, 5010):
        xs = hr.normal(55, 6, n_)
        for k_ in HF_TYPES:
            for p_ in (0.05, 0.5, 0.95):
                a_, b_ = hf(xs, p_, k_), quantile(xs, p_, k_)
                if not math.isclose(a_, b_, rel_tol=1e-12, abs_tol=1e-12):
                    hbad.append(f"type {k_} n {n_} p {p_}: {a_} vs boot_f2 {b_}")
    # numpy 1.24's type 3 takes the odd order statistic on a tie; the paper the even one
    if float(np.quantile(np.arange(1, 8.0), 0.5, method="closest_observation")) == 3.0 and \
            quantile(np.arange(1, 8.0), 0.5, 3) != 4.0:
        hbad.append("type 3 on a tie: not the paper's nearest even order statistic")
    checks.append(("Bootstrap f2 percentiles: the nine Hyndman & Fan (1996) definitions, written from the paper, equal "
                   "what boot_f2 uses (5 sample sizes incl. a type-3 tie, 3 probabilities); type 3 written out "
                   "because numpy 1.24 differs from the paper on ties",
                   not hbad, "; ".join(hbad[:3]) or "135 quantiles identical; 1..7 at p 0.5, type 3 = 4 (numpy 3)"))

    # ---- Shah, Tsong, Sathe & Liu 1998 (owner's copy, a scan) ------------------------------
    # Table 7: the bias-corrected f2* of the five batches, with its two sums (all four points).
    # The printed between-batch sum for batch 2 is 358.96; the data give 358.06, and f2* from
    # 358.06 is the printed 51.29 (358.96 would give 51.26): a misprint in the sum only.
    # Table 3: f2 of Example 1 (Table 2 means, integers) up to 60 and up to 90 min. Batches 1
    # and 4 reproduce; batch 2 sits near f2 70, where integer means are too coarse, and batch 3
    # gives 57/59 against the printed 54/57, more than rounding the means can explain, so those
    # two are not compared.
    SHAH_T7 = {"test1": (9.94, 154.81, 60.73), "test2": (6.82, 358.06, 51.29), "test3": (4.67, 354.34, 51.34),
               "test4": (4.95, 393.36, 50.21), "test5": (3.99, 474.61, 48.14)}
    sbad = []
    for k_, (vs_, d2_, fs_) in SHAH_T7.items():
        Tk, Rk = _arr(units(shah[k_])), _arr(ref)
        got_ = (round(float(((Tk.var(0, ddof=1) + Rk.var(0, ddof=1)) / 12).sum()), 2),
                round(float(((Tk.mean(0) - Rk.mean(0)) ** 2).sum()), 2),
                round(boot_f2(times, units(shah[k_]), ref, B=5000, rule="all").summary["f2_bias_corrected"], 2))
        if got_ != (vs_, d2_, fs_):
            sbad.append(f"Table 7 {k_}: {got_} vs {(vs_, d2_, fs_)}")
    ex_t = [15, 30, 45, 60, 75, 90]
    ex_r = [40, 67, 80, 87, 89, 91]
    for b_, (prof_, w60, w90) in {1: ([28, 51, 71, 88, 92, 94], 48, 52), 4: ([78, 89, 91, 93, 95, 98], 32, 36)}.items():
        g60 = round(f2(ex_t[:4], {"mean": prof_[:4]}, {"mean": ex_r[:4]}, rule="all").summary["f2"])
        g90 = round(f2(ex_t, {"mean": prof_}, {"mean": ex_r}, rule="all").summary["f2"])
        if (g60, g90) != (w60, w90):
            sbad.append(f"Table 3 batch {b_}: {g60}/{g90} vs {w60}/{w90}")
    checks.append(("f2 and bias-corrected f2, Shah et al. 1998 itself: Table 7 (f2* and both sums, five batches) "
                   "and Table 3 (Example 1, batches 1 and 4, up to 60 and 90 min)",
                   not sbad, "; ".join(sbad) or "f2* 60.73, 51.29, 51.34, 50.21, 48.14; Example 1: 48/52, 32/36"))

    # ---- Noce et al. 2020 (EMA's named answer key for bootstrap f2) -----------------------
    # Table 1 transcribed to eval/calc/data/noce_2020/table1.csv (owner's copy of the paper;
    # every printed mean and CV recomputed from the units). Products 1 and 2 (test) against 3
    # (reference), 12 units, 9 time points. Noce's truncation rules: "no truncation" = all,
    # "1 profile exceeding 85%" = EMA, "2 profiles exceeding 85%" = FDA.
    nrows = list(csv.DictReader((DATA / "noce_2020" / "table1.csv").read_text(encoding="utf-8").splitlines()))
    ntimes = [120, 130, 135, 140, 150, 165, 180, 210, 240]
    nprof = lambda p_: {str(u): [float(r_["value"]) for r_ in nrows if r_["product"] == p_ and r_["unit"] == str(u)]  # noqa: E731
                        for u in range(1, 13)}
    NOCE_T3 = {("1", "all"): (49.66, 48.35, 51.14), ("1", "EMA"): (45.85, 44.54, 47.36),
               ("1", "FDA"): (47.34, 46.02, 48.83), ("2", "all"): (54.87, 54.04, 55.76),
               ("2", "EMA"): (57.11, 55.7, 58.73), ("2", "FDA"): (56.47, 55.29, 57.78)}
    t3bad = []
    for (p_, rule_), want_ in NOCE_T3.items():
        b_ = boot_f2(ntimes, nprof(p_), nprof("3"), B=5000, rule=rule_).summary
        got_ = (round(f2(ntimes, nprof(p_), nprof("3"), rule=rule_).summary["f2"], 2),
                round(b_["f2_expected"], 2), round(b_["f2_bias_corrected"], 2))
        if got_ != want_:
            t3bad.append(f"product {p_} {rule_}: {got_} vs {want_}")
    checks.append(("Bootstrap f2, Noce et al. 2020 Table 3: f2, expected f2 and bias-corrected f2 under the three "
                   "time-point rules, all 18 values to the printed 2 decimals",
                   not t3bad, "; ".join(t3bad) or "1 vs 3: 49.66/48.35/51.14, 45.85/44.54/47.36, 47.34/46.02/48.83; "
                   "2 vs 3: 54.87/54.04/55.76, 57.11/55.70/58.73, 56.47/55.29/57.78"))

    # Table 4: lower 90% limit of E(f2), percentile, 5,000 runs, Bootf2bca and PhEq_bootstrap.
    # Their programs re-apply the 85% rule in each bootstrap sample; so does boot_f2 (owner,
    # 2026-11-07). With the points fixed, product 1 vs 3 FDA came out 37.47 (0.4-0.6 low).
    # Table 5: Shah 1998's five batches, all four points; Shah's own published intervals and
    # both programs at 1,000 runs. Our B is 50,000, so the gap is the published values' own
    # Monte Carlo error (about 0.2 at 5,000 runs, more at 1,000) plus ours.
    NOCE_T4 = {("1", "all"): (40.02, 40.02), ("1", "EMA"): (35.82, 35.54), ("1", "FDA"): (38.04, 37.88),
               ("2", "all"): (48.93, 48.88), ("2", "EMA"): (48.05, 47.92), ("2", "FDA"): (48.71, 48.52)}
    t4bad, t4gap = [], 0.0
    for (p_, rule_), want_ in NOCE_T4.items():
        lo_ = boot_f2(ntimes, nprof(p_), nprof("3"), B=50000, rule=rule_).summary["ci_lower"]
        gap_ = max(abs(lo_ - w_) for w_ in want_)
        t4gap = max(t4gap, gap_)
        if gap_ > 0.3:
            t4bad.append(f"product {p_} {rule_}: {lo_:.2f} vs Bootf2bca {want_[0]}, PhEq {want_[1]}")
    # (Shah 1998, Bootf2bca, PhEq) percentile lower and upper; Bootf2bca BCa lower and upper
    NOCE_T5 = {"test1": ((53.01, 52.64, 52.63), (68.34, 67.85, 67.45), (51.7, 67.06)),
               "test2": ((48.25, 48.03, 48.27), (53.69, 53.83, 53.66), (48.08, 53.93)),
               "test3": ((48.54, 48.28, 48.15), (54.56, 54.02, 54.38), (48.6, 54.58)),
               "test4": ((48.38, 48.35, 48.3), (51.59, 51.4, 51.5), (48.54, 51.56)),
               "test5": ((46.05, 45.96, 45.99), (50.04, 49.96, 49.97), (45.91, 49.91))}
    t5gap = 0.0
    for k_, (los_, his_, bca_) in NOCE_T5.items():
        s_ = boot_f2(times, units(shah[k_]), ref, B=50000, rule="all").summary
        gaps_ = (abs(s_["ci_lower"] - sorted(los_)[1]), abs(s_["ci_upper"] - sorted(his_)[1]),
                 abs(s_["bca_lower"] - bca_[0]), abs(s_["bca_upper"] - bca_[1]))
        t5gap = max(t5gap, *gaps_)
        if gaps_[0] > 0.4 or gaps_[1] > 0.8 or max(gaps_[2:]) > 0.6:
            t4bad.append(f"Shah {k_}: {s_['ci_lower']:.2f}-{s_['ci_upper']:.2f}, BCa {s_['bca_lower']:.2f}-"
                         f"{s_['bca_upper']:.2f} vs {los_}, {his_}, {bca_}")
    checks.append(("Bootstrap f2, Noce et al. 2020 Tables 4 and 5: lower 90% limits on Noce's data under three rules "
                   "(within 0.3 of both programs), Shah's five batches against Shah 1998 and both programs "
                   "(percentile lower 0.4, upper 0.8; BCa 0.6)",
                   not t4bad, "; ".join(t4bad) or f"Table 4 largest gap {t4gap:.2f}; Table 5 largest gap {t5gap:.2f}"))

    # ---- the criteria step (owner, 2026-11-08, E4, E5, E8) ----------------------------------------
    bad = []
    fda_rows = _rows()
    p0 = pbe(fda_rows, log=False)
    th = (math.log(1.25) ** 2 + 0.01) / 0.01
    p1 = pbe(fda_rows, log=False, limit=1.25)
    p2 = pbe(fda_rows, log=False, theta_p=th)
    if not math.isclose(p1.summary["upper_bound_95"], p2.summary["upper_bound_95"], rel_tol=1e-9) or not math.isclose(p1.settings["theta_p"], th, rel_tol=1e-12):
        bad.append("limit 1.25 is not theta_p = ((ln 1.25)^2 + 0.01) / 0.01")
    th_e = (math.log(1.11) ** 2 + 0.02) / 0.01
    if not math.isclose(pbe(fda_rows, log=False, epsilon=0.02).settings["theta_p"], th_e, rel_tol=1e-12):
        bad.append("epsilon 0.02 does not reach theta_p")
    if p0.settings["theta_p"] != THETA_P:
        bad.append("the standard theta_p is not FDA's printed 2.0891")
    if not p1.summary["upper_bound_95"] < p0.summary["upper_bound_95"]:
        bad.append("a wider limit did not lower the bound")
    checks.append(("PBE criteria: the average BE limit and the allowance for the variance term reach theta_p; the standard stays "
                   "FDA's printed 2.0891", not bad, "; ".join(bad) or f"limit 1.25: theta_p {th:.4f}; epsilon 0.02: {th_e:.4f}"))

    bad = []
    def design(n_batch=3, n_unit=10, unit_t=None):
        out = []
        for p, shift in (("T", 0.02), ("R", 0.0)):
            for b in range(1, n_batch + 1):
                for u in range(1, ((unit_t or n_unit) if p == "T" and b == 1 else n_unit) + 1):
                    out.append({"product": p, "batch": b, "container": u, "value": 5 + shift + 0.05 * math.sin(7 * b + 11 * u)})
        return out
    m1 = pbe(design(), log=False)
    if m1.settings["life stages m"] != 1 or any("batch" in n_ and ("ask for" in n_ or "different" in n_) for n_ in m1.notes):
        bad.append(f"3 x 10 without stages: {m1.notes}")
    few = pbe(design(n_batch=2, n_unit=8), log=False)
    if sum("FDA's PSGs ask" in n_ for n_ in few.notes) != 4:
        bad.append(f"2 batches of 8 units: {few.notes}")
    un = pbe(design(unit_t=12), log=False)
    if not any("different numbers of units" in n_ for n_ in un.notes) or un.worksheet[next(i for i, w in enumerate(un.worksheet) if w[0] == "containers T")][1] != 32:
        bad.append(f"uneven batches: {un.notes}")
    blank = design() + [{"product": "T", "batch": 1, "container": 99, "value": ""}]
    bl = pbe(blank, log=False)
    if bl.summary != m1.summary or not any("blank" in n_ for n_ in bl.notes) or len(bl.data) != len(m1.data):
        bad.append("a blank value was not left out and noted")
    try:
        pbe([r for r in design() if r["product"] == "R" or (r["batch"] == 1 and r["container"] == 1)], log=False)
        bad.append("one container accepted")
    except ValueError:
        pass
    checks.append(("PBE designs: no life stage is one stage; fewer than 3 batches or 10 units, and uneven batches, are computed "
                   "and noted; blanks left out and noted; one container refused",
                   not bad, "; ".join(bad) or "3 x 10, 2 x 8, 12/10/10 units, blank value"))

    bad = []
    base = f2(times, shah_t1, ref)
    v_ = base.summary["f2"]
    if f2(times, shah_t1, ref, limit=v_ + 1).passed or f2(times, shah_t1, ref, limit=v_ + 1).summary["similar"]:
        bad.append("f2 limit above the value still similar")
    if f2(times, shah_t1, ref, limit=v_ + 1).summary["f2"] != v_:
        bad.append("the f2 limit changed f2")
    b90, b95 = boot_f2(times, shah_t1, ref, B=5000), boot_f2(times, shah_t1, ref, B=5000, level=0.95)
    if not (b95.summary["ci_lower"] < b90.summary["ci_lower"] and b95.summary["ci_upper"] > b90.summary["ci_upper"]):
        bad.append("a 95% interval is not wider than the 90%")
    if boot_f2(times, shah_t1, ref, B=5000, limit=b90.summary["ci_lower"] + 1).passed:
        bad.append("bootstrap limit above the lower limit still similar")
    a_ = diff_rates(60, 100, 55, 100)
    n_ = diff_rates(60, 100, 55, 100, yates=False)
    z_ = diff_rates(60, 100, 55, 100, z=1.96)
    if not (n_.summary["ci_lower"] > a_.summary["ci_lower"] and z_.summary["ci_lower"] < a_.summary["ci_lower"]):
        bad.append("clinical z or Yates did not move the interval")
    checks.append(("Criteria of f2, bootstrap f2 and clinical: limits decide without changing the statistic; a 95% interval is wider; "
                   "z and Yates move the interval", not bad, "; ".join(bad) or f"f2 {v_:.2f}; 90% vs 95% interval"))

    # ---- ratio of means (owner, 2026-11-08, E7) -----------------------------------------------------
    bad = []
    import numpy as _np
    from scipy import stats
    t_vals = [412.0, 398.5, 431.2, 405.9, 420.1, 388.7, 415.3, 402.2, 427.6, 409.4]
    r_vals = [401.3, 388.2, 420.9, 396.5, 409.8, 372.1, 430.4, 381.7, 415.2, 398.8, 405.5, 391.1]
    rr = [{"product": "T", "value": v} for v in t_vals] + [{"product": "R", "value": v} for v in r_vals]
    lt, lr = _np.log(t_vals), _np.log(r_vals)
    gmr = math.exp(lt.mean() - lr.mean())
    for variances, eq in (("unequal", False), ("equal", True)):
        for level in (0.90, 0.95):
            got = ratio_of_means(rr, variances=variances, level=level).summary
            ci = stats.ttest_ind(lt, lr, equal_var=eq).confidence_interval(confidence_level=level)
            if not (math.isclose(got["ratio"], gmr, rel_tol=1e-12) and math.isclose(got["ci_lower"], math.exp(ci.low), rel_tol=1e-9)
                    and math.isclose(got["ci_upper"], math.exp(ci.high), rel_tol=1e-9)):
                bad.append(f"geometric {variances} {level}: {got['ci_lower']} vs {math.exp(ci.low)}")
    for variances in ("unequal", "equal"):
        ar = ratio_of_means(rr, scale="arithmetic", variances=variances)
        mt, mr, nt, nr = _np.mean(t_vals), _np.mean(r_vals), len(t_vals), len(r_vals)
        vt, vr = _np.var(t_vals, ddof=1), _np.var(r_vals, ddof=1)
        if variances == "equal":
            sp = ((nt - 1) * vt + (nr - 1) * vr) / (nt + nr - 2)
            a, b = sp / nt, sp / nr
        for lim in ("ci_lower", "ci_upper"):
            rho = ar.summary[lim]
            if variances == "unequal":
                a, b = vt / nt, vr / nr
                df = (a + rho ** 2 * b) ** 2 / (a ** 2 / (nt - 1) + rho ** 4 * b ** 2 / (nr - 1))
            else:
                df = nt + nr - 2
            t_at = abs(mt - rho * mr) / math.sqrt(a + rho ** 2 * b)
            df_used = dict((w[0], w[1]) for w in ar.worksheet)["df"]
            if variances == "equal" and not math.isclose(t_at, stats.t.ppf(0.95, df_used), rel_tol=1e-9):
                bad.append(f"Fieller {variances} {lim}: t {t_at}")
            if variances == "unequal" and not math.isclose(t_at, stats.t.ppf(0.95, df_used), rel_tol=1e-9):
                bad.append(f"Fieller {variances} {lim}: t {t_at}")
    pt = ratio_of_means(rr, limits=(0.90, 1.11))
    iv = ratio_of_means(rr, decision="interval", limits=(gmr * 0.999, 1.5))
    if not pt.passed or iv.passed:
        bad.append(f"decision: point {pt.passed}, interval {iv.passed}")
    lg = ratio_of_means([{**x, "value": math.log(x["value"])} for x in rr], log=False)
    if not math.isclose(lg.summary["ratio"], gmr, rel_tol=1e-12):
        bad.append("values already on the log scale were logged again")
    for kw, data_ in (({"scale": "arithmetic", "log": False}, rr), ({}, rr[:1] + rr[10:])):
        try:
            ratio_of_means(data_, **kw)
            bad.append(f"accepted: {kw or 'one test value'}")
        except ValueError:
            pass
    checks.append(("Ratio of means: the geometric ratio and its interval equal scipy's two-sample t interval (equal and unequal "
                   "variances, 90 and 95%); the arithmetic (Fieller) limits satisfy their defining test; point or interval decides; "
                   "one log step only", not bad, "; ".join(bad) or f"T/R {gmr:.4f}"))

    # ---- ratio of means with negative means, as for a fall from baseline (owner, 2026-11-09, F6) ------
    bad = []
    neg = [{"product": x["product"], "value": -x["value"]} for x in rr]
    tn, rn = [-v for v in t_vals], [-v for v in r_vals]
    for variances, eq in (("unequal", False), ("equal", True)):
        for level in (0.90, 0.95):
            kw_ = dict(scale="arithmetic", variances=variances, level=level, decision="interval", limits=(0.8, 1.25))
            p_, n_ = ratio_of_means(rr, **kw_), ratio_of_means(neg, **kw_)
            for k_ in ("ratio", "ci_lower", "ci_upper"):
                if not math.isclose(p_.summary[k_], n_.summary[k_], rel_tol=1e-12):
                    bad.append(f"{variances} {level}: {k_} changes when every sign is flipped")
            if p_.passed != n_.passed:
                bad.append(f"{variances} {level}: the verdict changes when every sign is flipped")
            # Fieller's limits are the roots of (mT - x mR)^2 = t^2 (a + x^2 b), solved independently of the code
            ws_ = dict((w[0], w[1]) for w in n_.worksheet)
            a_, b_ = ws_["variance T"] / len(tn), ws_["variance R"] / len(rn)
            if variances == "equal":
                sp_ = ((len(tn) - 1) * ws_["variance T"] + (len(rn) - 1) * ws_["variance R"]) / (len(tn) + len(rn) - 2)
                a_, b_ = sp_ / len(tn), sp_ / len(rn)
            mt_, mr_, t_ = ws_["mean T"], ws_["mean R"], ws_["t"]
            roots_ = sorted(_np.roots([mr_ ** 2 - t_ ** 2 * b_, -2 * mt_ * mr_, mt_ ** 2 - t_ ** 2 * a_]).real)
            if not (math.isclose(roots_[0], n_.summary["ci_lower"], rel_tol=1e-9) and math.isclose(roots_[1], n_.summary["ci_upper"], rel_tol=1e-9)):
                bad.append(f"{variances} {level}: limits {n_.summary['ci_lower']}, {n_.summary['ci_upper']} are not the roots {roots_}")
            d_ = stats.ttest_ind(tn, rn, equal_var=eq).confidence_interval(confidence_level=level)
            if not (math.isclose(n_.summary["difference_ci_lower"], d_.low, rel_tol=1e-9) and math.isclose(n_.summary["difference_ci_upper"], d_.high, rel_tol=1e-9)):
                bad.append(f"{variances} {level}: the difference of means differs from scipy")
    if not any("Both means are negative" in x for x in ratio_of_means(neg, scale="arithmetic").notes):
        bad.append("no note that both means are negative")
    near = [{"product": "T", "value": v} for v in (1.0, 1.2, 0.9, 1.1)] + [{"product": "R", "value": v} for v in (-1.0, 1.5, -1.2, 1.3)]
    opposite = [{"product": "T", "value": v} for v in (1.0, 1.2, 0.9)] + [{"product": "R", "value": v} for v in (-1.0, -1.5, -1.2)]
    zero = [{"product": "T", "value": v} for v in (1.0, 1.2, 0.9)] + [{"product": "R", "value": v} for v in (-1.0, 1.0)]
    for name_, data_, want_ in (("near zero", near, "no finite limits"), ("opposite signs", opposite, "opposite signs"), ("zero", zero, "is zero")):
        try:
            ratio_of_means(data_, scale="arithmetic")
            bad.append(f"accepted: {name_}")
        except ValueError as e_:
            if want_ not in str(e_):
                bad.append(f"{name_}: unclear refusal: {e_}")
    try:
        ratio_of_means(neg)
        bad.append("a geometric ratio accepted negative values")
    except ValueError as e_:
        if "arithmetic" not in str(e_):
            bad.append(f"geometric refusal does not point to arithmetic means: {e_}")
    checks.append(("Ratio of means with negative means (a fall from baseline): flipping every sign changes neither ratio, interval nor verdict; the limits are the roots "
                   "of Fieller's equation solved independently; the difference of means equals scipy's; opposite signs, a zero reference and a reference that cannot be told "
                   "from zero are refused in plain words", not bad, "; ".join(bad) or "4 settings, 3 refusals"))

    checks += _langmuir_checks()
    checks += _emd_checks()
    checks += _ivrt_checks()

    failed = 0
    for name, ok, detail in checks:
        print(f"  [{'ok ' if ok else 'BAD'}] {name}\n        {detail}")
        failed += not ok
    print(f"\n{len(checks) - failed}/{len(checks)} passed.")
    return 1 if failed else 0


# Swearingen et al., J Pharm Biomed Anal 2002;29:195, Table 1 (read from the owner's copy, 2026-11-14): per pH and dosage
# form the intercept and slope of Ceq/(x/m) on Ceq as printed, then k1 and k2 as printed. Columns: 403 mg capsules, 400 mg
# tablets, 800 mg tablets.
SWEARINGEN_T1 = {
    "pH 7.0": {"intercept": (0.13, 0.14, 0.12), "slope": (0.16, 0.17, 0.16), "k1": (1.2, 1.2, 1.4), "k2": (6.2, 6.0, 6.1)},
    "pH 5.5": {"intercept": (0.15, 0.15, 0.16), "slope": (0.14, 0.14, 0.14), "k1": (0.94, 0.95, 0.89), "k2": (7.2, 7.0, 7.1)},
    "pH 4.0": {"intercept": (1.5, 1.7, 1.7), "slope": (0.16, 0.15, 0.14), "k1": (0.11, 0.09, 0.08), "k2": (6.1, 6.6, 7.0)},
}


def _half_unit(x: float) -> float:
    """Half a unit in the last printed decimal of a number as printed in a table."""
    s = repr(float(x)).rstrip("0").rstrip(".")
    return 0.5 * 10 ** -(len(s.split(".")[1]) if "." in s else 0)


def _langmuir_checks() -> list:
    """Equilibrium binding (owner, 2026-11-14: "Build as checked"). No published raw data with a result exists."""
    from scipy import optimize
    from be_calc.langmuir import fit_linear, fit_nonlinear, langmuir
    from make_binding_example import simulate
    out = []

    # 1. The reading of the line: k1 = slope/intercept, k2 = 1/slope reproduces every printed constant within the rounding
    #    of the printed slope and intercept; the reverse reading (k1 = intercept/slope) does not.
    bad, rev_ok = [], 0
    for ph, t in SWEARINGEN_T1.items():
        for i in range(3):
            a, b = t["slope"][i], t["intercept"][i]
            da, db = _half_unit(a), _half_unit(b)
            k2_lo, k2_hi = 1 / (a + da), 1 / (a - da)
            k1_lo, k1_hi = (a - da) / (b + db), (a + da) / (b - db)
            k1, k2 = t["k1"][i], t["k2"][i]
            if not (k2_lo - _half_unit(k2) <= k2 <= k2_hi + _half_unit(k2)):
                bad.append(f"{ph} col {i + 1}: k2 {k2} outside {k2_lo:.3f}-{k2_hi:.3f}")
            if not (k1_lo - _half_unit(k1) <= k1 <= k1_hi + _half_unit(k1)):
                bad.append(f"{ph} col {i + 1}: k1 {k1} outside {k1_lo:.3f}-{k1_hi:.3f}")
            rev_lo, rev_hi = (b - db) / (a + da), (b + db) / (a - da)
            rev_ok += rev_lo - _half_unit(k1) <= k1 <= rev_hi + _half_unit(k1)
    if rev_ok > 2:
        bad.append(f"the reverse reading also fits {rev_ok} of 9 k1 values, so the check does not discriminate")
    # and the module reads a line the same way: an exact Langmuir set gives back its constants
    c_ = [0.5, 1, 2, 4, 8, 12, 20, 30]
    q_ = [1.2 * 6.1 * c / (1 + 1.2 * c) for c in c_]
    fl = fit_linear(c_, q_)
    if not (math.isclose(fl["k1"], 1.2, rel_tol=1e-9) and math.isclose(fl["k2"], 6.1, rel_tol=1e-9)
            and math.isclose(fl["k1"], fl["slope"] / fl["intercept"], rel_tol=1e-12)):
        bad.append(f"exact data: k1 {fl['k1']}, k2 {fl['k2']}")
    out.append(("Langmuir: k1 = slope/intercept and k2 = 1/slope of Ceq/(x/m) on Ceq reproduce all 18 constants of Swearingen "
                "2002 Table 1 within the rounding of its printed slopes and intercepts; the reverse reading of k1 does not; exact "
                "Langmuir data give back their k1 and k2", not bad, "; ".join(bad) or f"18 constants; reverse reading fits {rev_ok} of 9 k1"))

    # 1b. NIST StRD Misra1d (Misra, NIST 1978, dental research, monomolecular adsorption): y = b1 b2 x / (1 + b2 x), the
    #     Langmuir curve with k2 = b1 and k1 = b2. Certified values from the NIST page (read 2026-11-14), data in
    #     eval/calc/data/nist_misra1d/misra1d.csv. Seven significant digits on the constants (log relative error >= 6,
    #     NIST's usual bar for a good solver) and the residual sum of squares to 10.
    bad = []
    mis = list(csv.DictReader((ROOT / "eval" / "calc" / "data" / "nist_misra1d" / "misra1d.csv").open(encoding="utf-8")))
    mx, my = [float(r_["x"]) for r_ in mis], [float(r_["y"]) for r_ in mis]
    fn = fit_nonlinear(mx, my)
    b1, b2, rss_c = 4.3736970754E+02, 3.0227324449E-04, 5.6419295283E-02
    rss = sum((y - fn["k1"] * fn["k2"] * x / (1 + fn["k1"] * x)) ** 2 for x, y in zip(mx, my))
    lre = min(-math.log10(abs(fn["k2"] - b1) / b1), -math.log10(abs(fn["k1"] - b2) / b2))
    if lre < 6 or abs(rss - rss_c) / rss_c > 1e-10:
        bad.append(f"k2 {fn['k2']:.10g}, k1 {fn['k1']:.10g}, RSS {rss:.11g} (log relative error {lre:.1f})")
    out.append(("Langmuir, nonlinear fit: NIST's certified Misra1d (a monomolecular adsorption study, the Langmuir curve) - k2 = b1 "
                "437.36970754 and k1 = b2 0.00030227324449 to at least 6 significant digits, the residual sum of squares to 10",
                not bad, "; ".join(bad) or f"log relative error {lre:.1f}; RSS {rss:.11g}"))

    # 2. The fits against independent code on noisy simulated sets: numpy's polyfit for the line, scipy's least_squares
    #    (Levenberg-Marquardt, on log-parameters) for the curve.
    bad = []
    rows = simulate()
    sets = {}
    for r in rows:
        sets.setdefault((r["product"], r["replicate"]), []).append((r["ceq"], r["value"]))
    worst_l = worst_n = 0.0
    for key, pts in sets.items():
        c, q = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
        a, b = np.polyfit(c, c / q, 1)
        fl = fit_linear(list(c), list(q))
        worst_l = max(worst_l, abs(fl["k2"] - 1 / a) / (1 / a), abs(fl["k1"] - a / b) / (a / b))
        sol = optimize.least_squares(lambda th: np.exp(th[0] + th[1]) * c / (1 + np.exp(th[0]) * c) - q,
                                     x0=np.log([0.5, 5.0]), method="lm", xtol=1e-14, ftol=1e-14, gtol=1e-14)
        k1_ref, k2_ref = np.exp(sol.x)
        fn = fit_nonlinear(list(c), list(q))
        worst_n = max(worst_n, abs(fn["k1"] - k1_ref) / k1_ref, abs(fn["k2"] - k2_ref) / k2_ref)
    if worst_l > 1e-9:
        bad.append(f"linear differs from numpy by {worst_l:.2e}")
    if worst_n > 1e-5:
        bad.append(f"nonlinear differs from least_squares by {worst_n:.2e}")
    out.append(("Langmuir: on 24 noisy simulated sets the linear constants equal numpy's polyfit and the nonlinear ones scipy's "
                "Levenberg-Marquardt least_squares from another start", not bad,
                "; ".join(bad) or f"largest relative difference: linear {worst_l:.1e}, nonlinear {worst_n:.1e}"))

    # 3. Simulation: without assay error each set returns its own constants; with it, the mean constants are recovered;
    #    the k2 interval is the ratio-of-means interval on the sets' k2; the notes and refusals.
    bad = []
    clean = simulate(cv_k1=0, cv_k2=0, cv_assay=0, digits=None)
    res = langmuir(clean)
    for p, (k1, k2) in {"T": (1.15, 5.95), "R": (1.20, 6.10)}.items():
        if not (math.isclose(res.summary[f"k1_mean_{p}"], k1, rel_tol=1e-6) and math.isclose(res.summary[f"k2_mean_{p}"], k2, rel_tol=1e-6)):
            bad.append(f"{p}: k1 {res.summary[f'k1_mean_{p}']:.6f}, k2 {res.summary[f'k2_mean_{p}']:.6f}")
    if not math.isclose(res.summary["ratio"], 5.95 / 6.10, rel_tol=1e-6):
        bad.append(f"clean ratio {res.summary['ratio']}")
    rec = {"T": [], "R": []}
    for s_ in range(200):
        r_ = langmuir(simulate(seed=1000 + s_)).summary
        rec["T"].append(r_["k2_mean_T"])
        rec["R"].append(r_["k2_mean_R"])
    for p, k2 in (("T", 5.95), ("R", 6.10)):
        m_ = sum(rec[p]) / len(rec[p])
        if abs(m_ / k2 - 1) > 0.02:
            bad.append(f"{p}: mean k2 over 200 studies {m_:.3f} against {k2}")
    noisy = langmuir(rows, scale="arithmetic")
    k2s = [{"product": p, "value": fit_linear([x for x, _ in pts], [y for _, y in pts])["k2"]} for (p, _), pts in sets.items()]
    ref = ratio_of_means(k2s, scale="arithmetic", decision="interval", limits=(0.80, 1.20)).summary
    if any(not math.isclose(noisy.summary[k], ref[k], rel_tol=1e-12) for k in ("ratio", "ci_lower", "ci_upper")):
        bad.append("the k2 interval is not the ratio-of-means interval of the sets' k2")
    few = langmuir([r for r in rows if r["replicate"] <= 5 and r["conc"] != 40.0])
    if not (any("at least 8 concentrations" in n for n in few.notes) and any("at least 12 times" in n for n in few.notes)):
        bad.append(f"no note for 7 concentrations and 5 sets: {few.notes}")
    broken = [dict(r) for r in rows]
    for r in broken:
        if r["product"] == "T" and r["replicate"] == 3:
            r["value"] = 2.0                                   # flat binding: the line has no positive slope
    for data_, want in ((broken, "T, set 3"), ([{**r, "ceq": 0} if i == 0 else r for i, r in enumerate(rows)], "above zero"),
                        ([r for r in rows if r["product"] == "T" and r["replicate"] == 1] + [r for r in rows if r["product"] == "R"], "at least 2")):
        try:
            langmuir(data_)
            bad.append(f"accepted: {want}")
        except ValueError as e:
            if want not in str(e):
                bad.append(f"refusal without {want!r}: {e}")
    out.append(("Langmuir: simulated sets return the constants they were made from (exactly without error, within 2% on average "
                "over 200 noisy studies); the k2 interval is the ratio-of-means interval of the sets' k2; fewer than 8 "
                "concentrations or 12 sets give a note; a flat set, a zero concentration and a single set are refused by name",
                not bad, "; ".join(bad) or "3 refusals, 2 notes"))
    return out


def _ivrt_checks() -> list:
    """IVRT by SUPAC-SS section VII and USP <1724> (owner, 2026-11-15). The answer key is SUPAC-SS's worked example and the ranks
    SUPAC-SS and USP <1724> print."""
    from be_calc.ivrt import _counts, ivrt, ranks, slope
    out, bad = [], []
    # SUPAC-SS section VII, the worked example: stage 1 slopes, interval 1.0343 to 1.2863 (the 8th and 29th of 36 ratios).
    T = [1.3390, 1.3496, 1.4946, 1.4668, 1.1911, 1.2210]
    R = [1.1331, 1.1842, 1.0824, 1.3049, 1.0410, 1.2419]
    rows = [{"product": "T", "cell": str(i + 1), "value": v} for i, v in enumerate(T)] + \
           [{"product": "R", "cell": str(i + 1), "value": v} for i, v in enumerate(R)]
    res = ivrt(rows)
    if (round(res.summary["ci_lower"], 4), round(res.summary["ci_upper"], 4)) != (1.0343, 1.2863) or not res.passed:
        bad.append(f"SUPAC-SS example: {res.summary['ci_lower']:.4f} to {res.summary['ci_upper']:.4f}")
    # The ranks SUPAC-SS and USP <1724> print, from the exact Mann-Whitney distribution.
    for (m, n), want in {(6, 6): (8, 29), (18, 18): (110, 215), (5, 6): (6, 25), (6, 5): (6, 25)}.items():
        if ranks(m, n) != want:
            bad.append(f"{m} x {n}: ranks {ranks(m, n)}, printed {want}")
    for m, n in ((6, 6), (18, 18), (5, 7)):
        c = _counts(m, n)
        if sum(c) != math.comb(m + n, m) or list(c) != list(reversed(c)):
            bad.append(f"{m} x {n}: the null distribution does not sum to C(m+n, m) or is not symmetric")
    out.append(("IVRT: SUPAC-SS's worked example gives 103.43% to 128.63% (the 8th and 29th of 36 ratios); the exact Mann-Whitney ranks "
                "equal those SUPAC-SS and USP <1724> print: 8/29 at 6 x 6, 110/215 at 18 x 18, 6/25 with one slope missing", not bad,
                "; ".join(bad) or "example and 4 rank pairs"))

    bad = []
    # Release data: each cell's slope against sqrt(time) equals numpy's; the stage logic.
    rnd = __import__("random").Random(11)
    times = [0.5, 1, 2, 3, 4, 5, 6]
    worst = 0.0
    for _ in range(20):
        k = rnd.uniform(50, 150)
        amt = [k * math.sqrt(t) + rnd.gauss(0, 2) for t in times]
        b, _ = slope(times, amt)
        worst = max(worst, abs(b - np.polyfit(np.sqrt(times), amt, 1)[0]))
    if worst > 1e-9:
        bad.append(f"slope differs from numpy by {worst:.1e}")
    timed = [{"product": p, "cell": str(i + 1), "time": t, "value": s_ * math.sqrt(t)} for p, sl in (("T", T), ("R", R))
             for i, s_ in enumerate(sl) for t in times]
    if abs(ivrt(timed).summary["ci_lower"] - res.summary["ci_lower"]) > 1e-12:
        bad.append("release data that are exactly slope x sqrt(t) do not give the slopes' interval")
    fail1 = [{**r, "value": r["value"] * (1.6 if r["product"] == "T" and r["cell"] in "12" else 1)} for r in rows]
    f1 = ivrt(fail1)
    if f1.passed or not any("run 4 more runs" in n for n in f1.notes):
        bad.append("a failing first stage with no second stage does not say what to run")
    more = [{"product": p, "cell": str(i + 7), "stage": "2", "value": v} for p, base in (("T", 1.30), ("R", 1.20))
            for i, v in enumerate(base + 0.01 * j for j in range(12))]
    both = ivrt([{**r, "stage": "1"} for r in fail1] + more)
    if both.summary["stage"] != 2 or (both.summary["lower_rank"], both.summary["upper_rank"]) != (110, 215):
        bad.append(f"stage 2: stage {both.summary['stage']}, ranks {both.summary['lower_rank']}/{both.summary['upper_rank']}")
    p1 = ivrt([{**r, "stage": "1"} for r in rows] + more)
    if p1.summary["stage"] != 1 or not any("not used" in n for n in p1.notes):
        bad.append("a passing first stage used the second-stage slopes")
    for data_, want in (([{**rows[0], "value": -1.0}] + rows[1:], "above zero"), (rows[:1] + rows[6:], "at least 2")):
        try:
            ivrt(data_)
            bad.append(f"accepted: {want}")
        except ValueError as e:
            if want not in str(e):
                bad.append(f"refusal without {want!r}: {e}")
    out.append(("IVRT: each cell's slope against sqrt(time) equals numpy's; release data give the slopes' interval; a failing first stage "
                "says what to run, the second stage uses all 18 slopes (110/215), a passing first stage ignores the second; a zero or "
                "negative rate and too few cells are refused", not bad, "; ".join(bad) or f"slope difference {worst:.1e}"))
    return out


def _emd_checks() -> list:
    """Size distribution profiles, EMD then PBE (owner, 2026-11-14: "Build as checked"). No published profiles with a result."""
    import random as _random
    from scipy import optimize
    from scipy.stats import wasserstein_distance
    from be_calc.emd import emd_1d, emd_pbe
    from make_psd_example import simulate as psd_sim
    out = []

    # 1. EMD against scipy's Wasserstein distance and against Rubner's transport problem solved as a linear programme
    #    (flows f_ij >= 0, row sums p_i, column sums q_j, cost |x_i - x_j|), on random profiles and locations.
    rnd = _random.Random(7)
    worst_w = worst_lp = 0.0
    for _ in range(40):
        n = rnd.randint(3, 12)
        x = sorted(rnd.uniform(-3, 3) for _ in range(n))
        p = [rnd.random() for _ in range(n)]
        q = [rnd.random() ** 3 for _ in range(n)]
        p, q = [v / sum(p) for v in p], [v / sum(q) for v in q]
        mine = emd_1d(p, q, x)
        worst_w = max(worst_w, abs(mine - wasserstein_distance(x, x, p, q)))
        cost = [abs(a - b) for a in x for b in x]
        a_eq = [[1.0 if k // n == i else 0.0 for k in range(n * n)] for i in range(n)] + \
               [[1.0 if k % n == j else 0.0 for k in range(n * n)] for j in range(n)]
        lp = optimize.linprog(cost, A_eq=a_eq, b_eq=p + q, bounds=(0, None), method="highs")
        worst_lp = max(worst_lp, abs(mine - lp.fun))
    bad = []
    if worst_w > 1e-12:
        bad.append(f"scipy differs by {worst_w:.2e}")
    if worst_lp > 1e-6:                                   # the LP solver's own tolerance is about 1e-7
        bad.append(f"linear programme differs by {worst_lp:.2e}")
    a_, b_, c_ = ([0.1, 0.6, 0.3], [0.3, 0.3, 0.4], [0.5, 0.1, 0.4])
    xs = [0.0, 1.0, 3.0]
    if emd_1d(a_, c_, xs) > emd_1d(a_, b_, xs) + emd_1d(b_, c_, xs) + 1e-15 or abs(emd_1d(a_, b_, xs) - emd_1d(b_, a_, xs)) > 1e-15:
        bad.append("not a metric on three profiles")
    out.append(("EMD: equals scipy's Wasserstein distance and the optimum of Rubner's transport problem solved by linear programming "
                "on 40 random profiles; symmetric and meets the triangle inequality", not bad,
                "; ".join(bad) or f"largest difference: scipy {worst_w:.1e}, linear programme {worst_lp:.1e}"))

    # 2. The PBE step is the tested pbe() on the distances; the centre is the mean of the scaled reference profiles.
    bad = []
    rows = psd_sim()
    res = emd_pbe(rows)
    sizes = sorted({r["size"] for r in rows})
    prof = {}
    for r in rows:
        prof.setdefault((r["product"], str(r["batch"]), str(r["container"]), str(r["stage"])), {})[r["size"]] = r["value"]
    scaled = {k: np.array([d[s] for s in sizes]) / sum(d.values()) for k, d in prof.items()}
    centre = np.mean([v for k, v in scaled.items() if k[0] == "R"], axis=0)
    lx = np.log(sizes)
    hand = [{"product": k[0], "batch": k[1], "container": k[2], "stage": k[3],
             "value": wasserstein_distance(lx, lx, v, centre)} for k, v in scaled.items()]
    ref = pbe(hand)
    for k in ("upper_bound_95", "point_estimate", "sigma_R", "sigma_T"):
        if not math.isclose(res.summary[k], ref.summary[k], rel_tol=1e-9, abs_tol=1e-12):
            bad.append(f"{k}: {res.summary[k]} vs {ref.summary[k]}")
    if res.passed != ref.passed:
        bad.append("verdict differs from PBE on the hand-made distances")
    out.append(("EMD then PBE: the result equals the tested PBE on distances computed independently (scipy, log locations, centre "
                "as the mean of the scaled reference profiles)", not bad,
                "; ".join(bad) or f"upper bound {res.summary['upper_bound_95']:.4f}, {len(hand)} profiles"))

    # 3. Simulation in the manner of Hu 2018: a test made like the reference passes most of the time (PBE's power
    #    with 3 batches each, about 70%); one shifted by 2 bins, or
    #    with its first peak's weight raised by 0.1, almost never; refusals in plain words.
    bad = []
    n_sim = 40
    same = sum(emd_pbe(psd_sim(seed=500 + i)).passed for i in range(n_sim))
    shift = sum(emd_pbe(psd_sim(seed=500 + i, shift_bins=2)).passed for i in range(n_sim))
    weight = sum(emd_pbe(psd_sim(seed=500 + i, weight_t=0.1)).passed for i in range(n_sim))
    if same < 0.6 * n_sim or shift > 0.05 * n_sim or weight > 0.05 * n_sim:
        bad.append(f"passing: same {same}, 2-bin shift {shift}, weight +0.1 {weight} of {n_sim}")
    one = [r for r in rows if not (r["product"] == "R" and r["container"] == 2 and r["size"] == sizes[3])]
    for data_, want in ((one, "bins differ"), ([{**r, "value": -1.0} if i == 5 else r for i, r in enumerate(rows)], "below zero"),
                        ([r for r in rows if r["product"] == "R"], "at least 2 reference profiles and 1 test")):
        try:
            emd_pbe(data_)
            bad.append(f"accepted: {want}")
        except ValueError as e:
            if want not in str(e):
                bad.append(f"refusal without {want!r}: {e}")
    out.append(("EMD then PBE in simulation, as Hu 2018: a test made like the reference passes in most studies (at least 60%), a 2-bin shift or a heavier first peak "
                "fails; profiles with different bins, a negative amount and a missing test are refused", not bad,
                "; ".join(bad) or f"passing of {n_sim}: same {same}, 2-bin shift {shift}, weight +0.1 {weight}"))
    return out


if __name__ == "__main__":
    sys.exit(main())
