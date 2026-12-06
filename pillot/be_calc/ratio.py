"""
ratio.py — the T/R ratio of means of independent units, point estimate and confidence interval
(owner, 2026-11-08, E7).

    geometric   ratio = exp(mean ln T - mean ln R), one log step only; the interval is the
                back-transformed interval of the difference of the ln means
    arithmetic  ratio = mean T / mean R on the raw values; the interval is Fieller's

All units of a product are pooled and treated as independent; batches are not modelled. Unequal
variances are the default (Welch's interval, Satterthwaite's degrees of freedom); equal variances
give the pooled-variance interval, the same as a one-way ANOVA.

The criterion is what the guidance asks for: the point estimate within the limits (the PSGs' plume
geometry: 90-111%), or the whole interval within them, which is in effect in vitro ABE. Both numbers
are always reported.

Status: checked. The interval of the geometric ratio agrees with scipy's two-sample t interval, and
the arithmetic one satisfies its defining test at both limits (`eval/eval_be_calc_v1_0.py`).

Plain numbers in, plain numbers out: no model, no I/O.
"""
from __future__ import annotations

import math

from scipy import stats

from .intake import MISSING
from .report import Result

REFERENCES = [
    "FDA, Draft Guidance on Fluticasone Propionate Nasal Spray (RLD 020121): plume angle and width, the ratio of the "
    "geometric mean of the three batches of test to that of the reference, on log-transformed data, within 90-111%.",
    "FDA, Statistical Approaches to Establishing Bioequivalence (2026): the log transformation and the confidence interval "
    "of the T/R ratio.",
]
FORMULAS = [
    ("geometric ratio", "ratio = exp(mean(ln T) - mean(ln R))"),
    ("standard error, unequal variances", "se^2 = s_T^2 / n_T + s_R^2 / n_R;  df by Satterthwaite"),
    ("standard error, equal variances", "se^2 = s_p^2 (1 / n_T + 1 / n_R);  df = n_T + n_R - 2"),
    ("geometric interval", "exp(mean(ln T) - mean(ln R) -/+ t * se),  t = t(1 - (1 - level) / 2, df)"),
    ("arithmetic ratio", "ratio = mean(T) / mean(R)"),
    ("arithmetic interval (Fieller)", "(r -/+ (t / |mR|) sqrt(a (1 - g) + r^2 b)) / (1 - g);  a = var(mean T), b = var(mean R), "
                                      "g = t^2 b / mR^2"),
    ("difference of means, for information", "mean(T) - mean(R) -/+ t sqrt(a + b)"),
    ("criterion", "point estimate within the limits, or the whole interval within them"),
]


def _mean(x):
    return sum(x) / len(x)


def _var(x):
    m = _mean(x)
    return sum((v - m) ** 2 for v in x) / (len(x) - 1)


def _welch_df(a, b, nT, nR):
    """Satterthwaite's df for var(mean T) = a and var(mean R) = b; with no spread in either product it is undefined, and
    the pooled df is used (the interval is then the point itself)."""
    den = a ** 2 / (nT - 1) + b ** 2 / (nR - 1)
    return (a + b) ** 2 / den if den > 0 else nT + nR - 2


def _split(rows, log, geometric):
    """Values by product, on the scale the ratio is taken on; the rows used."""
    vals = {"T": [], "R": []}
    used = []
    for r in rows:
        p = r["product"]
        if p not in vals:
            raise ValueError(f"product must be T or R, got {p!r}")
        if str(r["value"]).strip().upper() in MISSING:
            continue
        v = float(r["value"])
        if geometric and log:
            if v <= 0:
                raise ValueError(f"a value of {v} cannot be log-transformed; use arithmetic means for data that can be zero or negative")
            v = math.log(v)
        vals[p].append(v)
        used.append(r)
    for p, name in (("T", "test"), ("R", "reference")):
        if len(vals[p]) < 2:
            raise ValueError(f"{name}: at least 2 values are needed")
    return vals, used


