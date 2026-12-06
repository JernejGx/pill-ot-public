"""
rsabe.py — FDA's reference-scaled average BE: highly variable drugs (RSABE) and narrow
therapeutic index drugs (NTI), as FDA's statistics guidance gives them (Appendix G and F,
with SAS code; the same code is in the progesterone 019781 and warfarin 009218 PSGs).

Per subject, from the log values:
    I = mean(T values) - mean(R values)     (subjects with every period of their sequence)
    D = R1 - R2                             (subjects with both R values; NTI also T1 - T2)
Each is fitted with sequence only (SAS: model ilat = seq; model dlat = seq):
    I: estimate = mean of the sequence means, its SE and 90% CI (df = n - m)
    D: s2_WR = residual mean square / 2, dfd = n - m
Then Howe's approximation for the 95% upper bound of (mu_T - mu_R)^2 - theta s2_WR:
    x = est^2 - SE^2,  boundx = max(|lower|, |upper|)^2
    y = -theta s2_WR,  boundy = y dfd / chi2(0.95, dfd)
    critbound = (x + y) + sqrt((boundx - x)^2 + (boundy - y)^2)

RSABE (HVD): theta = (ln 1.25 / 0.25)^2. If s_WR >= 0.294: BE when critbound <= 0 and the
point estimate is within 0.80-1.25; if s_WR < 0.294: unscaled ABE (FDA's mixed model).
NTI: theta = (ln 1.11111 / 0.1)^2, and also unscaled ABE within 80-125% and the upper limit
of the 90% CI of s_WT/s_WR <= 2.5 (F distribution, nu1 = df of s_WT, nu2 = df of s_WR).

Answer keys (`eval/eval_be_calc_v1_0.py`): Phoenix/WinNonlin with FDA's code on EMA dataset I
(forum.bebac.at entry 8245) and the BEBAC reference table (entry 22547); the s_WT/s_WR
interval from replicateBE and the Phoenix template (entry 17757).
"""
from __future__ import annotations

import math

from scipy import stats

from .abe import _clean
from .mixed import _period_key, mixed_abe, sequences
from .report import Result, geometric_means

HVD = {"bel": 1.25, "sw0": 0.25, "cutoff": 0.294}
NTI = {"bel": 1.11111, "sw0": 0.10, "ratio_limit": 2.5}

REFERENCES = [
    "FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026), Appendix G "
    "(highly variable drugs) and Appendix F (narrow therapeutic index drugs), with SAS code; the same "
    "code in the progesterone (019781) and warfarin (009218) PSGs. Upper bound by Howe's Approximation I "
    "(Howe, J Am Stat Assoc 1974;69:789).",
    "Answer keys: Phoenix/WinNonlin with FDA's code on EMA dataset I (forum.bebac.at entry 8245) and "
    "the BEBAC reference table (entry 22547); s_WT/s_WR interval: replicateBE and the Phoenix template "
    "(entry 17757).",
]
FORMULAS = [
    ("per subject", "I = mean(T) - mean(R) (subjects with every period of their sequence);  D = R1 - R2"),
    ("I model", "I = sequence + error;  est = mean of sequence means, SE = sqrt(MSE_I sum(1/n_i)) / m, df = n - m"),
    ("s2_WR", "s2_WR = MSE_D / 2 from D = sequence + error,  dfd = n_D - m"),
    ("x, boundx", "x = est^2 - SE^2;  boundx = max(|est - t SE|, |est + t SE|)^2,  t = t(0.95, df)"),
    ("y, boundy", "y = -theta s2_WR;  boundy = y dfd / chi2(0.95, dfd)"),
    ("critbound", "(x + y) + sqrt((boundx - x)^2 + (boundy - y)^2)   (95% upper bound, Howe)"),
    ("theta", "HVD: (ln 1.25 / 0.25)^2;  NTI: (ln 1.11111 / 0.10)^2"),
    ("s_WT / s_WR (NTI)", "90% CI: (s_WT/s_WR) / sqrt(F(0.95; nu1, nu2)), (s_WT/s_WR) / sqrt(F(0.05; nu1, nu2))"),
]
SAS = """
/* FDA's code (statistics guidance, Appendix G; fully replicate TRTR/RTRT shown) */
data scavbe; merge test1 test2 ref1 ref2; by seq subj;
  ilat = 0.5*(lat1t+lat2t-lat1r-lat2r); dlat = lat1r-lat2r; run;
proc mixed data=scavbe; class seq; model ilat=seq/ddfm=satterth;
  estimate 'average' intercept 1 seq 0.5 0.5 / e cl alpha=0.1; ods output Estimates=iout2; run;
proc mixed data=scavbe; class seq; model dlat=seq/ddfm=satterth;
  estimate 'average' intercept 1 seq 0.5 0.5 / e cl alpha=0.1;
  ods output CovParms=dout1 Estimates=dout2; run;
/* pointest=exp(estimate); x=estimate**2-stderr**2; boundx=(max(abs(lower),abs(upper)))**2;
   s2wr=estimate/2 (residual, DOUT1); dfd=df (DOUT2);
   theta=((log(1.25))/0.25)**2;   NTI: theta=((log(1.11111))/0.1)**2;
   y=-theta*s2wr; boundy=y*dfd/cinv(0.95,dfd);
   critbound=(x+y)+sqrt(((boundx-x)**2)+((boundy-y)**2)); */
"""


