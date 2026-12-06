"""
f2.py — dissolution similarity factor f2 (FDA, Dissolution Testing of Immediate Release
Solid Oral Dosage Forms, 1997; SUPAC).

    f2 = 50 * log10(100 / sqrt(1 + sum((R_t - T_t)^2) / n))

on the mean profiles over the time points used. No zero point; which later points count is the
agency's rule (`rule=`, owner 2026-11-07):

    "EMA"         up to and including the first point where EITHER mean is > 85% (strictly above:
                  BE guideline Appendix I and Q&A 3.11, "not more than one mean value of > 85%");
    "FDA"         one point after BOTH reach 85% (FDA 1997, "only one measurement should be
                  considered after 85% dissolution of both the products", the conventional reading;
                  the default);
    "FDA-either"  the same FDA sentence read as bootf2's default: stop where EITHER reaches 85%;
    "WHO"         one point after the REFERENCE (comparator) reaches 85%: WHO TRS 1003 Annex 6,
                  10.2, "a maximum of one time point should be considered after 85% dissolution
                  of the reference (comparator) product has been reached" (read 2026-11-07;
                  this replaced the "both" reading taken from bootf2 and Diaz 2016 before the
                  text was at hand).

An FDA result always shows the other FDA reading beside it, with a note when the conclusion
differs. Similar when f2 >= 50. The guidances also ask for CV <= 20% at the early points and
<= 10% after; the CVs are reported, and a breach is a note: f2 itself is not the right
comparison then (bootstrap f2, `bootf2.py`, is).

Which points are "early" (`early=`, owner 2026-11-07: an option, its default set by the agency
in the Stats service):

    "first"   the first point used only: EMA's guideline Appendix I as written ("20% for the
              first time point")
    10        the first point and every point at or before 10 (minutes): EMA's Q&A, its
              dissolution reflection paper, ICH M9 and WHO TRS 1003 Annex 6 ("up to 10 minutes")
    15        the first point and every point at or before 15 (minutes): FDA 1997 ("earlier time points (e.g., 15
              minutes)"); Diaz 2016 suggests 15 min or less for immediate release

The times are read as minutes for 10 and 15. The first point is always early: a profile
that starts at 30 min (Shah 1998) still has an "earlier time point". For modified release, where the first point may
be hours in, "first" is the meaningful choice (Diaz 2016: the profile's shape, not the clock).

Answer key: Shah et al. 1998 (Pharm Res 15:889), the 5 test batches against one reference,
as shipped with the bootf2 package (`eval/eval_be_calc_v1_0.py`).
"""
from __future__ import annotations

import math
import statistics

from .report import Result

REFERENCES = [
    "FDA, Dissolution Testing of Immediate Release Solid Oral Dosage Forms (1997), f2 and the "
    "85% rule; FDA SUPAC-IR (1995).",
    "EMA, Guideline on the Investigation of Bioequivalence (CPMP/EWP/QWP/1401/98 Rev. 1), Appendix I; "
    "Clinical pharmacology and PK Q&A 3.11 (> 85% rule).",
    "Answer key: Shah VP et al., In vitro dissolution profile comparison - statistics and "
    "analysis of the similarity factor, f2. Pharm Res 1998;15:889.",
]
FORMULAS = [
    ("mean profile", "R_t, T_t = mean % dissolved over the units at time t"),
    ("time points", "t > 0, up to and including the first t where: EMA either mean > 85%; FDA both means "
                    ">= 85%; FDA-either either mean >= 85%; WHO the reference mean >= 85%"),
    ("f2", "f2 = 50 * log10(100 / sqrt(1 + sum_t (R_t - T_t)^2 / n))   (n = time points used)"),
    ("CV", "CV_t = 100 * SD_t / mean_t (sample SD, n - 1)"),
    ("criterion", "similar when f2 >= 50; CV <= 20% at the early points (first point, or up to 10 or 15 min) "
                  "and <= 10% at the others"),
]
EXCEL = """
Put the reference means of the points used in B2:B{n1} and the test means in C2:C{n1}:
=50*LOG10(100/SQRT(1+SUMXMY2(B2:B{n1},C2:C{n1})/{n}))
"""


# rule -> (which products, strictly above?, wording for the report)
RULES = {
    "EMA": ("either", True, "EMA: up to the first point where either mean is > 85%"),
    "FDA": ("both", False, "FDA: one point after both means reach 85% (conventional reading)"),
    "FDA-either": ("either", False, "FDA, bootf2's reading: up to the first point where either mean reaches 85%"),
    "WHO": ("ref", False, "WHO: one point after the reference (comparator) mean reaches 85%"),
    # Not an agency rule: every point after time 0. For published comparisons that used no
    # truncation (Noce 2020 Tables 3-4, Stevens 2015). The Stats service does not offer it.
    "all": ("all", False, "all time points after 0 (no 85% rule; not an agency rule)"),
}


def points_used(times, mt, mr, rule: str = "FDA") -> list:
    """Indices of the time points f2 uses under `rule` (see the module docstring)."""
    if rule not in RULES:
        raise ValueError(f"rule is one of {', '.join(RULES)}")
    which, strict, _ = RULES[rule]
    over = (lambda v: v > 85) if strict else (lambda v: v >= 85)
    use = []
    for i, t in enumerate(times):
        if t == 0:
            continue
        use.append(i)
        if which == "all":
            continue
        if which == "ref":
            hit = over(mr[i])
        elif which == "both":
            hit = over(mt[i]) and over(mr[i])
        else:
            hit = over(mt[i]) or over(mr[i])
        if hit:
            break
    return use


def _value(mt, mr, use) -> tuple[float, float]:
    ssd = sum((mr[i] - mt[i]) ** 2 for i in use)
    return ssd, 50 * math.log10(100 / math.sqrt(1 + ssd / len(use)))


