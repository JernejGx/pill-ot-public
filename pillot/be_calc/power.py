"""
power.py — Plan: power and sample size for average bioequivalence (ABE), exact.

Power is the probability that the 90% confidence interval of the T/R ratio falls within the
limits, given the true ratio (GMR), the within-subject CV and the number of subjects. It is
computed exactly (no simulation): the point estimate is normal and the residual variance is
chi-squared, so

    power = integral over u of  P(ln(L) + t*se(u) < d < ln(U) - t*se(u))  * chi2_df(u) du

with se(u) = s * sqrt(u / df) * sqrt(bk / n). This is the same quantity as Owen's Q
(PowerTOST `method = "exact"`), written as one integral.

Designs and their constants (bk: the variance of T - R is bk * sigma^2 / n):

    2x2      bk 2    df n-2                 checked: Davit 2012 Table I, all 15 cells
    2x2x4    bk 1    df n-2 (FDA), 3n-4 (EMA) checked: Davit 2012 Table I (FDA df), all 15
    2x2x3    bk 1.5  df n-2 (FDA), 2n-3 (EMA) not yet checked against a published table
    2x3x3    bk 1.5  df n-2 (FDA), 2n-3 (EMA) not yet checked against a published table
    parallel bk 4    df n-2                   not yet checked; CV is the total CV

FDA's replicate-design analysis compares T and R within each subject, so its df is n - 2;
EMA's Method A (ANOVA on all values) has 3n - 4 or 2n - 3. With df n - 2 every 4-period
cell of Davit 2012 Table I is reproduced; with 3n - 4, 7 of 15 come out 2 subjects lower.
"""
from __future__ import annotations

import math

from scipy import integrate, special, stats

from .report import Result

ALPHA = 0.05
LIMITS = (0.80, 1.25)

DESIGNS = {
    #           bk,  sequences, df FDA,              df EMA,                checked
    "2x2":      (2.0, 2, lambda n: n - 2, lambda n: n - 2, True),
    "2x2x4":    (1.0, 2, lambda n: n - 2, lambda n: 3 * n - 4, True),
    "2x2x3":    (1.5, 2, lambda n: n - 2, lambda n: 2 * n - 3, False),
    "2x3x3":    (1.5, 3, lambda n: n - 2, lambda n: 2 * n - 3, False),
    "parallel": (4.0, 2, lambda n: n - 2, lambda n: n - 2, False),
}
DESIGN_NAMES = {"2x2": "2x2 crossover", "2x2x4": "4-period full replicate (TRTR/RTRT)",
                "2x2x3": "3-period full replicate (TRT/RTR)", "2x3x3": "3-period partial replicate (TRR/RTR/RRT)",
                "parallel": "parallel groups"}

REFERENCES = [
    "FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026): "
    "90% confidence interval of the T/R ratio within 80.00-125.00%.",
    "Answer key: Davit et al., AAPS J 2012;14:915, Table I (subjects for 80% power, 2x2 and 4-period "
    "replicate, CV 15-75%, GMR 100-110%).",
    "Exact power (Owen's Q) as in Labes, Schütz & Lang, PowerTOST (R package), method 'exact'.",
]
FORMULAS = [
    ("sigma", "s = sqrt(ln(1 + CV^2))   (within-subject SD on the log scale)"),
    ("standard error", "se = s_hat * sqrt(bk / n),  s_hat^2 = s^2 * chi2(df) / df"),
    ("pass", "ln(L) + t(1-alpha, df) * se  <  d_hat  <  ln(U) - t(1-alpha, df) * se"),
    ("power", "integral of [Phi((ln U - t*se - ln GMR) / sd) - Phi((ln L + t*se - ln GMR) / sd)] * f_chi2(u) du, "
              "sd = s * sqrt(bk / n), over u where the interval is not empty"),
    ("sample size", "smallest n, a multiple of the number of sequences, with power >= target"),
    ("dosed", "n_dosed = n / (1 - dropout), rounded up to a multiple of the sequences"),
]


def _consts(design: str, agency: str):
    if design not in DESIGNS:
        raise ValueError(f"design must be one of {', '.join(DESIGNS)}")
    bk, seqs, df_fda, df_ema, checked = DESIGNS[design]
    return bk, seqs, (df_ema if agency.upper() == "EMA" else df_fda), checked


def power_abe(cv: float, gmr: float, n: int, *, design: str = "2x2", agency: str = "FDA",
              alpha: float = ALPHA, limits: tuple = LIMITS) -> float:
    """Exact probability of passing ABE with n subjects in total."""
    if not 0 < cv < 10 or gmr <= 0:
        raise ValueError("CV is a fraction (0.30 for 30%) and GMR a ratio (0.95)")
    bk, _, dff, _ = _consts(design, agency)
    df = dff(n)
    if df < 1:
        return 0.0
    s = math.sqrt(math.log(1 + cv * cv))
    t = stats.t.ppf(1 - alpha, df)
    k = math.sqrt(bk / n)
    sd = s * k
    d, a, b = math.log(gmr), math.log(limits[0]), math.log(limits[1])
    umax = df * ((b - a) / (2 * t * k * s)) ** 2      # beyond this the interval is wider than the limits

    h = df / 2
    c0 = -h * math.log(2) - special.gammaln(h)          # log of the chi-squared density's constant
    ndtr = special.ndtr

    def f(u):
        if u <= 0:
            return 0.0
        se = s * math.sqrt(u / df) * k
        dens = math.exp(c0 + (h - 1) * math.log(u) - u / 2)
        return (ndtr((b - t * se - d) / sd) - ndtr((a + t * se - d) / sd)) * dens

    val, _ = integrate.quad(f, 0, umax, limit=200, epsabs=1e-12, epsrel=1e-10)
    return max(0.0, min(1.0, val))