def _per_subject(data, seqs):
    by = {}
    for s, p, t, v in sorted(data, key=lambda d: (d[0], _period_key(d[1]))):
        by.setdefault(s, {"T": [], "R": []})[t].append(v)
    need = {}
    for s, d in by.items():
        k = seqs[s]
        need[k] = (max(need.get(k, (0, 0))[0], len(d["T"])), max(need.get(k, (0, 0))[1], len(d["R"])))
    return by, need


def _seq_fit(groups, alpha=0.05):
    """groups: {sequence: [values]} -> mean of sequence means, SE, MSE, df, CI (sequence-only model)."""
    groups = {k: v for k, v in groups.items() if v}
    n, m = sum(len(v) for v in groups.values()), len(groups)
    df = n - m
    if df <= 0:
        raise ValueError("too few subjects with complete data for this analysis")
    means = {k: sum(v) / len(v) for k, v in groups.items()}
    mse = sum((x - means[k]) ** 2 for k, v in groups.items() for x in v) / df
    est = sum(means.values()) / m
    se = math.sqrt(mse * sum(1 / len(v) for v in groups.values())) / m
    tq = stats.t.ppf(1 - alpha, df)
    return {"est": est, "se": se, "mse": mse, "df": df, "n": n, "m": m, "lower": est - tq * se,
            "upper": est + tq * se, "t": tq}


def _bound(i_fit, s2wr, dfd, bel, sw0):
    theta = (math.log(bel) / sw0) ** 2
    x = i_fit["est"] ** 2 - i_fit["se"] ** 2
    boundx = max(abs(i_fit["lower"]), abs(i_fit["upper"])) ** 2
    y = -theta * s2wr
    boundy = y * dfd / stats.chi2.ppf(0.95, dfd)
    return {"theta": theta, "x": x, "boundx": boundx, "y": y, "boundy": boundy,
            "critbound": (x + y) + math.sqrt((boundx - x) ** 2 + (boundy - y) ** 2)}


def _common(rows, log):
    data, used, excluded = _clean(rows, log)
    seqs, notes = sequences(rows, data)
    by, need = _per_subject(data, seqs)
    if not any(len(d["R"]) == 2 for d in by.values()):
        raise ValueError("no subject has the reference twice: reference scaling needs a replicate design")
    i_groups, d_groups, t_groups = {}, {}, {}
    for s, d in by.items():
        k = seqs[s]
        if d["T"] and d["R"] and (len(d["T"]), len(d["R"])) == need[k]:
            i_groups.setdefault(k, []).append(sum(d["T"]) / len(d["T"]) - sum(d["R"]) / len(d["R"]))
        if len(d["R"]) == 2:
            d_groups.setdefault(k, []).append(d["R"][0] - d["R"][1])
        if len(d["T"]) == 2:
            t_groups.setdefault(k, []).append(d["T"][0] - d["T"][1])
    if any(len(d["R"]) > 2 or len(d["T"]) > 2 for d in by.values()):
        raise ValueError("a subject has a formulation more than twice: FDA's method takes at most two of each")
    i_fit = _seq_fit(i_groups)
    d_fit = _seq_fit(d_groups)
    return data, used, excluded, seqs, notes, i_fit, d_fit, t_groups, sorted(need)


