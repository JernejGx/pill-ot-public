"""
abe.py — average bioequivalence (ABE) on crossover data, fixed-effects ANOVA.

    ln(value) ~ subject + period + treatment      (sequence is nested in subject)

The 90% confidence interval of the T/R geometric mean ratio comes from the treatment
estimate and the residual mean square. For a 2x2 crossover this is the analysis FDA's
statistics guidance asks for. For replicate designs it is EMA's Method A; FDA asks for a
mixed model there (SAS PROC MIXED), which is not this function (plan D2): `abe()` says so
in its notes when the data has more than one value per subject and treatment.

`s_wr()` is the within-subject SD of the reference from the reference data alone (same
model): EMA's estimator. FDA's RSABE estimates it from each subject's two reference values
(within-sequence differences); that comes with RSABE and is checked against this one where
the two must agree.

Answer keys (`eval/eval_be_calc_v1_0.py`): the 8 published 2x2 datasets of Schütz, Labes
and Fuglsang (AAPS J 2014) and the 30 replicate-design datasets of the 2020 reference set,
including EMA's own two (consensus results as shipped with them).
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

from .report import Result, geometric_means

ALPHA = 0.05
LIMITS = (0.80, 1.25)

REFERENCES = [
    "FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026): "
    "ln-transformed data, ANOVA, 90% confidence interval within 80.00-125.00%.",
    "Answer keys: Schütz, Labes & Fuglsang, AAPS J 2014;16:1292 (2x2); Schütz et al., "
    "AAPS J 2020;22:44 (replicate designs, EMA Method A).",
]
FORMULAS = [
    ("model", "ln(y) = subject + period + treatment + error   (sequence is nested in subject)"),
    ("estimate", "d = treatment effect T - R (least squares), SE(d) = sqrt(MSE * [(X'X)^-1]_TT)"),
    ("MSE", "MSE = sum(residual^2) / df,  df = observations - rank(X)"),
    ("90% CI", "exp(d -/+ t(1 - alpha, df) * SE(d))"),
    ("point estimate", "PE = exp(d)"),
    ("within-subject CV", "CVw = sqrt(exp(MSE) - 1)"),
    ("criterion", "ABE when lower >= 0.80 and upper <= 1.25"),
]
SAS = """
data be; infile 'data.csv' dsd firstobs=2; input subject $ period $ treatment $ value;
  logval = log(value); run;
proc glm data=be;
  class subject period treatment;
  model logval = subject period treatment / clparm alpha=0.10;
  estimate 'T-R' treatment -1 1;   /* R before T in sort order */
