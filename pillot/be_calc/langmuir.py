"""
langmuir.py — in vitro equilibrium binding: the Langmuir constants k1 and k2 per replicate set, then the
T/R ratio of k2 with its confidence interval and the T/R ratio of k1 (owner, 2026-11-14: "Build as checked").

What FDA asks (cholestyramine PSG 016640_019669, colesevelam, sevelamer, lanthanum carbonate and the
other binding PSGs): at least eight concentrations, each binding study repeated at least 12 times; the
Langmuir constants from a plot of Ceq/(x/m) against Ceq, where a regression gives the slope a and the
intercept b, or from a nonlinear regression; the T/R ratio for k1; the 90% confidence interval for k2,
within 80% to 120% where the PSG states limits.

    Langmuir            x/m = k1 k2 Ceq / (1 + k1 Ceq)
    linear form         Ceq/(x/m) = 1/(k1 k2) + Ceq/k2      slope a = 1/k2, intercept b = 1/(k1 k2)
    so                  k2 = 1/a,  k1 = a/b                  (Swearingen 2002; Yang 2016)

One fit per product and replicate set. The k2 values of the sets then go to the ratio of means
(`ratio.py`): the sets are independent units, as Yang et al. 2016 (FDA) treated them. The PSGs state neither
arithmetic nor geometric means. FDA's general statistics guidance (2026) bases in vitro BE metrics on the log scale, so
geometric means are the default; arithmetic means with Fieller's interval, which the guidance names for untransformed
data and which FDA's own binding study used (Yang 2016), are the option (owner, 2026-11-14: FDA guidances first, PSG and
general statistics, with options where possible). Where a PSG states no limits (lanthanum carbonate), decision="none"
reports the interval without a verdict.

Status: checked. The k1/k2 convention reproduces all 18 constants of Swearingen 2002 Table 1 from its
printed slopes and intercepts within their rounding, and the inverse convention does not; the linear fit
agrees with numpy's least squares and the nonlinear fit with scipy's least_squares on the same data;
simulated sets return the k1 and k2 they were made from (`eval/eval_be_calc_v1_0.py`). No published
paper gives the raw binding data with its result, so it cannot be tested.

Plain numbers in, plain numbers out: no model, no I/O.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import optimize

from .intake import MISSING
from .ratio import ratio_of_means
from .report import Result

FDA_MIN_CONC = 8
FDA_MIN_SETS = 12

REFERENCES = [
    "FDA, Draft Guidance on Cholestyramine (powder; 016640, 019669): the equilibrium binding protocol, eight concentrations, "
    "12 repetitions, k1 and k2 from the plot of Ceq/(x/m) against Ceq or by nonlinear regression; T/R ratio for k1; "
    "90% CI for k2 within 80% to 120%.",
    "FDA, Draft Guidance on Sevelamer Carbonate and Sevelamer Hydrochloride, and on Lanthanum Carbonate: the same "
    "constants for phosphate binding at each pH.",
    "Swearingen RA et al. J Pharm Biomed Anal 2002;29:195-201: the Langmuir approximation for sevelamer, k1 = slope / "
    "intercept and k2 = 1 / slope (Table 1).",
    "Yang Y et al. J Pharm Sci 2016;105:864-875: k1 and k2 of sevelamer drug products from replicate experiments treated "
    "as independent; the 90% CI of the k2 ratio.",
]
FORMULAS = [
    ("Langmuir", "x/m = k1 k2 Ceq / (1 + k1 Ceq)"),
    ("linear form", "Ceq/(x/m) = b + a Ceq,  a = 1/k2,  b = 1/(k1 k2)"),
    ("constants, linear", "k2 = 1/a,  k1 = a/b;  a, b by least squares of Ceq/(x/m) on Ceq; r^2 of that line"),
    ("constants, nonlinear", "k1, k2 minimising sum (x/m - k1 k2 Ceq / (1 + k1 Ceq))^2;  R^2 = 1 - SS_res / SS_tot of x/m"),
    ("k2 ratio and interval", "the ratio of means of the k2 values of the sets (section 6 of the ratio method: geometric with the t interval of the ln means, "
                              "or arithmetic with Fieller's interval)"),
    ("k1 ratio", "the same ratio of means of the k1 values, point estimate only"),
]


def _num(v, what, where):
    s = str(v).strip()
    if s.upper() in MISSING:
        return None
    try:
        x = float(s)
    except ValueError:
        raise ValueError(f"{where}: {what} {s!r} is not a number") from None
    if not math.isfinite(x):
        raise ValueError(f"{where}: {what} is not a finite number")
    return x


def fit_linear(ceq, bound) -> dict:
    """Least squares of Ceq/(x/m) on Ceq; k2 = 1/slope, k1 = slope/intercept."""
    x = [float(c) for c in ceq]
    y = [c / q for c, q in zip(ceq, bound)]
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((v - mx) ** 2 for v in x)
    if sxx == 0:
        raise ValueError("every unbound concentration is the same, so no line can be fitted")
    sxy = sum((u - mx) * (v - my) for u, v in zip(x, y))
    a = sxy / sxx
    b = my - a * mx
    syy = sum((v - my) ** 2 for v in y)
    r2 = sxy * sxy / (sxx * syy) if syy > 0 else 1.0
    out = {"slope": a, "intercept": b, "r2": r2, "k1": None, "k2": None}
    if a > 0 and b > 0:
        out.update(k2=1 / a, k1=a / b)
    return out


def _model(c, k1, k2):
    return k1 * k2 * c / (1 + k1 * c)


def fit_nonlinear(ceq, bound) -> dict:
    """Least squares of x/m on the Langmuir curve, started from the linear fit where it gives positive constants."""
    c, q = np.asarray(ceq, float), np.asarray(bound, float)
    lin = fit_linear(ceq, bound)
    p0 = (lin["k1"], lin["k2"]) if lin["k1"] else (1 / float(np.median(c)), float(q.max()))
    try:
        (k1, k2), _ = optimize.curve_fit(_model, c, q, p0=p0, bounds=(0, np.inf), maxfev=20000, xtol=1e-14, ftol=1e-14, gtol=1e-14)
    except (RuntimeError, ValueError):
        return {"k1": None, "k2": None, "r2": None, "slope": None, "intercept": None}
    res = q - _model(c, k1, k2)
    sst = float(((q - q.mean()) ** 2).sum())
    return {"k1": float(k1), "k2": float(k2), "r2": 1 - float((res ** 2).sum()) / sst if sst > 0 else 1.0,
            "slope": None, "intercept": None}


def _sets(rows):
    """{(product, set): [(conc, ceq, bound, row)]} with the rows used; missing values skipped."""
    sets, used = {}, []
    for r in rows:
        p = r["product"]
        if p not in ("T", "R"):
            raise ValueError(f"product must be T or R, got {p!r}")
        rep = str(r.get("replicate", "")).strip()
        if not rep:
            raise ValueError("every row needs a replicate set")
        where = f"{p}, set {rep}"
        ceq = _num(r["ceq"], "the unbound concentration", where)
        q = _num(r["value"], "the amount bound", where)
        if ceq is None or q is None:
            continue
        if ceq <= 0 or q <= 0:
            raise ValueError(f"{where}: the unbound concentration and the amount bound must both be above zero for the "
                             f"Langmuir plot (got {ceq:g} and {q:g})")
        conc = r.get("conc")
        sets.setdefault((p, rep), []).append((conc, ceq, q))
        used.append(r)
    return sets, used


def _order(v):
    try:
        return (0, float(v), "")
    except ValueError:
        return (1, 0.0, str(v))


def langmuir(rows, *, fit="linear", scale="geometric", variances="unequal", decision="interval", level=0.90,
             limits=(0.80, 1.20)) -> Result:
    if fit not in ("linear", "nonlinear"):
        raise ValueError("fit is 'linear' or 'nonlinear'")
    if decision not in ("interval", "point", "none"):
        raise ValueError("decision is 'interval', 'point' or 'none'")
    report_only = decision == "none"
    if report_only:
        decision = "interval"
    sets, used = _sets(rows)
    for p, name in (("T", "test"), ("R", "reference")):
        if sum(1 for k in sets if k[0] == p) < 2:
            raise ValueError(f"{name}: at least 2 replicate sets are needed")
    fits, notes, ws = {}, [], []
    few = []
    for key in sorted(sets, key=lambda k: (k[0] != "T", _order(k[1]))):
        pts = sets[key]
        if len(pts) < 3:
            raise ValueError(f"{key[0]}, set {key[1]}: at least 3 concentrations are needed for a line")
        if len(pts) < FDA_MIN_CONC:
            few.append(f"{key[0]} set {key[1]} ({len(pts)})")
        f = (fit_linear if fit == "linear" else fit_nonlinear)([c for _, c, _ in pts], [q for _, _, q in pts])
        if f["k1"] is None:
            why = (f"the line of Ceq/(x/m) on Ceq has slope {f['slope']:.4g} and intercept {f['intercept']:.4g}; both must be "
                   "above zero for k1 and k2") if fit == "linear" else "the nonlinear fit did not converge"
            raise ValueError(f"{key[0]}, set {key[1]}: {why}. Check this set, or exclude it with a reason")
        fits[key] = {**f, "n": len(pts)}
        tag = f"{key[0]} set {key[1]}"
        if fit == "linear":
            ws += [(f"{tag}: slope a", f["slope"], f"{len(pts)} points"), (f"{tag}: intercept b", f["intercept"], ""),
                   (f"{tag}: r^2", f["r2"], "of the line")]
        else:
            ws.append((f"{tag}: R^2", f["r2"], f"{len(pts)} points, of x/m"))
        ws += [(f"{tag}: k1", f["k1"], "a/b" if fit == "linear" else "nonlinear"),
               (f"{tag}: k2", f["k2"], "1/a" if fit == "linear" else "nonlinear")]
    n_sets = {p: sum(1 for k in fits if k[0] == p) for p in ("T", "R")}
    if few:
        notes.append(f"FDA asks for at least {FDA_MIN_CONC} concentrations; fewer in: {', '.join(few)}.")
    if min(n_sets.values()) < FDA_MIN_SETS:
        notes.append(f"FDA asks for each binding study to be repeated at least {FDA_MIN_SETS} times; here T {n_sets['T']}, "
                     f"R {n_sets['R']} sets.")
    low = [f"{k[0]} set {k[1]} ({v['r2']:.3f})" for k, v in fits.items() if v["r2"] is not None and v["r2"] < 0.95]
    if low:
        notes.append("A low r^2 suggests the binding is not monomolecular (Swearingen 2002 saw it at pH 4.0): "
                     + ", ".join(low) + ".")

    k2_rows = [{"product": k[0], "container": k[1], "value": v["k2"]} for k, v in fits.items()]
    k1_rows = [{"product": k[0], "container": k[1], "value": v["k1"]} for k, v in fits.items()]
    r2 = ratio_of_means(k2_rows, scale=scale, variances=variances, decision=decision, level=level, limits=limits)
    r1 = ratio_of_means(k1_rows, scale=scale, variances=variances, decision="point", level=level, limits=(0.0001, 10000))
    s2, s1 = r2.summary, r1.summary
    lvl = f"{level * 100:g}%"
    notes += [n.replace("Difference of means", "k2: difference of means") for n in r2.notes]
    ws += [("k2 " + n, v, h) for n, v, h in r2.worksheet]
    ws += [("k1 ratio", s1["ratio"], f"{scale} means, point estimate; FDA sets no limit")]
    means = {f"{scale}_mean_{x}": s2.get(f"{scale}_mean_{x}") for x in ("T", "R")}
    lo_lim, hi_lim = limits
    subject = "The point estimate" if decision == "point" else f"The {lvl} confidence interval"
    numbers = f"{s2['ratio']:.4f}" if decision == "point" else f"{s2['ci_lower']:.4f} to {s2['ci_upper']:.4f}"
    if report_only:
        notes.append("This guidance asks for the 90% confidence interval of k2 and states no limits, so no verdict is given.")
    by_set = {}
    for k, v in fits.items():
        by_set.setdefault(k[0], []).append(v)
    data = []
    for r in used:
        d = {"product": r["product"], "replicate": str(r["replicate"])}
        if r.get("condition") not in (None, ""):
            d["condition"] = str(r["condition"])
        if r.get("conc") not in (None, ""):
            d["initial concentration"] = r["conc"]
        d["unbound (Ceq)"] = r["ceq"]
        d["bound (x/m)"] = r["value"]
        data.append(d)
    return Result(
        method=f"In vitro equilibrium binding, Langmuir constants ({fit} fit), T/R ratio of k2 and k1",
        passed=None if report_only else r2.passed,
        summary={"ratio": s2["ratio"], "ci_lower": s2["ci_lower"], "ci_upper": s2["ci_upper"], "confidence_level": level,
                 "k1_ratio": s1["ratio"], "k2_mean_T": sum(v["k2"] for v in by_set["T"]) / n_sets["T"],
                 "k2_mean_R": sum(v["k2"] for v in by_set["R"]) / n_sets["R"],
                 "k1_mean_T": sum(v["k1"] for v in by_set["T"]) / n_sets["T"],
                 "k1_mean_R": sum(v["k1"] for v in by_set["R"]) / n_sets["R"],
                 "sets_T": n_sets["T"], "sets_R": n_sets["R"], **{k: v for k, v in means.items() if v is not None}},
        worksheet=ws, notes=notes,
        criterion=(f"No limits stated: the {lvl} confidence interval of the T/R ratio of k2 is {numbers}. " if report_only else
                   f"{subject} of the T/R ratio of k2 within {lo_lim:g} to {hi_lim:g} (here {numbers}). ")
                  + f"The T/R ratio of k1 is {s1['ratio']:.4f}; FDA asks for it without a limit.",
        references=REFERENCES,
        settings={"fit": "linear, Ceq/(x/m) on Ceq" if fit == "linear" else "nonlinear least squares of x/m",
                  "ratio of": f"{scale} means of the sets' constants", "variances": variances,
                  "criterion on": "none (no limits stated)" if report_only else decision,
                  "confidence level": level, "limits": "none" if report_only else f"{lo_lim:g} to {hi_lim:g}", "units": "replicate sets, independent"},
        procedure=["For each product and replicate set, take the unbound concentration Ceq and the amount bound per amount "
                   "of binder x/m at each concentration.",
                   ("Fit the line Ceq/(x/m) = b + a Ceq by least squares; k2 = 1/a and k1 = a/b." if fit == "linear" else
                    "Fit x/m = k1 k2 Ceq / (1 + k1 Ceq) by nonlinear least squares."),
                   f"Take the {scale} mean of k2 over the sets of each product, the T/R ratio and its {lvl} confidence interval.",
                   "Report the interval; the guidance states no limits." if report_only else f"{subject} must lie within {lo_lim:g} to {hi_lim:g}.",
                   "Report the T/R ratio of k1, which FDA asks for without a limit."],
        formulas=FORMULAS, data=data, module="pillot/be_calc/langmuir.py")
