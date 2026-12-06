"""
bootf2.py — bootstrap 90% confidence interval of the expected f2, as EMA asks for it when the
f2 variability conditions are not met (Clinical pharmacology and PK Q&A 3.11).

What Q&A 3.11 fixes, and what this does:
  - time points: every protocol time point (zero excluded) up to and including the first where
    either product's mean is > 85% dissolved (strictly above). The rule is applied to the
    original data and again inside every bootstrap sample ("should be considered in the
    bootstrap dissolution samples"), as the two programs of EMA's answer key do (owner,
    2026-11-07; Noce 2020 Table 4 needs it). The report says how many samples used a different
    set of points. Other rules (`rule=`, as in `f2.points_used`) can be chosen; EMA is the
    default because Q&A 3.11 is the method;
  - resampling: whole unit profiles, with replacement, test and reference separately
    ("whole vectors"), at least 5,000 bootstrap samples, the number and the seed reported;
  - statistic: the expected f2 (Ma, Wang, Liu & Tsong 2000):
        f2_exp = 50 log10(100 / sqrt(1 + (1/P) sum_t [(R_t - T_t)^2 + (S2_R,t + S2_T,t) / n]))
    with S2 the unbiased variances and n the units per product (S2_R / n_R + S2_T / n_T when
    the numbers differ);
  - interval: the 5th and 95th percentiles of the bootstrap values, by any of the nine
    sample-quantile definitions of Hyndman & Fan (1996); all nine are reported, the decision
    uses type 7 (the R and numpy default) unless another is chosen;
  - similar when the lower limit is >= 50; results reported rounded to an integer.

The BCa interval (bias-corrected and accelerated; the method FDA applied to Delzicol, Stevens
2015) is reported beside it, with the acceleration from the jackknife over units (each
jackknife sample also re-applies the rule). The bias-corrected f2 of Shah et al. 1998
(variances subtracted instead of added; undefined when they exceed the squared differences)
is reported beside the expected f2.

Answer key named by EMA: Noce, Gwaza, Mangas-Sanjuan & Garcia-Arieta, Eur J Pharm Sci
2020;146:105259. `eval/eval_be_calc_v1_0.py` reproduces its Table 3 (f2, expected f2 and
bias-corrected f2 under three time-point rules, to 2 decimals), its Table 4 (lower 90% limits
on its dataset) and its Table 5 (Shah 1998's five batches, with Shah's own published
intervals) to bootstrap precision.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

from .f2 import RULES, points_used
from .report import Result

HF_TYPES = {1: "inverted_cdf", 2: "averaged_inverted_cdf", 3: "closest_observation",
            4: "interpolated_inverted_cdf", 5: "hazen", 6: "weibull", 7: "linear",
            8: "median_unbiased", 9: "normal_unbiased"}
B_MIN = 5000
# our rule -> bootf2's arguments
R_REG = {"EMA": 'regulation = "EMA"', "FDA": 'regulation = "FDA", both.TR.85 = TRUE',
         "FDA-either": 'regulation = "FDA"', "WHO": 'regulation = "WHO"', "all": 'regulation = "EMA"'}
SEED = 20261106

REFERENCES = [
    "EMA, Clinical pharmacology and pharmacokinetics: questions and answers, 3.11 (bootstrap 90% CI of the "
    "expected f2, percentile method, >= 5,000 samples, lower limit >= 50).",
    "EMA, Guideline on the Investigation of Bioequivalence (CPMP/EWP/QWP/1401/98 Rev. 1), Appendix I.",
    "Ma MC, Wang BBC, Liu JP, Tsong Y. Assessment of similarity between dissolution profiles. "
    "J Biopharm Stat 2000;10:229 (expected f2).",
    "Hyndman RJ, Fan Y. Sample quantiles in statistical packages. Am Stat 1996;50:361.",
    "Efron B, Tibshirani RJ. An Introduction to the Bootstrap (1993), ch. 14 (BCa).",
    "Answer key: Noce L, Gwaza L, Mangas-Sanjuan V, Garcia-Arieta A. Comparison of free software platforms for "
    "the calculation of the 90% confidence interval of f2 similarity factor by bootstrap analysis. Eur J Pharm "
    "Sci 2020;146:105259 (Tables 3-5); Shah VP et al., Pharm Res 1998;15:889.",
]
FORMULAS = [
    ("time points", "EMA: t > 0 up to and including the first t where the test or reference mean is > 85% "
                    "(other rules as in f2.py); applied to the original data and to every bootstrap sample"),
    ("bias-corrected f2", "50 log10(100 / sqrt(1 + (1/P) [sum_t (R_t - T_t)^2 - sum_t (S2_R,t + S2_T,t) / n]))  "
                          "(Shah 1998; undefined when the variance sum is larger)"),
    ("expected f2", "50 log10(100 / sqrt(1 + (1/P) sum_t [(R_t - T_t)^2 + S2_R,t / n_R + S2_T,t / n_T]))"),
    ("estimated f2", "50 log10(100 / sqrt(1 + (1/P) sum_t (R_t - T_t)^2))"),
    ("bootstrap", "resample n_T test and n_R reference unit profiles with replacement; B times"),
    ("percentile CI", "Q(0.05), Q(0.95) of the B values; Q of Hyndman & Fan type k"),
    ("BCa", "z0 = Phi^-1(share of values < original); a = sum(d^3) / (6 (sum d^2)^1.5), d = mean(jackknife) - jackknife_i; "
            "limits at Phi(z0 + (z0 + z) / (1 - a (z0 + z))), z = -/+ 1.645"),
    ("criterion", "similar when the lower 90% limit of the expected f2 is >= 50"),
]


def _arr(units: dict) -> np.ndarray:
    a = np.array([list(map(float, v)) for v in units.values()], dtype=float)
    if a.ndim != 2:
        raise ValueError("every unit needs a value at every time point")
    return a


def _points(times, mt, mr, rule="EMA"):
    return points_used(times, mt, mr, rule)


def _f2(T: np.ndarray, R: np.ndarray, expected: bool, mask: np.ndarray | None = None) -> np.ndarray:
    """T, R: (..., units, points). Returns f2 over the leading axes, over the points in `mask`
    (..., points) when given, else over all points."""
    d2 = (R.mean(-2) - T.mean(-2)) ** 2
    if expected:
        d2 = d2 + R.var(-2, ddof=1) / R.shape[-2] + T.var(-2, ddof=1) / T.shape[-2]
    if mask is None:
        return 50 * np.log10(100 / np.sqrt(1 + d2.mean(-1)))
    return 50 * np.log10(100 / np.sqrt(1 + (d2 * mask).sum(-1) / mask.sum(-1)))


def quantile(x, p: float, k: int) -> float:
    """Hyndman & Fan (1996) sample quantile of type k. Types 1, 2 and 4-9 are numpy's methods
    (checked against the paper's formulas). Type 3 is written out here: the paper (and SAS, R)
    take the nearest EVEN order statistic on a tie; numpy 1.24 takes the odd one, which differs
    whenever n p - 1/2 is a whole number (e.g. B = 5,010 at p = 0.05)."""
    if k != 3:
        return float(np.quantile(x, p, method=HF_TYPES[k]))
    xs = np.sort(np.asarray(x, dtype=float))
    n = len(xs)
    j = math.floor(n * p - 0.5)
    g = n * p - 0.5 - j
    gam = 0.0 if (g == 0 and j % 2 == 0) else 1.0
    lo, hi = xs[min(max(j, 1), n) - 1], xs[min(max(j + 1, 1), n) - 1]
    return float((1 - gam) * lo + gam * hi)


def _mask(times, mT: np.ndarray, mR: np.ndarray, rule: str) -> np.ndarray:
    """The points `f2.points_used` keeps, for many samples at once: mT, mR are (..., points)
    means; returns a boolean (..., points)."""
    which, strict, _ = RULES[rule]
    t = np.asarray(times, dtype=float)
    pos = np.broadcast_to(t > 0, mT.shape)
    if which == "all":
        return pos.copy()
    over = (mT > 85, mR > 85) if strict else (mT >= 85, mR >= 85)
    if which == "ref":
        hit = over[1] & pos
    else:
        hit = ((over[0] & over[1]) if which == "both" else (over[0] | over[1])) & pos
    last = np.where(hit.any(-1), hit.argmax(-1), len(t) - 1)
    return pos & (np.arange(len(t)) <= last[..., None])


def _stat(T, R, expected, times, rule):
    """The statistic as the bootstrap sees it: points re-picked from these samples' means."""
    m = _mask(times, T.mean(-2), R.mean(-2), rule)
    return _f2(T, R, expected, m), m


def boot_f2(times, test: dict, ref: dict, *, B: int = 10000, seed: int = SEED, quantile_type: int = 7,
            statistic: str = "expected", rule: str = "EMA", limit: float = 50.0, level: float = 0.90) -> Result:
    if not 0.5 <= level < 1:
        raise ValueError("the confidence level is between 0.50 and 1")
    lvl = f"{level * 100:g}%"
    tail = (1 - level) / 2
    if B < B_MIN:
        raise ValueError(f"EMA asks for at least {B_MIN:,} bootstrap samples")
    if quantile_type not in HF_TYPES:
        raise ValueError("quantile_type is a Hyndman & Fan type, 1 to 9")
    if statistic not in ("expected", "estimated"):
        raise ValueError("statistic is 'expected' (EMA) or 'estimated'")
    T, R = _arr(test), _arr(ref)
    if T.shape[1] != len(times) or R.shape[1] != len(times):
        raise ValueError("test, reference and times must have the same time points")
    if len(times) != len(set(times)) or list(times) != sorted(times):
        raise ValueError("time points must be increasing and distinct")
    use = _points(times, T.mean(0), R.mean(0), rule)
    if len(use) < 3:
        raise ValueError(f"f2 needs at least 3 time points; the {rule} 85% rule leaves {len(use)}")
    nT, nR = T.shape[0], R.shape[0]
    if nT < 2 or nR < 2:
        raise ValueError("the bootstrap needs individual unit values, at least two per product")
    exp = statistic == "expected"
    m0 = _mask(times, T.mean(0), R.mean(0), rule)
    if list(np.flatnonzero(m0)) != use:
        raise RuntimeError("time-point mask disagrees with f2.points_used")
    orig = float(_f2(T, R, exp, m0))
    orig_est = float(_f2(T, R, False, m0))
    orig_exp = float(_f2(T, R, True, m0))
    Tu, Ru = T[:, use], R[:, use]
    d2sum = float(((Ru.mean(0) - Tu.mean(0)) ** 2).sum())
    vsum = float((Ru.var(0, ddof=1) / nR + Tu.var(0, ddof=1) / nT).sum())
    orig_bc = 50 * math.log10(100 / math.sqrt(1 + (d2sum - vsum) / len(use))) if d2sum > vsum else None

    rng = np.random.default_rng(seed)
    vals = np.empty(B)
    differ = few = 0
    step = 2000
    for s in range(0, B, step):
        k = min(step, B - s)
        it = rng.integers(0, nT, (k, nT))
        ir = rng.integers(0, nR, (k, nR))
        v, m = _stat(T[it], R[ir], exp, times, rule)
        vals[s:s + k] = v
        differ += int((m != m0).any(-1).sum())
        few += int((m.sum(-1) < 3).sum())

    pct = {k: tuple(quantile(vals, q, k) for q in (tail, 1 - tail)) for k in HF_TYPES}
    lo, hi = pct[quantile_type]

    # BCa: jackknife over all units (drop one test or one reference unit)
    jack = [float(_stat(np.delete(T, i, 0), R, exp, times, rule)[0]) for i in range(nT)] + \
           [float(_stat(T, np.delete(R, i, 0), exp, times, rule)[0]) for i in range(nR)]
    jack = np.array(jack)
    d = jack.mean() - jack
    a = float((d ** 3).sum() / (6 * ((d ** 2).sum()) ** 1.5)) if (d ** 2).sum() > 0 else 0.0
    prop = float(np.mean(vals < orig))
    z0 = float(stats.norm.ppf(min(max(prop, 1 / (B + 1)), B / (B + 1))))
    bca = []
    for z in (stats.norm.ppf(tail), stats.norm.ppf(1 - tail)):
        q = stats.norm.cdf(z0 + (z0 + z) / (1 - a * (z0 + z)))
        bca.append(float(np.quantile(vals, q, method="linear")))

    passed = lo >= limit
    mT, mR = Tu.mean(0), Ru.mean(0)
    cvT = 100 * Tu.std(0, ddof=1) / mT
    cvR = 100 * Ru.std(0, ddof=1) / mR
    ws = [(f"t={times[i]:g}", float(mR[j] - mT[j]), f"R mean {mR[j]:.3f} (CV {cvR[j]:.1f}%), "
                                                    f"T mean {mT[j]:.3f} (CV {cvT[j]:.1f}%)")
          for j, i in enumerate(use)]
    ws += [("points used", len(use), RULES[rule][2]),
           ("units", f"T {nT}, R {nR}", ""),
           ("estimated f2 (original data)", orig_est, "plain f2 on the means"),
           ("expected f2 (original data)", orig_exp, "Ma et al. 2000"),
           ("bias-corrected f2 (original data)", "undefined" if orig_bc is None else orig_bc,
            "Shah et al. 1998" + (": the variances exceed the squared differences" if orig_bc is None else "")),
           ("bootstrap samples", B, f"numpy PCG64, seed {seed}"),
           ("samples with other time points", differ, "the 85% rule re-applied to each sample's means picked "
                                                      "a different set of points"),
           ("bootstrap mean", float(vals.mean()), ""), ("bootstrap median", float(np.median(vals)), "")]
    ws += [(f"{lvl} CI, Hyndman & Fan type {k}", f"{v[0]:.4f} - {v[1]:.4f}", HF_TYPES[k]) for k, v in pct.items()]
    ws += [("BCa z0", z0, "bias correction"), ("BCa acceleration", a, "jackknife over units"),
           (f"{lvl} CI, BCa", f"{bca[0]:.4f} - {bca[1]:.4f}", "reported beside, not the EMA decision")]

    notes = []
    lows = [v[0] for v in pct.values()]
    if min(lows) < limit <= max(lows):
        notes.append("The quantile types disagree on the decision (lower limits "
                     f"{min(lows):.2f}-{max(lows):.2f}); the decision uses type {quantile_type}, "
                     "which the protocol should pre-specify.")
    if not exp:
        notes.append("Estimated f2 chosen: EMA Q&A 3.11 asks for the expected f2.")
    if nT < 12 or nR < 12:
        notes.append("EMA asks for at least 12 units per product.")
    if few:
        notes.append(f"{few:,} of {B:,} bootstrap samples had fewer than 3 time points under the rule; their "
                     "f2 is computed over the points they have.")
    if rule != "EMA":
        notes.append(f"Time points by the {rule} rule; EMA Q&A 3.11 stops at the first point where either mean is > 85%.")
    notes.append("A different seed gives a slightly different interval; the protocol should state the seed.")
    data = [{"product": p, "unit": u, "time": times[i], "value": vals_[i]}
            for p, prof in (("T", test), ("R", ref)) for u, vals_ in prof.items() for i in range(len(times))]
    return Result(
        method=f"Bootstrap {lvl} CI of the {statistic} f2 (EMA Q&A 3.11, percentile type {quantile_type}, {rule} time points)",
        passed=passed,
        summary={"f2_expected": orig_exp, "f2_estimated": orig_est, "f2_bias_corrected": orig_bc, "ci_lower": lo, "ci_upper": hi,
                 "ci_lower_reported": round(lo), "bca_lower": bca[0], "bca_upper": bca[1], "B": B, "seed": seed,
                 "time_points": [times[i] for i in use], "samples_other_points": differ, "similar": passed,
                 "rule": rule},
        worksheet=ws, notes=notes,
        criterion=(f"Similar when the lower limit of the {lvl} CI of the {statistic} f2 is >= {limit:g} "
                   f"(here {lo:.2f}, reported {round(lo)}; interval {round(lo)}-{round(hi)})."),
        references=REFERENCES,
        settings={"statistic": statistic, "f2 limit": limit, "confidence level": level, "bootstrap samples": B,
                  "seed": seed, "generator": "numpy PCG64",
                  "resampling": "whole unit profiles, test and reference separately",
                  "percentile type": f"Hyndman & Fan {quantile_type} ({HF_TYPES[quantile_type]})",
                  "85% rule": RULES[rule][2]},
        procedure=[f"Average each product at every time point; keep the points after time 0 under the rule "
                   f"'{RULES[rule][2]}'.",
                   f"Compute the estimated and expected f2 on the original data.",
                   f"Draw {B:,} bootstrap samples: {nT} test and {nR} reference unit profiles with replacement.",
                   f"In each sample, re-apply the time-point rule to its means and compute the {statistic} f2 "
                   "over the points it keeps.",
                   f"Take the {tail * 100:g}th and {(1 - tail) * 100:g}th percentiles (all nine Hyndman & Fan types shown).",
                   f"Similar when the lower limit is >= {limit:g}; report the limits rounded to integers."],
        formulas=FORMULAS, data=data,
        reproduce={"R (bootf2)": (f"library(bootf2)\nbootf2(test, ref, n.boots = {B}, seed = {seed}, "
                                  f"{R_REG[rule]}, f2.type = \"exp.f2\", ci.type = \"percentile\")\n"
                                  "# test, ref: data frames with time in the first column and one unit per "
                                  "column; R's random numbers differ from numpy's, so the limits agree to "
                                  "bootstrap precision, not digit for digit")},
        module="pillot/be_calc/bootf2.py")