def ratio_of_means(rows, *, log=True, scale="geometric", variances="unequal", decision="point", level=0.90,
                   limits=(0.90, 1.11)) -> Result:
    if scale not in ("geometric", "arithmetic"):
        raise ValueError("scale is 'geometric' or 'arithmetic'")
    if variances not in ("unequal", "equal"):
        raise ValueError("variances is 'unequal' or 'equal'")
    if decision not in ("point", "interval"):
        raise ValueError("decision is 'point' or 'interval'")
    if scale == "arithmetic" and not log:
        raise ValueError("the arithmetic ratio needs the raw values, not natural logs")
    geo = scale == "geometric"
    vals, used = _split(rows, log, geo)
    T, R = vals["T"], vals["R"]
    nT, nR = len(T), len(R)
    mT, mR = _mean(T), _mean(R)
    vT, vR = _var(T), _var(R)
    lo_lim, hi_lim = limits
    lvl = f"{level * 100:g}%"
    notes = []
    tail = 1 - (1 - level) / 2

    if variances == "equal":
        sp2 = ((nT - 1) * vT + (nR - 1) * vR) / (nT + nR - 2)
        a, b = sp2 / nT, sp2 / nR
    else:
        a, b = vT / nT, vR / nR

    if geo:
        delta = mT - mR
        ratio = math.exp(delta)
        se = math.sqrt(a + b)
        df = nT + nR - 2 if variances == "equal" else _welch_df(a, b, nT, nR)
        t = stats.t.ppf(tail, df)
        ci = (math.exp(delta - t * se), math.exp(delta + t * se))
        how = [("difference of ln means", delta, "mean ln T - mean ln R"), ("se", se, "of the difference")]
        means = {"geometric_mean_T": math.exp(mT), "geometric_mean_R": math.exp(mR)}
    else:
        if mR == 0:
            raise ValueError("the reference mean is zero, so a T/R ratio cannot be calculated")
        if mT * mR < 0:
            raise ValueError("the test and reference means have opposite signs, so their ratio cannot be compared with limits around 1")
        ratio = mT / mR
        df = nT + nR - 2 if variances == "equal" else _welch_df(a, ratio ** 2 * b, nT, nR)
        t = stats.t.ppf(tail, df)
        g = t ** 2 * b / mR ** 2
        if g >= 1:
            raise ValueError("the reference mean cannot be told apart from zero at this confidence level, so the interval of the ratio "
                             "has no finite limits. The endpoint may be too close to zero for a ratio")
        half = (t / abs(mR)) * math.sqrt(a * (1 - g) + ratio ** 2 * b)
        ci = ((ratio - half) / (1 - g), (ratio + half) / (1 - g))
        se_d = math.sqrt(a + b)
        df_d = nT + nR - 2 if variances == "equal" else _welch_df(a, b, nT, nR)
        t_d = stats.t.ppf(tail, df_d)
        diff = mT - mR
        diff_ci = (diff - t_d * se_d, diff + t_d * se_d)
        how = [("g", g, "t^2 b / mR^2"), ("difference T - R", diff, "for information"), ("df of the difference", df_d, "n_T + n_R - 2" if variances == "equal" else "Satterthwaite"),
               ("difference CI lower", diff_ci[0], lvl), ("difference CI upper", diff_ci[1], lvl)]
        means = {"arithmetic_mean_T": mT, "arithmetic_mean_R": mR, "difference": diff, "difference_ci_lower": diff_ci[0], "difference_ci_upper": diff_ci[1]}
        notes.append(f"Difference of means, T minus R: {diff:.4g} ({lvl} CI {diff_ci[0]:.4g} to {diff_ci[1]:.4g}). Shown for information; it is not part of the criterion.")
        if mR < 0:
            notes.append("Both means are negative, for example a fall from baseline. The ratio is the size of the test's change against the reference's: above 1 means the test changed more.")
        if g > 0.25:
            notes.append(f"The reference mean is close to zero relative to its uncertainty (g = {g:.2f}), so the interval of the ratio is wide and unstable.")

    passed = lo_lim <= ratio <= hi_lim if decision == "point" else (ci[0] >= lo_lim and ci[1] <= hi_lim)
    subject = "The point estimate" if decision == "point" else f"The {lvl} confidence interval"
    numbers = f"{ratio:.4f}" if decision == "point" else f"{ci[0]:.4f} to {ci[1]:.4f}"
    ws = [("n T", nT, "units"), ("n R", nR, "units"), ("mean T", mT, "ln scale" if geo else "raw"), ("mean R", mR, "ln scale" if geo else "raw"),
          ("variance T", vT, ""), ("variance R", vR, ""), *how, ("df", df, "n_T + n_R - 2" if variances == "equal" else "Satterthwaite"),
          ("t", t, f"quantile {tail:g}"), ("ratio", ratio, ""), ("CI lower", ci[0], lvl), ("CI upper", ci[1], lvl)]
    data = []
    for r in used:
        d = {"product": r["product"]}
        for k in ("batch", "container"):
            if r.get(k) not in (None, ""):
                d[k] = str(r[k])
        d["value"] = r["value"]
        data.append(d)
    return Result(
        method=f"Ratio of {scale} means, independent units",
        passed=passed,
        summary={"ratio": ratio, "ci_lower": ci[0], "ci_upper": ci[1], "confidence_level": level, **means, "n_T": nT, "n_R": nR},
        worksheet=ws, notes=notes,
        criterion=f"{subject} of the T/R ratio within {lo_lim:g} to {hi_lim:g} (here {numbers}).",
        references=REFERENCES,
        settings={"ratio of": f"{scale} means", "log-transform": geo and log, "variances": variances,
                  "criterion on": decision, "confidence level": level, "limits": f"{lo_lim:g} to {hi_lim:g}",
                  "units": "all units of a product pooled, independent"},
        procedure=[("Take natural logs of each value (one log step); " if geo and log else
                    "Use the values as given; ") + "pool all units of each product.",
                   "Compute the ratio of the " + ("back-transformed difference of the ln means." if geo else "arithmetic means."),
                   f"Compute the {lvl} confidence interval (section 6).",
                   f"{subject} must lie within {lo_lim:g} to {hi_lim:g}."],
        formulas=FORMULAS, data=data, module="pillot/be_calc/ratio.py")