def _ws(i_fit, d_fit, b, s2wr):
    return [("subjects in I", i_fit["n"], "every period of their sequence present"),
            ("subjects in D", d_fit["n"], "both R values present"),
            ("I estimate", i_fit["est"], "mean of sequence means, log scale"),
            ("I SE", i_fit["se"], ""), ("I df", i_fit["df"], "n - m"),
            ("I lower 90%", i_fit["lower"], f"t = {i_fit['t']:.6f}"), ("I upper 90%", i_fit["upper"], ""),
            ("point estimate", math.exp(i_fit["est"]), "exp(I estimate)"),
            ("MSE of D", d_fit["mse"], ""), ("s2_WR", s2wr, "MSE / 2"), ("s_WR", math.sqrt(s2wr), ""),
            ("dfd", d_fit["df"], "n_D - m"), ("theta", b["theta"], ""),
            ("x", b["x"], "est^2 - SE^2"), ("boundx", b["boundx"], "max(|lower|, |upper|)^2"),
            ("y", b["y"], "-theta s2_WR"), ("boundy", b["boundy"], "y dfd / chi2(0.95, dfd)"),
            ("critbound", b["critbound"], "95% upper bound (Howe); must be <= 0")]


def rsabe(rows, *, log=True) -> Result:
    """FDA RSABE for highly variable drugs (partial TRR/RTR/RRT or full TRTR/RTRT replicate)."""
    data, used, excluded, seqs, notes, i_fit, d_fit, _, sq = _common(rows, log)
    s2wr = d_fit["mse"] / 2
    swr = math.sqrt(s2wr)
    b = _bound(i_fit, s2wr, d_fit["df"], HVD["bel"], HVD["sw0"])
    pe = math.exp(i_fit["est"])
    ws = _ws(i_fit, d_fit, b, s2wr)
    summary = {**geometric_means(data), "s_wr": swr, "cv_wr": math.sqrt(math.exp(s2wr) - 1), "point_estimate": pe,
               "critbound": b["critbound"], "scaled": swr >= HVD["cutoff"]}
    if swr >= HVD["cutoff"]:
        passed = b["critbound"] <= 0 and 0.80 <= pe <= 1.25
        crit = (f"s_WR {swr:.4f} >= 0.294, so reference-scaled: BE when the 95% upper bound <= 0 "
                f"(here {b['critbound']:.4g}) and the point estimate is within 0.8000-1.2500 (here {pe:.4f}).")
        method = "Reference-scaled average BE (RSABE), highly variable drug, FDA"
    else:
        un = mixed_abe(rows, log=log)
        passed = un.passed
        summary.update({"ci_lower": un.summary["ci_lower"], "ci_upper": un.summary["ci_upper"]})
        ws += [("unscaled " + n_, v, h) for n_, v, h in un.worksheet if n_ in ("df", "lower 90% CI", "upper 90% CI")]
        crit = (f"s_WR {swr:.4f} < 0.294, so unscaled ABE with FDA's mixed model: 90% CI "
                f"{100 * un.summary['ci_lower']:.2f}-{100 * un.summary['ci_upper']:.2f}% within 80.00-125.00%.")
        notes += un.notes
        method = "RSABE not applicable (s_WR < 0.294): unscaled ABE, FDA mixed model"
    if not ({"TRR", "RTR", "RRT"} >= set(sq) or set(sq) <= {"TRTR", "RTRT"}):
        notes.append(f"Sequences {', '.join(sq)}: FDA's code is written for TRR/RTR/RRT and TRTR/RTRT; "
                     "the same formulas are applied.")
    steps = ["Take the natural log of each value." if log else "Use the values as given (already logs).",
             "Per subject: I = mean of T values - mean of R values (subjects with every period of their "
             "sequence); D = R1 - R2 (subjects with both R values).",
             "Fit I = sequence: the estimate is the mean of the sequence means, with its SE and 90% CI.",
             "Fit D = sequence: s2_WR = residual mean square / 2, dfd = its degrees of freedom.",
             "If s_WR < 0.294, use unscaled ABE (FDA's mixed model) instead.",
             "Else: x, boundx, y, boundy and the 95% upper bound (Howe's approximation).",
             "BE when the bound is <= 0 and the point estimate is within 0.8000-1.2500."]
    return Result(method=method, passed=passed, summary=summary, worksheet=ws, notes=notes, criterion=crit,
                  references=REFERENCES,
                  settings={"log-transform": log, "theta": f"(ln 1.25 / 0.25)^2 = {b['theta']:.6f}",
                            "s_WR cut-off": 0.294, "point estimate limits": "0.8000-1.2500",
                            "sequences": ", ".join(sq)},
                  procedure=steps, formulas=FORMULAS,
                  data=[dict(u, sequence=seqs[u["subject"]]) for u in used], excluded=excluded,
                  reproduce={"SAS (FDA)": SAS}, module="pillot/be_calc/rsabe.py")


