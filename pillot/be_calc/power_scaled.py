"""
power_scaled.py — Plan: power and sample size for FDA's reference-scaled methods, by
simulation, as FDA sized them (Davit et al. 2012; Jiang et al. 2015, Eqs. 7-10).

    rsabe   highly variable drugs (Appendix G): partial TRR/RTR/RRT ("2x3x3") or full
            TRTR/RTRT ("2x2x4") replicate
    nti     narrow therapeutic index drugs (Appendix F): full TRTR/RTRT only

Each simulated study draws the statistics FDA's code computes, not the raw data: with the
per-subject contrasts I = mean(T) - mean(R), D_R = R1 - R2 and D_T = T1 - T2 (independent
under the model),

    estimate  ~ N(ln GMR, var_I * c),          c = sum(1 / n_k) / m^2   (m sequences)
    MSE_I     ~ var_I * chi2(df_I) / df_I
    s2_WR     ~ sigma2_WR * chi2(df_D) / df_D,  s2_WT likewise (NTI)
    var_I = sigma2_D + (sigma2_WT + sigma2_WR) / 2   (TRTR/RTRT)
          = sigma2_D + sigma2_WT + sigma2_WR / 2     (TRR/RTR/RRT)

and applies the decision of `rsabe.py` to them (Howe's bound, the point-estimate limits, the
s_WR cut-off 0.294; for NTI the unscaled 80-125% interval and the s_WT/s_WR limit 2.5).
When s_WR < 0.294 FDA uses its mixed model; here the unscaled interval is the one from I,
which is the same quantity for complete data. Every run states its seed and the Monte Carlo
standard error.

Checked, not tested (no published power table for these methods was found): agreement with
whole simulated datasets analysed by the tested `rsabe()` / `nti()`, and Jiang 2015's
statement that the s_WT/s_WR criterion passes about 80% at n = 10 when the variances are
equal (`eval/eval_be_calc_v1_0.py`).

One-off comparison, 2026-11-06 (whole datasets analysed by rsabe() / nti(), FDA's mixed model
included, against this simulation at 200,000 studies):
    RSABE CV 45% GMR 0.90 n 24 TRR/RTR/RRT   2,000 datasets 0.705   simulation 0.704   z +0.05
    RSABE CV 35% GMR 0.95 n 18 TRTR/RTRT     2,000 datasets 0.806   simulation 0.817   z -1.28
    RSABE CV 25% GMR 0.95 n 24 (unscaled)    2,000 datasets 0.866   simulation 0.861   z +0.63
    NTI   CV 10% GMR 0.95 n 24                 300 datasets 0.683   simulation 0.687   z -0.13
    NTI   CV 20% GMR 1.00 n 16                 300 datasets 0.893   simulation 0.883   z +0.57
The static suite repeats the first row (1,500 datasets); NTI's mixed model takes 1.8 s a
dataset, too slow for it.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

from .report import Result
from .rsabe import HVD, NTI

DESIGNS = {  # sequences, df of I and D as a function of n, var_I
    "2x2x4": (2, lambda n: n - 2, lambda sd2, wt2, wr2: sd2 + (wt2 + wr2) / 2),
    "2x3x3": (3, lambda n: n - 3, lambda sd2, wt2, wr2: sd2 + wt2 + wr2 / 2),
}
DESIGN_NAMES = {"2x2x4": "4-period full replicate (TRTR/RTRT)", "2x3x3": "3-period partial replicate (TRR/RTR/RRT)"}
NSIMS = 100_000
SEED = 20261106

REFERENCES = [
    "FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026), "
    "Appendix G (highly variable drugs) and Appendix F (NTI drugs).",
    "Simulation of the statistics as in Jiang et al., AAPS J 2015;17:891 (Eqs. 7-10) and Davit et al., "
    "AAPS J 2012;14:915.",
]


def _s2(cv):
    return math.log(1 + cv * cv)


def _simulate(method, cv_wr, gmr, n, cv_wt, sigma_d, design, nsims, seed, pe_limits=True):
    if design not in DESIGNS:
        raise ValueError(f"design must be one of {', '.join(DESIGNS)}")
    if method == "nti" and design != "2x2x4":
        raise ValueError("the NTI method needs a full replicate design (TRTR/RTRT)")
    m, dff, var_i_f = DESIGNS[design]
    if n % m:
        raise ValueError(f"n must be a multiple of {m} (equal sequences)")
    cv_wt = cv_wr if cv_wt is None else cv_wt
    wr2, wt2 = _s2(cv_wr), _s2(cv_wt)
    var_i = var_i_f(sigma_d ** 2, wt2, wr2)
    df = dff(n)
    c = (m / (n / m)) / m ** 2
    rng = np.random.default_rng(seed)
    est = rng.normal(math.log(gmr), math.sqrt(var_i * c), nsims)
    se = np.sqrt(var_i * rng.chisquare(df, nsims) / df * c)
    s2wr = wr2 * rng.chisquare(df, nsims) / df
    tq = stats.t.ppf(0.95, df)
    lo, hi = est - tq * se, est + tq * se
    unscaled = (lo >= math.log(0.80)) & (hi <= math.log(1.25))

    def bound(bel, sw0):
        theta = (math.log(bel) / sw0) ** 2
        x = est ** 2 - se ** 2
        boundx = np.maximum(np.abs(lo), np.abs(hi)) ** 2
        y = -theta * s2wr
        boundy = y * df / stats.chi2.ppf(0.95, df)
        return (x + y) + np.sqrt((boundx - x) ** 2 + (boundy - y) ** 2)

    if method == "rsabe":
        pe_ok = (est >= math.log(0.80)) & (est <= math.log(1.25)) if pe_limits else True
        scaled = (bound(HVD["bel"], HVD["sw0"]) <= 0) & pe_ok
        passed = np.where(np.sqrt(s2wr) >= HVD["cutoff"], scaled, unscaled)
        parts = {"scaled branch used": float(np.mean(np.sqrt(s2wr) >= HVD["cutoff"]))}
    else:
        s2wt = wt2 * rng.chisquare(df, nsims) / df
        a = bound(NTI["bel"], NTI["sw0"]) <= 0
        r_hi = np.sqrt(s2wt / s2wr) / math.sqrt(stats.f.ppf(0.05, df, df))
        c_ok = r_hi <= NTI["ratio_limit"]
        passed = a & unscaled & c_ok
        parts = {"scaled bound met": float(a.mean()), "unscaled 80-125% met": float(unscaled.mean()),
                 "s_WT/s_WR limit met": float(c_ok.mean())}
    p = float(passed.mean())
    return p, math.sqrt(p * (1 - p) / nsims), parts


def power_rsabe(cv_wr, gmr, n, *, cv_wt=None, sigma_d=0.0, design="2x3x3", nsims=NSIMS, seed=SEED,
                pe_limits=True) -> float:
    return _simulate("rsabe", cv_wr, gmr, n, cv_wt, sigma_d, design, nsims, seed, pe_limits)[0]


def power_nti(cv_wr, gmr, n, *, cv_wt=None, sigma_d=0.0, nsims=NSIMS, seed=SEED) -> float:
    return _simulate("nti", cv_wr, gmr, n, cv_wt, sigma_d, "2x2x4", nsims, seed)[0]


def sample_size_scaled(method: str, cv_wr: float, gmr: float = 0.90, *, target: float = 0.80,
                       cv_wt: float | None = None, sigma_d: float = 0.0, design: str | None = None,
                       dropout: float = 0.0, nsims: int = NSIMS, seed: int = SEED) -> Result:
    """Smallest total n (equal sequences) whose simulated power reaches the target."""
    method = method.lower()
    if method not in ("rsabe", "nti"):
        raise ValueError("method is 'rsabe' or 'nti'")
    design = design or ("2x3x3" if method == "rsabe" else "2x2x4")
    m = DESIGNS[design][0]
    n = max(4 * m // 2 * 2, 6 if m == 3 else 4)
    n += (-n) % m
    p, se, parts = _simulate(method, cv_wr, gmr, n, cv_wt, sigma_d, design, nsims, seed)
    while p < target:
        n += m
        if n > 2000:
            raise ValueError("no sample size up to 2,000 reaches the target power")
        p, se, parts = _simulate(method, cv_wr, gmr, n, cv_wt, sigma_d, design, nsims, seed)
    dosed = math.ceil(n / (1 - dropout)) if dropout else n
    dosed += (-dosed) % m
    cvt = cv_wr if cv_wt is None else cv_wt
    ws = [("sigma2_WR", _s2(cv_wr), "ln(1 + CV_WR^2)"), ("sigma2_WT", _s2(cvt), "ln(1 + CV_WT^2)"),
          ("sigma_D", sigma_d, "subject-by-formulation SD"), ("df of I and D", DESIGNS[design][1](n), ""),
          ("n (evaluable)", n, f"smallest multiple of {m} with simulated power >= {target:g}"),
          ("power at n", p, f"{nsims:,} simulated studies, seed {seed}"),
          ("Monte Carlo SE", se, "sqrt(p (1 - p) / simulations)")]
    ws += [(k, v, "share of simulated studies at n") for k, v in parts.items()]
    ws.append(("n dosed", dosed, f"n / (1 - {dropout:g}), rounded up to a multiple of {m}"))
    notes = ["Checked, not tested: no published power table for this method was found; see the module notes.",
             "Power is estimated by simulation; a rerun with the same seed gives the same number."]
    if method == "rsabe" and cv_wr < 0.30:
        notes.append("At CV_WR below about 30% (s_WR < 0.294) FDA's unscaled ABE applies; the plain ABE "
                     "sample size is the better plan.")
    name = ("RSABE (highly variable drug)" if method == "rsabe" else "NTI reference-scaled ABE")
    return Result(
        method=f"Sample size for {name}, {DESIGN_NAMES[design]}, by simulation",
        passed=None,
        summary={"n_evaluable": n, "power": p, "mc_se": se, "n_dosed": dosed, "cv_wr": cv_wr, "cv_wt": cvt,
                 "gmr": gmr, "target_power": target, "design": design},
        worksheet=ws, notes=notes,
        criterion=(f"{n} evaluable subjects give about {100 * p:.1f}% power (Monte Carlo SE {100 * se:.1f}%) "
                   f"at CV_WR {100 * cv_wr:g}% and GMR {gmr:g}."),
        references=REFERENCES,
        settings={"method": method, "design": design, "simulations": nsims, "seed": seed,
                  "target power": target, "dropout": dropout},
        procedure=["Convert the CVs to log-scale variances.",
                   "For a candidate n, draw the estimate, its standard error and s2_WR (and s2_WT) for each "
                   "simulated study from their normal and chi-squared distributions.",
                   "Apply FDA's decision to each simulated study; power is the share that passes.",
                   f"Increase n in steps of {m} until power reaches the target; add the dropout."],
        formulas=[("var_I", "sigma2_D + (sigma2_WT + sigma2_WR)/2 (TRTR/RTRT); sigma2_D + sigma2_WT + sigma2_WR/2 (TRR/RTR/RRT)"),
                  ("estimate", "N(ln GMR, var_I sum(1/n_k) / m^2)"),
                  ("s2_WR", "sigma2_WR chi2(df) / df,  df = n - m"),
                  ("decision", "as in rsabe.py: Howe's 95% upper bound <= 0, point estimate limits, cut-off 0.294; "
                               "NTI: also 80-125% and upper 90% limit of s_WT/s_WR <= 2.5")],
        module="pillot/be_calc/power_scaled.py")