def _profile(units: dict) -> tuple[list, list]:
    """units: {unit: [values by time]} -> mean and CV% per time point."""
    cols = list(units.values())
    n = len(cols[0])
    if any(len(c) != n for c in cols):
        raise ValueError("every unit needs a value at every time point")
    means = [statistics.fmean(c[i] for c in cols) for i in range(n)]
    cvs = [100 * statistics.stdev([c[i] for c in cols]) / means[i] if len(cols) > 1 and means[i] else None
           for i in range(n)]
    return means, cvs


EARLY = {"first": "the first point used", 10: "the first point and points at or before 10 min",
         15: "the first point and points at or before 15 min"}


def _early(early, times, use) -> set:
    """Indices (within `use`) whose CV limit is the early one."""
    if early == "first":
        return {use[0]}
    return {use[0]} | {i for i in use if times[i] <= early}     # the first point is always early


def f2(times, test: dict, ref: dict, *, rule="FDA", early="first", early_cv=20.0, late_cv=10.0,
       limit=50.0) -> Result:
    if rule not in RULES:
        raise ValueError(f"rule is one of {', '.join(RULES)}")
    if early not in EARLY:
        raise ValueError("early is 'first', 10 or 15 (minutes)")
    if len(times) != len(set(times)) or list(times) != sorted(times):
        raise ValueError("time points must be increasing and distinct")
    mt, cvt = _profile(test)
    mr, cvr = _profile(ref)
    if not (len(mt) == len(mr) == len(times)):
        raise ValueError("test, reference and times must have the same time points")
    use = points_used(times, mt, mr, rule)
    if len(use) < 3:
        raise ValueError(f"f2 needs at least 3 time points; this rule leaves {len(use)}")
    ssd, val = _value(mt, mr, use)

    notes = []
    other = {"FDA": "FDA-either", "FDA-either": "FDA"}.get(rule)
    alt = None
    if other:
        a_use = points_used(times, mt, mr, other)
        if len(a_use) >= 3:
            alt = (other, a_use, _value(mt, mr, a_use)[1])
            if (alt[2] >= limit) != (val >= limit):
                notes.append(f"The two readings of FDA's 85% rule disagree: {rule} gives f2 {val:.2f}, {other} gives "
                             f"{alt[2]:.2f}. The protocol should pre-specify the reading.")
        else:
            alt = (other, a_use, None)
    early_idx = _early(early, times, use)
    for name, cvs in (("test", cvt), ("reference", cvr)):
        for i in use:
            lim = early_cv if i in early_idx else late_cv
            if cvs[i] is not None and cvs[i] > lim:
                notes.append(f"{name} CV at {times[i]} is {cvs[i]:.1f}% (limit {lim:g}%): "
                             "f2 is not the right comparison at this variability.")
    cv_breach = any("CV at" in n_ for n_ in notes)
    cv = lambda c: "n/a" if c is None else f"{c:.1f}%"  # noqa: E731  (means only: no CV)
    ws = [(f"R - T at t={times[i]:g}", mr[i] - mt[i], f"R mean {mr[i]:.3f}, T mean {mt[i]:.3f}, "
                                          f"CV R {cv(cvr[i])}, CV T {cv(cvt[i])}") for i in use]
    if len(test) == 1 or len(ref) == 1:
        notes.append(f"Mean profiles only: the CV rules (<= {early_cv:g}% at {EARLY[early]}, <= {late_cv:g}% "
                     "after) cannot be checked; f2 assumes they hold.")
    ws += [("points used", len(use), RULES[rule][2]),
           ("sum of squared differences", ssd, ""), ("f2", val, f"similar when >= {limit:g}")]
    if alt:
        ws.append((f"f2, other FDA reading ({alt[0]})", "n/a" if alt[2] is None else alt[2],
                   f"points {', '.join(f'{times[i]:g}' for i in alt[1])}" +
                   (" (fewer than 3: no f2)" if alt[2] is None else "")))
    data = [{"product": p, "unit": u, "time": times[i], "value": vals[i]}
            for p, prof in (("T", test), ("R", ref)) for u, vals in prof.items() for i in range(len(times))]
    steps = ["Average the units of each product at every time point; compute the CV.",
             f"Keep the points after time 0 under the rule '{RULES[rule][2]}' "
             f"({len(use)} points: {', '.join(str(times[i]) for i in use)}).",
             "Sum the squared differences of the mean profiles over those points.",
             "f2 = 50 log10(100 / sqrt(1 + sum / n)).",
             f"Check the CVs (<= {early_cv:g}% at {EARLY[early]}, <= {late_cv:g}% at the others); "
             f"similar when f2 >= {limit:g} "
             "and the CVs allow f2."]
    return Result(method=f"Dissolution similarity factor f2 ({rule} time-point rule)", passed=val >= limit and not cv_breach,
                  summary={"f2": val, "time_points": [times[i] for i in use], "similar": val >= limit, "rule": rule,
                           **({"f2_other_reading": alt[2], "other_reading": alt[0]} if alt else {})},
                  worksheet=ws, notes=notes,
                  criterion=f"Similar when f2 >= {limit:g} (here {val:.2f}) and the variability allows f2.",
                  references=REFERENCES,
                  settings={"85% rule": RULES[rule][2], "f2 limit": limit, f"early points (CV limit {early_cv:g}%)": EARLY[early],
                            "CV limit early %": early_cv, "CV limit later %": late_cv,
                            "units T": len(test), "units R": len(ref)},
                  procedure=steps, formulas=FORMULAS, data=data,
                  reproduce={"Excel": EXCEL.format(n1=len(use) + 1, n=len(use))},
                  module="pillot/be_calc/f2.py")