def _n_for(cv, gmr, target, design="2x2", agency="FDA", alpha=ALPHA, limits=LIMITS):
    bk, seqs, _, _ = _consts(design, agency)
    pw = lambda m: power_abe(cv, gmr, m, design=design, agency=agency, alpha=alpha, limits=limits)  # noqa: E731
    lo_n = max(2 * seqs, 4)
    lo_n += (-lo_n) % seqs
    # start at the large-sample estimate, then step to the exact smallest n
    s2 = math.log(1 + cv * cv)
    d = abs(math.log(gmr))
    margin = min(-math.log(limits[0]), math.log(limits[1])) - d
    if margin <= 0:
        raise ValueError("the assumed GMR lies outside the limits; no sample size reaches the target")
    beta = (1 - target) / 2 if d < 1e-12 else 1 - target
    z = stats.norm.ppf(1 - alpha) + stats.norm.ppf(1 - beta)
    n = max(lo_n, int(bk * s2 * z * z / margin ** 2))
    n += (-n) % seqs
    p = pw(n)
    while p < target:
        n += seqs
        if n > 100000:
            raise ValueError("no sample size up to 100,000 reaches the target power")
        p = pw(n)
    while n - seqs >= lo_n:
        q = pw(n - seqs)
        if q < target:
            break
        n, p = n - seqs, q
    return n, p


def sample_size_abe(cv: float, gmr: float = 0.95, *, target: float = 0.80, design: str = "2x2",
                    agency: str = "FDA", alpha: float = ALPHA, limits: tuple = LIMITS,
                    dropout: float = 0.0) -> Result:
    """Smallest total n with power >= target, the power it gives, and how n moves with CV and GMR."""
    bk, seqs, dff, checked = _consts(design, agency)
    n, p = _n_for(cv, gmr, target, design, agency, alpha, limits)
    dosed = math.ceil(n / (1 - dropout)) if dropout else n
    dosed += (-dosed) % seqs
    s = math.sqrt(math.log(1 + cv * cv))
    p_below = power_abe(cv, gmr, n - seqs, design=design, agency=agency, alpha=alpha, limits=limits) if n - seqs >= 4 else None

    # K19: how much the answer depends on what was assumed
    sens = []
    for cv2 in (cv * 0.8, cv, cv * 1.2):
        for g2 in sorted({gmr, 0.95, 1.0}):
            sens.append((round(cv2, 4), g2, _n_for(cv2, g2, target, design, agency, alpha, limits)[0]))

    ws = [("sigma (log scale)", s, "sqrt(ln(1 + CV^2))"), ("bk", bk, f"design constant, {design}"),
          ("df at n", dff(n), "n - 2" if dff(n) == n - 2 else "EMA ANOVA df"),
          ("t", stats.t.ppf(1 - alpha, dff(n)), f"t(1-{alpha:g}, df)"),
          ("n (evaluable)", n, f"smallest multiple of {seqs} with power >= {target:g}"),
          ("power at n", p, "exact integral"),
          ("power at n - " + str(seqs), p_below, "one step fewer: below target"),
          ("n dosed", dosed, f"n / (1 - {dropout:g}), rounded up to a multiple of {seqs}")]
    ws += [(f"n at CV {100 * c:.1f}%, GMR {g:.2f}", m, "sensitivity") for c, g, m in sens]

    notes = []
    if n < 12:
        notes.append(f"FDA recommends at least 12 evaluable subjects; the calculation gives {n}.")
    if not checked:
        notes.append(f"The {DESIGN_NAMES[design]} constants are standard but not yet checked against "
                     "a published table in this tool.")
    if design != "2x2":
        notes.append("df follows " + ("EMA Method A (ANOVA on all values)." if agency.upper() == "EMA"
                                       else "FDA's within-subject comparison (n - 2)."))
    if gmr < 0.9 or gmr > 1.1:
        notes.append("A true ratio outside 0.90-1.11 needs very large studies; check the assumption.")

    return Result(
        method=f"Sample size for average bioequivalence, {DESIGN_NAMES[design]} (exact power)",
        passed=None,
        summary={"n_evaluable": n, "power": p, "n_dosed": dosed, "cv": cv, "gmr": gmr,
                 "target_power": target, "design": design},
        worksheet=ws, notes=notes,
        criterion=(f"{n} evaluable subjects give {100 * p:.1f}% power to show the 90% CI within "
                   f"{100 * limits[0]:.2f}-{100 * limits[1]:.2f}% at CV {100 * cv:g}% and GMR {gmr:g}."),
        references=REFERENCES,
        settings={"alpha": alpha, "limits": f"{limits[0]:g}-{limits[1]:g}", "target power": target,
                  "design": design, "df rule": agency.upper(), "dropout": dropout},
        procedure=["Convert the CV to the log-scale SD.",
                   "For a candidate n, integrate the probability that the 90% CI lies within the limits "
                   "over the chi-squared distribution of the residual variance.",
                   f"Increase n in steps of {seqs} (one subject per sequence) until power reaches the target.",
                   "Add the expected dropout.",
                   "Repeat at CV -20% / +20% and GMR 0.95 / 1.00 to show how n depends on the assumptions."],
        formulas=FORMULAS,
        reproduce={"R (PowerTOST)": (f'library(PowerTOST)\nsampleN.TOST(CV = {cv:g}, theta0 = {gmr:g}, '
                                     f'targetpower = {target:g}, alpha = {alpha:g}, '
                                     f'theta1 = {limits[0]:g}, theta2 = {limits[1]:g}, design = "{design}"'
                                     + (", robust = TRUE" if design != "2x2" and agency.upper() != "EMA" else "")
                                     + ")")},
        module="pillot/be_calc/power.py")