run; quit;
/* back-transform: exp(estimate), exp(lower), exp(upper) */
"""
R_CODE = """
d <- read.csv("data.csv", colClasses = c(subject = "factor", period = "factor"))
d$treatment <- factor(d$treatment, levels = c("R", "T"))
m <- lm(log(value) ~ subject + period + treatment, data = d)
exp(c(PE = unname(coef(m)["treatmentT"]), confint(m, "treatmentT", level = 0.90)))
"""


def _clean(rows, log):
    """rows: dicts with subject, period, treatment ('T'/'R'), value; sequence optional.
    Missing values ('', 'NA', None) are dropped, as a fixed-effects ANOVA does.
    Returns the analysis tuples, the rows as used and the excluded rows with the reason."""
    out, used, excluded = [], [], []
    for r in rows:
        t = str(r["treatment"]).strip().upper()
        if t not in ("T", "R"):
            raise ValueError(f"treatment must be T or R, got {r['treatment']!r}")
        v = r.get("value")
        if v is None or str(v).strip().upper() in ("", "NA", "NAN", "."):
            excluded.append((f"subject {r['subject']} period {r['period']}", "missing value"))
            continue
        used.append({"subject": str(r["subject"]).strip(), "period": str(r["period"]).strip(),
                     "treatment": t, "value": str(v).strip()})
        v = float(v)
        if log:
            if v <= 0:
                raise ValueError(f"a value of {v} cannot be log-transformed")
            v = math.log(v)
        out.append((str(r["subject"]).strip(), str(r["period"]).strip(), t, v))
    if not out:
        raise ValueError("no values")
    seen = set()
    for s, p, _, _ in out:
        if (s, p) in seen:
            raise ValueError(f"two values for subject {s} period {p}")
        seen.add((s, p))
    return out, used, excluded


def _fit(data, with_treatment=True):
    """OLS of y on subject + period (+ treatment). Returns estimate, SE, MSE, df, counts."""
    subj = sorted({d[0] for d in data})
    per = sorted({d[1] for d in data})
    si = {s: i for i, s in enumerate(subj)}
    pi = {p: i for i, p in enumerate(per)}
    k = len(subj) + len(per) - 1 + (1 if with_treatment else 0)
    X = np.zeros((len(data), k))
    y = np.array([d[3] for d in data])
    for row, (s, p, t, _) in enumerate(data):
        X[row, si[s]] = 1.0
        if pi[p] > 0:
            X[row, len(subj) + pi[p] - 1] = 1.0
        if with_treatment and t == "T":
            X[row, -1] = 1.0
    beta, _, rank, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    df = len(y) - rank
    if df <= 0:
        raise ValueError("no residual degrees of freedom: too few values for this design")
    mse = float(resid @ resid) / df
    est = se = None
    if with_treatment:
        cov = np.linalg.pinv(X.T @ X)
        est, se = float(beta[-1]), math.sqrt(mse * cov[-1, -1])
    return est, se, mse, df, len(subj)


def abe(rows, *, log=True, alpha=ALPHA, limits=LIMITS) -> Result:
    data, used, excluded = _clean(rows, log)
    if not {d[2] for d in data} >= {"T", "R"}:
        raise ValueError("both test and reference values are needed")
    est, se, mse, df, n = _fit(data)
    t_q = stats.t.ppf(1 - alpha, df)
    lo, hi = est - t_q * se, est + t_q * se
    back = math.exp if log else (lambda x: x)
    pe, ci = back(est), (back(lo), back(hi))
    passed = limits[0] <= ci[0] and ci[1] <= limits[1] if log else None
    per_subj = {}
    for s, _, t, _ in data:
        per_subj[(s, t)] = per_subj.get((s, t), 0) + 1
    replicate = any(c > 1 for c in per_subj.values())
    cvw = math.sqrt(math.exp(mse) - 1) if log else None
    notes = []
    if replicate:
        notes.append("Replicate design analysed as fixed-effects ANOVA (EMA Method A). "
                     "FDA asks for a mixed model (SAS PROC MIXED) for replicate-design ABE.")
    ws = [("subjects", n, "with at least one value"), ("values", len(data), "after removing missing"),
          ("treatment difference", est, "T - R" + (" on the log scale" if log else "")),
          ("SE", se, "standard error of the difference"), ("MSE", mse, "residual mean square"),
          ("df", df, "residual degrees of freedom"), ("t", t_q, f"t(1-{alpha:g}, df)"),
          ("lower (log scale)", lo, "difference - t * SE"), ("upper (log scale)", hi, "difference + t * SE"),
          ("point estimate", pe, "exp(difference)" if log else "difference"),
          ("lower 90% CI", ci[0], "back-transformed" if log else ""),
          ("upper 90% CI", ci[1], "back-transformed" if log else "")]
    design = "replicate" if replicate else "2x2"
    steps = [("Take the natural log of each value." if log else "Use the values as given."),
             f"Drop missing values ({len(excluded)} here); a subject keeps its other periods.",
             "Fit the fixed-effects model ln(y) = subject + period + treatment by least squares.",
             "Take the treatment difference T - R, its standard error and the residual mean square.",
             f"Build the {100 * (1 - 2 * alpha):g}% confidence interval with t(1 - {alpha:g}, df) and back-transform.",
             f"ABE when the interval lies within {100 * limits[0]:.2f}-{100 * limits[1]:.2f}%."]
    name = ("Average bioequivalence (ABE), replicate design, fixed-effects ANOVA (EMA Method A)" if replicate
            else "Average bioequivalence (ABE), 2x2 crossover, fixed-effects ANOVA")
    return Result(method=name, passed=passed,
                  summary={**geometric_means(data), "point_estimate": pe, "ci_lower": ci[0], "ci_upper": ci[1],
                           "cv_within": cvw, "df": df, "subjects": n, "design": design},
                  worksheet=ws, notes=notes,
                  criterion=(f"ABE when the 90% CI of the T/R ratio lies within {100 * limits[0]:.2f}-"
                             f"{100 * limits[1]:.2f}% (here {100 * ci[0]:.2f}-{100 * ci[1]:.2f}%, "
                             f"PE {100 * pe:.2f}%).") if log else "",
                  references=REFERENCES, settings={"log-transform": log, "alpha": alpha,
                                                   "limits": f"{limits[0]:g}-{limits[1]:g}", "design": design},
                  procedure=steps, formulas=FORMULAS, data=used, excluded=excluded,
                  reproduce={"SAS (PROC GLM)": SAS, "R": R_CODE} if log else {},
                  module="pillot/be_calc/abe.py")


def s_wr(rows, *, log=True) -> dict:
    """Within-subject SD of the reference from reference values only (subject + period)."""
    data = [d for d in _clean(rows, log)[0] if d[2] == "R"]
    _, _, mse, df, n = _fit(data, with_treatment=False)
    return {"s_wr": math.sqrt(mse), "cv_wr": math.sqrt(math.exp(mse) - 1) if log else None,
            "df": df, "subjects": n}