def nti(rows, *, log=True, alpha=0.1) -> Result:
    """FDA's reference-scaled ABE for NTI drugs (fully replicate TRTR/RTRT)."""
    data, used, excluded, seqs, notes, i_fit, d_fit, t_groups, sq = _common(rows, log)
    if not t_groups:
        raise ValueError("no subject has the test product twice: the NTI method needs a fully replicate design")
    t_fit = _seq_fit(t_groups)
    s2wr, s2wt = d_fit["mse"] / 2, t_fit["mse"] / 2
    b = _bound(i_fit, s2wr, d_fit["df"], NTI["bel"], NTI["sw0"])
    ratio = math.sqrt(s2wt / s2wr)
    nu1, nu2 = t_fit["df"], d_fit["df"]
    r_lo = ratio / math.sqrt(stats.f.ppf(1 - alpha / 2, nu1, nu2))
    r_hi = ratio / math.sqrt(stats.f.ppf(alpha / 2, nu1, nu2))
    un = mixed_abe(rows, log=log)
    pe = math.exp(i_fit["est"])
    a, b_, c = b["critbound"] <= 0, bool(un.passed), r_hi <= NTI["ratio_limit"]
    ws = _ws(i_fit, d_fit, b, s2wr) + [
        ("subjects in D_T", t_fit["n"], "both T values present"), ("s2_WT", s2wt, "MSE of T1 - T2, / 2"),
        ("s_WT / s_WR", ratio, f"nu1 = {nu1}, nu2 = {nu2}"),
        ("lower 90% of s_WT / s_WR", r_lo, "/ sqrt(F(0.95; nu1, nu2))"),
        ("upper 90% of s_WT / s_WR", r_hi, "/ sqrt(F(0.05; nu1, nu2)); must be <= 2.5"),
        ("unscaled lower 90% CI", un.summary["ci_lower"], "FDA mixed model"),
        ("unscaled upper 90% CI", un.summary["ci_upper"], "")]
    crit = (f"BE when (a) the 95% upper bound <= 0 (here {b['critbound']:.4g}: {'met' if a else 'not met'}), "
            f"(b) the unscaled 90% CI is within 80.00-125.00% (here {100 * un.summary['ci_lower']:.2f}-"
            f"{100 * un.summary['ci_upper']:.2f}%: {'met' if b_ else 'not met'}) and (c) the upper 90% limit "
            f"of s_WT/s_WR <= 2.500 (here {r_hi:.4f}: {'met' if c else 'not met'}).")
    steps = ["Take the natural log of each value." if log else "Use the values as given (already logs).",
             "Per subject: I = mean(T) - mean(R), D_R = R1 - R2, D_T = T1 - T2.",
             "Fit I = sequence (estimate, SE, 90% CI); fit D_R and D_T = sequence: s2_WR and s2_WT = MSE / 2.",
             "95% upper bound of (mu_T - mu_R)^2 - theta s2_WR with theta = (ln 1.11111 / 0.1)^2 (Howe).",
             "Unscaled ABE with FDA's mixed model: 90% CI within 80.00-125.00%.",
             "90% CI of s_WT / s_WR from the F distribution; upper limit <= 2.5.",
             "BE when all three conditions hold."]
    notes += [n for n in un.notes if n not in notes]
    return Result(method="Reference-scaled average BE for a narrow therapeutic index drug (NTI), FDA",
                  passed=a and b_ and c,
                  summary={**geometric_means(data), "s_wr": math.sqrt(s2wr), "s_wt": math.sqrt(s2wt), "point_estimate": pe,
                           "critbound": b["critbound"], "ratio": ratio, "ratio_upper": r_hi,
                           "ci_lower": un.summary["ci_lower"], "ci_upper": un.summary["ci_upper"]},
                  worksheet=ws, notes=notes, criterion=crit, references=REFERENCES,
                  settings={"log-transform": log, "theta": f"(ln 1.11111 / 0.10)^2 = {b['theta']:.6f}",
                            "s_WT/s_WR limit": 2.5, "unscaled limits": "80.00-125.00%", "sequences": ", ".join(sq)},
                  procedure=steps, formulas=FORMULAS,
                  data=[dict(u, sequence=seqs[u["subject"]]) for u in used], excluded=excluded,
                  reproduce={"SAS (FDA)": SAS}, module="pillot/be_calc/rsabe.py")
