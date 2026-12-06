"""
clinical.py — clinical endpoint BE for a dichotomous endpoint (success / failure): the 90%
confidence interval of the difference in success rates, test minus reference, with Yates'
continuity correction, as FDA writes it in the PSGs that spell the method out (21 of them,
e.g. the 1.645 / Yates block; the rest point to the same method):

    se = sqrt(pT (1 - pT) / nT + pR (1 - pR) / nR)
    L  = (pT - pR) - 1.645 se - (1/nT + 1/nR) / 2
    U  = (pT - pR) + 1.645 se + (1/nT + 1/nR) / 2
    equivalent when L >= -0.20 and U <= 0.20

FDA prints 1.645, so 1.645 is used (not 1.6448536...); `z` changes it. The PSGs also ask that
test and reference are each superior to placebo; they do not name one test for that, so it
is not computed here (the answer says so).

Status (D4): tested. The formula is FDA's own, and it reproduces two independent
publications (2026-11-05): Newcombe 1998 Table II, methods 1 and 2, all 8 contrasts to the
4 printed decimals; and PHUSE CAMIS's intervals for 36/154 vs 12/77 to 6 decimals (three R
packages). With very small counts a limit can pass +/-1 (Newcombe's "overshoot"); the
small-count note covers those cases.
"""
from __future__ import annotations

import math

from .report import Result

REFERENCES = [
    "FDA PSGs with clinical endpoint BE studies (dichotomous endpoint): 90% CI of the difference "
    "in success rates with Yates' correction, equivalence margin -0.20 to +0.20.",
    "Answer keys: Newcombe RG, Interval estimation for the difference between independent "
    "proportions: comparison of eleven methods. Stat Med 1998;17:873, Table II (method 2).",
    "PHUSE CAMIS, Confidence intervals for independent proportions in R "
    "(psiaims.github.io/CAMIS), Wald and continuity-corrected Wald for 36/154 vs 12/77.",
]
FORMULAS = [
    ("success rates", "pT = cT / nT,  pR = cR / nR   (c = successes, n = patients in the analysis population)"),
    ("standard error", "se = sqrt(pT (1 - pT) / nT + pR (1 - pR) / nR)"),
    ("Yates' correction", "cc = (1/nT + 1/nR) / 2"),
    ("90% CI", "L = (pT - pR) - z se - cc,  U = (pT - pR) + z se + cc,  z = 1.645"),
    ("criterion", "equivalent when L >= -0.20 and U <= +0.20"),
]
EXCEL = """
cT in B1, nT in B2, cR in B3, nR in B4:
B5  =B1/B2-B3/B4                                    difference
B6  =SQRT(B1/B2*(1-B1/B2)/B2+B3/B4*(1-B3/B4)/B4)    se
B7  =(1/B2+1/B4)/2                                  Yates
B8  =B5-1.645*B6-B7                                 L
B9  =B5+1.645*B6+B7                                 U
"""


def diff_rates(c_t: int, n_t: int, c_r: int, n_r: int, *, margin=0.20, z=1.645, yates=True) -> Result:
    for name, c, n in (("test", c_t, n_t), ("reference", c_r, n_r)):
        if int(c) != c or int(n) != n or n <= 0 or not 0 <= c <= n:
            raise ValueError(f"{name}: successes must be a whole number between 0 and the patient count")
    p_t, p_r = c_t / n_t, c_r / n_r
    ci_name = "90% CI" if z == 1.645 else f"confidence interval with z = {z:g}"
    d = p_t - p_r
    se = math.sqrt(p_t * (1 - p_t) / n_t + p_r * (1 - p_r) / n_r)
    cc = (1 / n_t + 1 / n_r) / 2 if yates else 0.0
    lo, hi = d - z * se - cc, d + z * se + cc
    passed = lo >= -margin and hi <= margin
    notes = ["Superiority of test and reference over placebo is also required by these PSGs; "
             "it is not computed here."]
    if min(c_t, n_t - c_t, c_r, n_r - c_r) < 5:
        notes.append("Fewer than 5 successes or failures in a group: the normal approximation is poor here.")
    ws = [("pT", p_t, f"{c_t} / {n_t}"), ("pR", p_r, f"{c_r} / {n_r}"), ("pT - pR", d, ""),
          ("se", se, "sqrt(pT(1-pT)/nT + pR(1-pR)/nR)"), ("cc", cc, "(1/nT + 1/nR)/2" if yates else "not applied"),
          ("z", z, "as FDA prints it"), ("L", lo, "(pT - pR) - z se - cc"), ("U", hi, "(pT - pR) + z se + cc")]
    data = [{"group": "T", "successes": c_t, "patients": n_t}, {"group": "R", "successes": c_r, "patients": n_r}]
    return Result(
        method="Clinical endpoint BE (difference in success rates)", passed=passed,
        summary={"difference": d, "ci_lower": lo, "ci_upper": hi, "pT": p_t, "pR": p_r},
        worksheet=ws, notes=notes,
        criterion=f"Equivalent when the {ci_name} of pT - pR lies within -{margin:g} to +{margin:g} "
                  f"(here {lo:.4f} to {hi:.4f}).",
        references=REFERENCES, settings={"z": z, "Yates' correction": yates, "margin": margin},
        procedure=["Success rate per group = successes / patients in the analysis population.",
                   "Difference test minus reference; its standard error from both rates.",
                   f"Widen the interval by {z:g} se" + (" and by Yates' correction" if yates else "") + " on each side.",
                   f"Equivalent when the interval lies within -{margin:g} to +{margin:g}."],
        formulas=FORMULAS, data=data, reproduce={"Excel": EXCEL}, module="pillot/be_calc/clinical.py")
