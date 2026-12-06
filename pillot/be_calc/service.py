"""
service.py — Pill-ot Stats' one entry to the method library (owner, 2026-11-07, S3).

The Stats app (`webapp/stats/backend/app.py`) calls only this module; this module calls the
tested methods. It adds what a product needs around them and nothing that changes a number:

    catalogue()             every method, its mode (analyse / plan), its label, and its inputs,
                            each with a default, the reason for it (K19) and the four-line
                            explanation behind its info icon (E9); the acceptance criteria are
                            a separate step (E5), with what cannot be changed listed as fixed
    card(method, data, ..)  read the user's table and propose which column is which (intake)
    run(method, request)    validate the settings, run the method, label the result, build
                            the report; an adjusted run also returns the standard result (K8);
                            several endpoints in one upload run one by one, with one report (E8)

Labels (K7, S8): *tested* (reproduces two published references), *checked* (agrees with
independent software or simulation, not yet two published references), *adjusted* (a
tested or checked method with declared changes; the standard result is shown beside).

Nothing is stored (K5, S7): the data arrives with each call, is used in memory and dropped.
This module never logs, prints or writes a file; `eval/eval_stats_app_v1_0.py` checks it.
"""
from __future__ import annotations

import base64
from pathlib import Path

from . import intake
from .abe import abe
from .bootf2 import SEED as BOOT_SEED
from .bootf2 import boot_f2
from .clinical import diff_rates
from .describe import drop_key, plain_statistics
from .explain import explain_for
from .f2 import f2
from .mixed import mixed_abe
from .pbe import pbe
from .emd import emd_pbe
from .ivrt import ivrt
from .langmuir import langmuir
from .ratio import ratio_of_means
from . import catalogue as _catalogue
from .power import DESIGN_NAMES as ABE_DESIGNS
from .power import sample_size_abe
from .power_scaled import DESIGN_NAMES as SCALED_DESIGNS
from .power_scaled import SEED as SIM_SEED
from .power_scaled import sample_size_scaled
from .report import DISCLAIMER, DISCLAIMER_LEAD, VERDICT, data_csv, to_dict, to_markdown
from .rsabe import nti, rsabe

STATS_VERSION = "0.3.0"

LABELS = {
    "tested": "Tested: reproduces at least two published references (named under \"About this method\").",
    "checked": "Checked: agrees with independent software or simulation, but not yet with two published "
               "references.",
    "adjusted": "Adjusted: the method with the changes listed below; the standard result is shown beside it.",
}


def _in(name, label, default, reason, kind="number", *, choices=None, lo=None, hi=None, adjusts=False,
        required=False, step="settings"):
    return {"name": name, "label": label, "default": default, "reason": reason, "kind": kind,
            "choices": choices, "min": lo, "max": hi, "adjusts": adjusts, "required": required, "step": step}


LOGGED = _in("already_log", "The values are already natural logs", False,
             "The method takes the logs itself. Tick this only when the column holds ln values.", "bool")
ALPHA = _in("alpha", "Alpha (one-sided, each of the two tests)", 0.05,
            "FDA and EMA: two one-sided tests at 5%, which is the 90% confidence interval.", lo=0.001, hi=0.2,
            adjusts=True, step="criteria")
LOWER = _in("lower", "Lower limit of the T/R ratio", 0.80,
            "FDA and EMA ABE limits are 80.00-125.00%. Other limits are an adjustment.", lo=0.5, hi=0.99,
            adjusts=True, step="criteria")
UPPER = _in("upper", "Upper limit of the T/R ratio", 1.25, "FDA and EMA ABE limits are 80.00-125.00%.",
            lo=1.01, hi=2.0, adjusts=True, step="criteria")
JUSTIFY = _in("justification", "Justification", "",
              "Needed for a limit other than the common ones; printed in the report.", "text", step="criteria")
ABE_PRESETS = [{"label": "80.00-125.00%", "set": {"lower": 0.80, "upper": 1.25}},
               {"label": "90.00-111.11%", "set": {"lower": 0.90, "upper": 1.1111}},
               {"label": "85.00-117.65%", "set": {"lower": 0.85, "upper": 1.1765}},
               {"label": "75.00-133.33%", "set": {"lower": 0.75, "upper": 1.3333}}]
PBE_PRESETS = [{"label": "0.90 / 1.11", "set": {"limit": 1.11}}, {"label": "0.85 / 1.176", "set": {"limit": 1.176}},
               {"label": "0.80 / 1.25", "set": {"limit": 1.25}}, {"label": "0.75 / 1.333", "set": {"limit": 1.333}}]
_NOT_CHANGED = "FDA's method is deliberately narrow, so it is not changeable here."
FIXED_RSABE = [{"label": "Regulatory constant σW0", "value": "0.25", "reason": _NOT_CHANGED},
               {"label": "θ", "value": "(ln 1.25 / 0.25)² = 0.7967", "reason": _NOT_CHANGED},
               {"label": "s_WR cut-off for scaling", "value": "0.294", "reason": "Below it, FDA's mixed model with 80.00-125.00%."},
               {"label": "Point estimate", "value": "0.80-1.25", "reason": _NOT_CHANGED},
               {"label": "Upper bound", "value": "95%, must be ≤ 0", "reason": _NOT_CHANGED}]
FIXED_NTI = [{"label": "Regulatory constant σW0", "value": "0.10", "reason": _NOT_CHANGED},
             {"label": "θ", "value": "(ln 1.11111 / 0.10)² = 1.1101", "reason": _NOT_CHANGED},
             {"label": "Upper bound", "value": "95%, must be ≤ 0", "reason": _NOT_CHANGED},
             {"label": "Unscaled ABE", "value": "80.00-125.00%", "reason": "All three NTI criteria must be met."},
             {"label": "s_WT / s_WR, upper 90% limit", "value": "≤ 2.5", "reason": "All three NTI criteria must be met."}]
EXCLUDE = _in("exclude", "Subjects to exclude, each with a reason", [],
              "Every exclusion needs a stated reason. The result is then adjusted and the standard result, "
              "with every subject, is shown beside it.", "exclusions", adjusts=True)
F2_AGENCY = _in("agency", "Agency rules", "FDA",
                "Sets which time points count (the 85% rule): EMA stops at the first point where either mean "
                "is > 85%; FDA keeps one point after both reach 85%; WHO one point after the reference "
                "reaches 85%.", "choice",
                choices=["FDA", "EMA", "WHO"])
F2_EARLY = {**_in("early", "Early points (CV limit 20%)", "15",
                     "Which points may have a CV up to 20% (the others 10%). The default follows the agency: "
                     "EMA every point up to 10 min (Q&A, reflection paper, ICH M9); FDA up to 15 min (1997: "
                     "'earlier time points (e.g., 15 minutes)'); WHO up to 10 min (TRS 1003 Annex 6). The first "
                     "point is always early. For modified release, where the first point is hours in, "
                     "'first' is the meaningful choice. "
                     "Another choice than the agency's is an adjustment.", "choice",
                     choices=["first", "10", "15"], adjusts=True),
            "default_by": ["agency", {"EMA": "10", "FDA": "15", "WHO": "10"}]}
F2_READING = _in("fda_reading", "FDA 85% rule reading", "both",
                 "FDA's 1997 sentence reads two ways. 'Both reach 85%' is the conventional reading and the "
                 "default; 'either reaches 85%' is always shown beside it. Used only with FDA rules.", "choice",
                 choices=["both", "either"], adjusts=True)

METHODS = {
    "abe": {"mode": "analyse", "name": "Average bioequivalence (ABE), fixed-effects ANOVA", "label": "tested",
            "roles": "abe", "psg": ["abe"], "inputs": [LOGGED, EXCLUDE, ALPHA, LOWER, UPPER, JUSTIFY],
            "presets": ABE_PRESETS, "limit_keys": ["lower", "upper"],
            "about": "2x2 crossover, or a replicate design analysed as EMA's Method A."},
    "mixed": {"mode": "analyse", "name": "Average bioequivalence, FDA mixed model (replicate designs)",
              "label": "tested", "roles": "mixed", "psg": ["abe"], "inputs": [LOGGED, EXCLUDE, ALPHA, LOWER, UPPER, JUSTIFY],
              "presets": ABE_PRESETS, "limit_keys": ["lower", "upper"],
              "about": "FDA's PROC MIXED model for partial and full replicate designs."},
    "rsabe": {"mode": "analyse", "name": "Reference-scaled ABE for highly variable drugs (FDA)", "label": "tested",
              "roles": "rsabe", "psg": ["scaled_abe"], "inputs": [LOGGED, EXCLUDE], "fixed": FIXED_RSABE,
              "about": "FDA's RSABE: partial (TRR/RTR/RRT) or full (TRTR/RTRT) replicate."},
    "nti": {"mode": "analyse", "name": "Reference-scaled ABE for narrow therapeutic index drugs (FDA)",
            "label": "checked", "roles": "nti", "psg": ["nti_scaled_abe"], "inputs": [LOGGED, EXCLUDE], "fixed": FIXED_NTI,
            "about": "FDA's NTI method, fully replicate TRTR/RTRT, with the s_WT/s_WR comparison."},
    "pbe": {"mode": "analyse", "name": "Population bioequivalence (PBE), in vitro", "label": "tested",
            "roles": "pbe", "psg": ["pbe"],
            "inputs": [LOGGED, _in("one_sided", "Modified one-sided PBE", False,
                                   "The fluticasone propionate nasal spray PSG (020121) uses a one-sided form for "
                                   "drug in small particles; the others use the criterion of the budesonide PSG "
                                   "(020929).", "bool"),
                       _in("limit", "Average BE limit (upper; the lower is its inverse)", 1.11,
                           "FDA: the ratio of geometric means within 0.90 and 1.11. Another limit is an adjustment and "
                           "θP is recalculated.", lo=1.01, hi=2.0, adjusts=True, step="criteria"),
                       _in("epsilon", "Allowance for the variance term (ε)", 0.01,
                           "FDA: 0.01, which may be adjusted depending on the average BE limit, after further "
                           "communication with the Agency. Another value is an adjustment.", lo=0.0, hi=0.2, adjusts=True,
                           step="criteria"),
                       JUSTIFY],
            "presets": PBE_PRESETS, "limit_keys": ["limit"],
            "fixed": [{"label": "Scaling variance σ0²", "value": "0.01", "reason": "FDA's regulatory constant; it stays."},
                      {"label": "Upper bound", "value": "95%, must be ≤ 0", "reason": "Alpha is not changeable for PBE."}],
            "about": "FDA's linearized criterion, containers within batches, life stages within containers."},
    "f2": {"mode": "analyse", "name": "Dissolution similarity factor f2", "label": "tested", "roles": "f2",
           "psg": ["f2"], "inputs": [F2_AGENCY, F2_READING, F2_EARLY,
                                     _in("limit", "f2 must be at least", 50.0, "FDA, EMA and WHO: 50.", lo=1.0, hi=99.0,
                                         adjusts=True, step="criteria"),
                                     _in("early_cv", "CV limit at the early points (%)", 20.0, "FDA, EMA and WHO: 20%.",
                                         lo=1.0, hi=100.0, adjusts=True, step="criteria"),
                                     _in("late_cv", "CV limit at the other points (%)", 10.0, "FDA, EMA and WHO: 10%.",
                                         lo=1.0, hi=100.0, adjusts=True, step="criteria"),
                                     JUSTIFY],
           "presets": [], "limit_keys": ["limit"],
           "about": "Mean profiles over the time points the agency's 85% rule keeps; similar when f2 >= 50."},
    "bootf2": {"mode": "analyse", "name": "Bootstrap f2, 90% confidence interval (EMA Q&A 3.11)",
               "label": "tested", "roles": "f2", "psg": ["f2"],
               "inputs": [{**F2_AGENCY, "default": "EMA", "adjusts": True,
                           "reason": "Bootstrap f2 is EMA's method (Q&A 3.11): time points up to the first where "
                                     "either mean is > 85%. Other agencies' time points are an adjustment."},
                          F2_READING,
                          _in("B", "Bootstrap samples", 10000,
                              "EMA asks for at least 5,000; more samples make the limits more stable.", lo=5000,
                              hi=50000),
                          _in("seed", "Random seed", BOOT_SEED,
                              "Report it: the same seed gives the same interval.", lo=0, hi=2 ** 32 - 1),
                          _in("quantile_type", "Percentile definition (Hyndman & Fan type)", 7,
                              "EMA accepts any of the nine types; 7 is the R and numpy default. All nine are "
                              "reported; the protocol should name one.", "choice", choices=list(range(1, 10))),
                          _in("statistic", "Statistic", "expected",
                              "EMA asks for the expected f2; the estimated f2 is an adjustment.", "choice",
                              choices=["expected", "estimated"], adjusts=True),
                          _in("limit", "Lower limit of the interval must be at least", 50.0, "EMA: 50.", lo=1.0, hi=99.0,
                              adjusts=True, step="criteria"),
                          _in("level", "Confidence level", 0.90, "EMA: 90%.", lo=0.5, hi=0.99, adjusts=True,
                              step="criteria"),
                          JUSTIFY],
               "presets": [], "limit_keys": ["limit"],
               "about": "When the CVs are too high for f2: resample whole unit profiles; similar when the lower "
                        "90% limit is >= 50."},
    "clinical": {"mode": "analyse", "name": "Clinical endpoint BE, difference in success rates",
                 "label": "tested", "roles": None, "psg": ["clinical"],
                 "inputs": [_in("c_t", "Test: successes", None, "Patients with success on the test product.",
                                lo=0, required=True),
                            _in("n_t", "Test: patients", None, "Patients in the analysis population, test.",
                                lo=1, required=True),
                            _in("c_r", "Reference: successes", None, "Patients with success on the reference.",
                                lo=0, required=True),
                            _in("n_r", "Reference: patients", None, "Patients in the analysis population, "
                                "reference.", lo=1, required=True),
                            _in("margin", "Equivalence margin", 0.20,
                                "FDA's PSGs: the 90% CI of the difference within -0.20 to +0.20.", lo=0.01, hi=0.5,
                                adjusts=True, step="criteria"),
                            _in("z", "z (width of the interval)", 1.645, "FDA prints 1.645, which is the 90% interval.",
                                lo=1.0, hi=3.5, adjusts=True, step="criteria"),
                            _in("yates", "Yates' continuity correction", True, "FDA's PSGs apply it.", "bool", adjusts=True,
                                step="criteria"),
                            JUSTIFY],
                 "presets": [], "limit_keys": ["margin"],
                 "about": "FDA's PSG formula: 90% CI with Yates' correction. Superiority to placebo is not "
                          "computed."},
    "ratio": {"mode": "analyse", "name": "Ratio of means (point estimate or interval)", "label": "checked", "roles": "ratio",
              "psg": [],
              "inputs": [LOGGED,
                         _in("scale", "Ratio of", "geometric", "FDA's PSGs ask for the geometric mean for plume geometry.",
                             "choice", choices=["geometric", "arithmetic"], adjusts=True),
                         _in("variances", "Variances", "unequal", "Unequal is the default: no equal spread is assumed.",
                             "choice", choices=["unequal", "equal"]),
                         _in("decision", "What must be within the limits", "point",
                             "FDA's PSGs: the point estimate for plume geometry.", "choice", choices=["point", "interval"],
                             adjusts=True, step="criteria"),
                         {**LOWER, "default": 0.90, "reason": "FDA's PSGs for plume geometry: 90-111%."},
                         {**UPPER, "default": 1.11, "reason": "FDA's PSGs for plume geometry: 90-111%."},
                         _in("level", "Confidence level", 0.90, "90% by default; 95% or another level can be chosen.", lo=0.5,
                             hi=0.99, adjusts=True, step="criteria"),
                         JUSTIFY],
              "presets": [{"label": "0.90 / 1.11", "set": {"lower": 0.90, "upper": 1.11}},
                          {"label": "0.85 / 1.176", "set": {"lower": 0.85, "upper": 1.176}},
                          {"label": "0.80 / 1.25", "set": {"lower": 0.80, "upper": 1.25}},
                          {"label": "0.75 / 1.333", "set": {"lower": 0.75, "upper": 1.333}}],
              "limit_keys": ["lower", "upper"],
              "about": "T/R ratio of geometric or arithmetic means of independent units, as for plume geometry: 90-111%."},
    "langmuir": {"mode": "analyse", "name": "Equilibrium binding, Langmuir k1 and k2", "label": "checked", "roles": "langmuir",
                 "psg": [],
                 "inputs": [_in("fit", "How k1 and k2 are fitted", "linear",
                                "FDA's protocol: the plot of Ceq/(x/m) against Ceq; a nonlinear regression is also named.",
                                "choice", choices=["linear", "nonlinear"]),
                            _in("scale", "Ratio of", "geometric",
                                "FDA's statistics guidance bases in vitro BE metrics on the log scale; the PSGs do not say, so "
                                "arithmetic means (Fieller's interval, as FDA's own binding study used) are offered and are not "
                                "an adjustment.", "choice",
                                choices=["geometric", "arithmetic"]),
                            _in("variances", "Variances", "unequal", "Unequal is the default: no equal spread is assumed.",
                                "choice", choices=["unequal", "equal"]),
                            _in("decision", "What must be within the limits", "interval",
                                "FDA: the 90% confidence interval of the k2 ratio. 'none' reports the interval without a verdict, "
                                "as where a PSG states no limits.", "choice", choices=["interval", "point", "none"],
                                adjusts=True, step="criteria"),
                            {**LOWER, "default": 0.80, "reason": "FDA's binding PSGs: 80-120% for k2."},
                            {**UPPER, "default": 1.20, "reason": "FDA's binding PSGs: 80-120% for k2."},
                            _in("level", "Confidence level", 0.90, "FDA: 90%.", lo=0.5, hi=0.99, adjusts=True, step="criteria"),
                            JUSTIFY],
                 "presets": [{"label": "80.00-120.00%", "set": {"lower": 0.80, "upper": 1.20}},
                             {"label": "90.00-110.00% (EMA ±10%)", "set": {"lower": 0.90, "upper": 1.10}},
                             {"label": "80.00-125.00%", "set": {"lower": 0.80, "upper": 1.25}},
                             {"label": "90.00-111.11%", "set": {"lower": 0.90, "upper": 1.1111}}],
                 "limit_keys": ["lower", "upper"],
                 "about": "k1 and k2 per replicate set from the binding data; the 90% CI of the T/R ratio of k2, and the "
                          "T/R ratio of k1."},
    "ivrt": {"mode": "analyse", "name": "In vitro release test (IVRT), USP <1724>", "label": "checked", "roles": "ivrt", "psg": [],
             "inputs": [{**LOWER, "default": 0.75, "reason": "SUPAC-SS and USP <1724>: 75% to 133.33%.", "lo": 0.5},
                        {**UPPER, "default": 1.3333, "reason": "SUPAC-SS and USP <1724>: 75% to 133.33%."},
                        JUSTIFY],
             "presets": [{"label": "75.00-133.33%", "set": {"lower": 0.75, "upper": 1.3333}}],
             "limit_keys": ["lower", "upper"],
             "fixed": [{"label": "Interval", "value": "90%, the ordered T/R slope ratios at the exact Mann-Whitney ranks",
                        "reason": "SUPAC-SS and USP <1724>: 8th and 29th of 36 at the first stage, 110th and 215th of 324 at the second."},
                       {"label": "Stages", "value": "6 slopes each, then 18 in all", "reason": "The second stage runs only when the first fails."}],
             "about": "Release rates per diffusion cell (or from the release data), all T/R ratios, the 90% interval at the exact "
                      "Mann-Whitney ranks, within 75-133.33%; a second stage when the first fails."},
    "emd": {"mode": "analyse", "name": "Size distribution profiles: earth mover's distance, then PBE", "label": "checked",
            "roles": "emd", "psg": [],
            "inputs": [_in("one_sided", "Modified one-sided PBE", False,
                           "FDA points to the standard PBE. The modified one-sided form (FDA's statistics guidance, Appendix E) "
                           "does not count it against the test when its profiles sit closer to the reference centre; it is an "
                           "adjustment here.", "bool", adjusts=True),
                       _in("locations", "Bin locations", "log",
                           "Hu et al. 2018 (FDA) found log-scaled sizes more sensitive to differences in shape; FDA's PSGs do "
                           "not say.", "choice", choices=["log", "linear"]),
                       _in("limit", "Average BE limit inside PBE (upper; the lower is its inverse)", 1.11,
                           "PBE as in the budesonide PSG: 0.90 and 1.11. Another limit is an adjustment and θP is "
                           "recalculated.", lo=1.01, hi=2.0, adjusts=True, step="criteria"),
                       _in("epsilon", "Allowance for the variance term (ε)", 0.01,
                           "PBE as in the budesonide PSG: 0.01. Another value is an adjustment.", lo=0.0, hi=0.2,
                           adjusts=True, step="criteria"),
                       JUSTIFY],
            "presets": PBE_PRESETS, "limit_keys": ["limit"],
            "fixed": [{"label": "Scaling variance σ0²", "value": "0.01", "reason": "FDA's regulatory constant; it stays."},
                      {"label": "Upper bound", "value": "95%, must be ≤ 0", "reason": "Alpha is not changeable for PBE."}],
            "about": "For a distribution that may have more than one peak: the distance of each sample's profile to the "
                     "reference centre, then PBE between test and reference distances."},
    "plan_abe": {"mode": "plan", "name": "Sample size for ABE (exact power)", "label": "tested", "roles": None,
                 "psg": ["abe"],
                 "inputs": [_in("cv", "CV (as a fraction, e.g. 0.30)", None,
                                "Within-subject CV for crossover and replicate designs; total CV for parallel "
                                "groups. From a pilot, the literature or the reference's label.", lo=0.01, hi=3,
                                required=True),
                            _in("gmr", "Expected T/R ratio", 0.95,
                                "A 5% difference is the usual planning assumption.", lo=0.8, hi=1.25),
                            _in("target", "Target power", 0.80, "80% is the usual minimum; 90% is common.",
                                lo=0.5, hi=0.99),
                            _in("design", "Design", "2x2", "The design the PSG asks for.", "choice",
                                choices=list(ABE_DESIGNS)),
                            _in("agency", "Agency", "FDA",
                                "Changes only the replicate-design df: FDA n - 2; EMA Method A 3n - 4 or 2n - 3.",
                                "choice", choices=["FDA", "EMA"]),
                            _in("dropout", "Expected dropout (fraction)", 0.0,
                                "Subjects to dose = evaluable / (1 - dropout).", lo=0, hi=0.5),
                            ALPHA, LOWER, UPPER],
                 "presets": ABE_PRESETS,
                 "about": "Smallest total n with power >= target, and how n moves with the CV and the ratio."},
    "plan_rsabe": {"mode": "plan", "name": "Sample size for RSABE (by simulation)", "label": "checked",
                   "roles": None, "psg": ["scaled_abe"], "inputs": None},
    "plan_nti": {"mode": "plan", "name": "Sample size for NTI reference-scaled ABE (by simulation)",
                 "label": "checked", "roles": None, "psg": ["nti_scaled_abe"], "inputs": None},
}


def _scaled_inputs(method):
    rs = method == "rsabe"
    return [_in("cv_wr", "Reference within-subject CV (fraction)", None,
                "From a pilot, the literature or an earlier replicate study.", lo=0.01, hi=3, required=True),
            _in("gmr", "Expected T/R ratio", 0.90 if rs else 0.95,
                ("Highly variable drugs: a 10% difference is a cautious planning choice." if rs else
                 "NTI drugs: a 5% difference is the usual planning assumption."), lo=0.8, hi=1.25),
            _in("cv_wt", "Test within-subject CV (fraction)", None,
                "Left empty, the test is assumed as variable as the reference.", lo=0.01, hi=3),
            _in("design", "Design", "2x3x3" if rs else "2x2x4",
                "The PSG's design." + ("" if rs else " NTI needs the full replicate."), "choice",
                choices=list(SCALED_DESIGNS) if rs else ["2x2x4"]),
            _in("target", "Target power", 0.80, "80% is the usual minimum; 90% is common.", lo=0.5, hi=0.99),
            _in("dropout", "Expected dropout (fraction)", 0.0, "Subjects to dose = evaluable / (1 - dropout).",
                lo=0, hi=0.5),
            _in("nsims", "Simulated studies", 100000,
                "100,000 gives a Monte Carlo SE of about 0.1% on the power.", lo=10000, hi=200000),
            _in("seed", "Random seed", SIM_SEED, "The same seed gives the same power.", lo=0, hi=2 ** 32 - 1)]


METHODS["plan_rsabe"].update(inputs=_scaled_inputs("rsabe"), fixed=FIXED_RSABE)
METHODS["plan_nti"].update(inputs=_scaled_inputs("nti"), fixed=FIXED_NTI)
for _id, _m in METHODS.items():
    _m.setdefault("about", "Simulates FDA's decision on many studies, as FDA sized these designs.")
    _m.setdefault("fixed", [])
    _m.setdefault("presets", [])
    _m["inputs"] = [{**_i, "explain": explain_for(_id, _i["name"])} for _i in _m["inputs"]]

# The method sheets (owner, 2026-11-07: "Pill-ot Stats is an expert"): for each method what it
# answers, when to use it, how it works, its assumptions, the choices made here, the options
# and alternatives, and every source with what it supports and where it is held. The page
# shows them; a later chat reads them. `REFERENCES.md` is the library they cite.
SHEETS_DIR = Path(__file__).with_name("sheets")
SHEET_FILE = {"plan_rsabe": "plan_scaled", "plan_nti": "plan_scaled"}
for _id, _m in METHODS.items():
    _m["sheet"] = (SHEETS_DIR / f"{SHEET_FILE.get(_id, _id)}.md").read_text(encoding="utf-8")
REFERENCE_LIBRARY = (SHEETS_DIR / "REFERENCES.md").read_text(encoding="utf-8")


# Example data per method: a published reference dataset (as used by the checks, in
# eval/calc/samples/) and the settings it needs. The app reads the file; this is data only.
EXAMPLES = {
    "abe": ("abe_2x2_dataset_A.csv", {}, "Schütz, Labes & Fuglsang 2014, dataset A (2x2)", "https://doi.org/10.1208/s12248-014-9661-0"),
    "mixed": ("mixed_fda_ema_set_I.csv", {"already_log": True}, "EMA dataset I (full replicate, ln values), as published in Schütz et al. 2020", "https://doi.org/10.1208/s12248-020-0427-6"),
    "rsabe": ("rsabe_ema_set_I.csv", {}, "EMA dataset I (full replicate), as published in Schütz et al. 2020", "https://doi.org/10.1208/s12248-020-0427-6"),
    "nti": ("nti_DS05.csv", {}, "Schütz et al. 2020, dataset DS05 (full replicate)", "https://doi.org/10.1208/s12248-020-0427-6"),
    "pbe": ("pbe_020929_example.csv", {"already_log": True}, "FDA's worked example, budesonide PSG 020929", "https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020929.pdf"),
    "f2": ("f2_shah1998_test1.csv", {}, "Shah et al. 1998, test batch 1 against the reference", "https://doi.org/10.1023/A:1011976615750"),
    "bootf2": ("f2_shah1998_test1.csv", {}, "Shah et al. 1998, test batch 1 against the reference", "https://doi.org/10.1023/A:1011976615750"),
    "ratio": ("ratio_020929_stage_B.csv", {"already_log": True}, "FDA's worked example, budesonide PSG 020929 (stage B values, used here as example data)", "https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020929.pdf"),
    "langmuir": ("langmuir_simulated_sevelamer.csv", {}, "Simulated data: 12 sets, 8 concentrations, constants near Swearingen et al. 2002, Table 1, pH 7.0", "https://doi.org/10.1016/S0731-7085(02)00007-9"),
    "ivrt": ("ivrt_supacss_example.csv", {}, "FDA's worked example, SUPAC-SS (1997) section VII: six slopes per product", "https://www.fda.gov/media/71141/download"),
    "emd": ("emd_simulated_bimodal.csv", {}, "Simulated data: two-peaked profiles, 3 batches x 10 samples x 3 replicates, design as in Hu et al. 2018", "https://doi.org/10.1208/s12248-018-0212-y"),
    "clinical": (None, {"c_t": 60, "n_t": 100, "c_r": 55, "n_r": 100}, "Illustrative numbers: 60/100 against 55/100", None),
    "plan_abe": (None, {"cv": 0.30}, "Illustrative value: CV 30%", None),
    "plan_rsabe": (None, {"cv_wr": 0.45}, "Illustrative value: CV_WR 45%", None),
    "plan_nti": (None, {"cv_wr": 0.10}, "Illustrative value: CV_WR 10%", None),
}

# Further examples that show a layout the main one does not (owner, 2026-11-15: people prepare their own data from them).
# (id, button label, file, settings, source, link); simulated ones say so.
MORE_EXAMPLES = {
    "abe": [("replicate", "Replicate design", "abe_replicate_DS02_ema.csv", {},
             "EMA dataset II (replicate), as published in Sch\u00fctz et al. 2020", "https://doi.org/10.1208/s12248-020-0427-6")],
    "ratio": [("arithmetic", "Change from baseline (arithmetic means)", "ratio_arithmetic_change.csv", {"scale": "arithmetic"},
               "Simulated data: change from baseline per patient, 60 per product, as for a clinical endpoint ratio", None)],
    "pbe": [("distance", "With two distances and life stages", "pbe_distance_simulated.csv", {},
             "Simulated data: droplet size D50 at 3 and 6 cm, life stages B and E, 3 batches x 10 containers", None)],
    "ivrt": [("release", "Release data in two stages", "ivrt_release_two_stages.csv", {},
              "Simulated data: amount released per area at 7 times, 6 cells per product at stage 1 and 12 more at stage 2", None)],
    "langmuir": [("conditions", "Two pH conditions in one table", "langmuir_two_conditions.csv", {},
                  "Simulated data: binding at pH 4.0 and pH 7.0, 12 sets each, one analysis per condition", None)],
}

# How to lay out the table, in the user's words, shown on the data step.
LAYOUT = {
    "abe": "One row per subject and period: subject, period, treatment (your test and reference codes), sequence if you have it, "
           "and one column per endpoint (AUC, Cmax), as measured. Logs are taken here.",
    "pbe": "One row per container and life stage: product, batch, container, life stage if tested (B, M, E), distance or model "
           "if there are several (one analysis each), and one column per endpoint (e.g. D50, SPAN), as measured.",
    "f2": "One row per unit and time point: product, unit, time and % dissolved. Every unit needs a value at every time point.",
    "ratio": "One row per unit: product, batch and unit if you want them named, and the value. Values below zero are allowed with "
             "arithmetic means, as for a change from baseline.",
    "langmuir": "One row per product, replicate set and concentration: product, set, initial concentration (optional), unbound "
                "concentration at equilibrium (Ceq), condition such as pH if there are several (one analysis each), and the "
                "amount bound per amount of binder (x/m).",
    "emd": "One row per profile and size bin: product, batch, sample, replicate measurement if any, bin size, and the amount in "
           "the bin (e.g. volume %). Every profile needs the same bins, zeros included.",
}
for _k in ("mixed", "rsabe", "nti"):
    LAYOUT[_k] = LAYOUT["abe"]
LAYOUT["bootf2"] = LAYOUT["f2"]
LAYOUT["ivrt"] = ("One row per diffusion cell with its release rate (slope): product, cell and slope; or one row per cell and "
                  "sampling time with the cumulative amount released per area: product, cell, time (hours) and amount. Add a stage "
                  "column (1 or 2) when there is a second stage.")


# ---- the PSG panel (S6, owner 2026-11-07): from the labelled PSG fields only, no model ----
# Knows' index (`data/index/psg_index.json`) is read, never written. Which product a user looks
# at is itself confidential, so the app takes the search in a request body, never in a URL.
PSG_INDEX = Path(__file__).resolve().parents[2] / "data" / "index" / "psg_index.json"
APPROACH_NAMES = {"abe": "Average BE (ABE)", "scaled_abe": "Reference-scaled ABE (RSABE, highly variable drug)",
                  "nti_scaled_abe": "NTI reference-scaled ABE (narrow therapeutic index drug)",
                  "f2": "Dissolution similarity (f2)", "pbe": "Population BE (in vitro)",
                  "clinical": "Clinical endpoint BE"}
FITS = {"abe": {"abe", "mixed", "plan_abe"}, "scaled_abe": {"rsabe", "mixed", "plan_rsabe", "plan_abe"},
        "nti_scaled_abe": {"nti", "plan_nti"}, "f2": {"f2", "bootf2"}, "pbe": {"pbe"}, "clinical": {"clinical"}}
_psg_cache: dict = {}


def _psgs() -> dict:
    if "d" not in _psg_cache:
        try:
            import json
            _psg_cache["d"] = json.loads(PSG_INDEX.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _psg_cache["d"] = {}
    return _psg_cache["d"]


def _approaches(v: dict) -> list:
    out = list(v.get("statistical_approaches") or [])
    if "clinical_endpoint" in (v.get("in_vivo_be_methods") or []):
        out.append("clinical")
    return out


def psg_list() -> list:
    """Every guidance's names, for the search in the browser, which is Knows' own (owner, 2026-11-09). The whole
    list goes out, so nothing about the product a user looks for reaches the server."""
    out = []
    for key, v in _psgs().items():
        epc = v.get("epc") or []
        out.append({"k": key, "d": v.get("active_ingredient", ""), "b": ", ".join(v.get("proprietary_name") or []),
                    "r": v.get("route", ""), "f": v.get("dosage_form", ""), "ac": v.get("atc_class") or "",
                    "ep": (epc[0] if epc else "") if isinstance(epc, list) else str(epc), "dt": v.get("doc_version") or v.get("date_recommended") or ""})
    return out


def psg_facts(key: str) -> dict:
    v = _psgs().get(str(key))
    if v is None:
        raise ValueError(f"no PSG {key!r}" if _psgs() else "the PSG index is not available here")
    ap = _approaches(v)
    return {"key": key, "rld": v.get("rld"), "ingredient": v.get("active_ingredient", ""),
            "brands": v.get("proprietary_name") or [], "form": v.get("dosage_form", ""), "route": v.get("route", ""),
            "url": v.get("url", ""), "date": v.get("doc_version") or v.get("date_recommended", ""),
            "status": v.get("status", ""), "type": v.get("type", ""),
            "approaches": [{"id": a, "name": APPROACH_NAMES.get(a, a)} for a in ap],
            "methods": sorted({m for a in ap for m in FITS.get(a, ())}),
            "class_of_study": v.get("class_of_study") or [], "options": v.get("option_labels") or [],
            "conditions": [c for c in (v.get("study_conditions") or []) if c],
            "tests": v.get("required_tests") or [], "release": v.get("release_class", ""),
            "n_studies": v.get("n_studies")}


def psg_check(method: str, key: str) -> str | None:
    """A plain note when the chosen method is not what this PSG asks for; None when it is."""
    f = psg_facts(key)
    if method in f["methods"] or not f["approaches"]:
        return None
    asks = "; ".join(a["name"] for a in f["approaches"])
    name = f"{f['ingredient']} {f['form'].lower()} (PSG {f['key']})".strip()
    extra = ""
    ids = {a["id"] for a in f["approaches"]}
    if method in ("abe", "plan_abe") and "nti_scaled_abe" in ids:
        extra = " For an NTI drug FDA requires all three NTI criteria; 80-125% alone is not enough."
    elif method in ("abe",) and "scaled_abe" in ids:
        extra = " FDA judges this product by RSABE on a replicate design (its mixed model when s_WR < 0.294)."
    return f"The guidance for {name} asks for: {asks}. {METHODS[method]['name']} is not among them.{extra}"


def catalogue() -> dict:
    return {"version": STATS_VERSION, "labels": LABELS, "disclaimer": DISCLAIMER, "disclaimer_lead": DISCLAIMER_LEAD,
            "disclaimer_rest": DISCLAIMER[len(DISCLAIMER_LEAD):].strip(), "references": REFERENCE_LIBRARY,
            "methods": [{"id": k, **{f: v for f, v in m.items()},
                         "example": {"title": EXAMPLES[k][2], "url": EXAMPLES[k][3]},
                         "more_examples": [{"id": e[0], "label": e[1], "title": e[4], "url": e[5]} for e in MORE_EXAMPLES.get(k, [])],
                         "layout": LAYOUT.get(k, "")} for k, m in METHODS.items()]}


# ---- data in ----------------------------------------------------------------------------

def _raw(req: dict, key: str = "data"):
    """The user's table: pasted text under `data`, or a file's bytes base64-encoded under `data_b64`."""
    if req.get(key + "_b64") is not None:
        try:
            return base64.b64decode(req[key + "_b64"], validate=True)
        except (ValueError, TypeError):
            raise ValueError("the file could not be decoded") from None
    if req.get(key) is None:
        raise ValueError("no data: paste a table or upload a file")
    return str(req[key])


def _method(method: str) -> dict:
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}")
    return METHODS[method]


def card(method: str, req: dict) -> dict:
    """Read the table and propose the column card the user confirms."""
    m = _method(method)
    if not m["roles"]:
        raise ValueError(f"{method} takes numbers in a form, not a table")
    tab = intake.read(_raw(req), req.get("filename"), sheet=req.get("sheet"))
    preview = tab.rows[:5]
    return {"table": {"source": tab.source, "columns": tab.columns, "n_rows": len(tab.rows), "notes": tab.notes,
                      "preview": preview},
            "card": intake.propose(tab, m["roles"])}


# ---- settings -----------------------------------------------------------------------------

def _coerce(spec: dict, v):
    kind = spec["kind"]
    if kind == "bool":
        if not isinstance(v, bool):
            raise ValueError(f"{spec['label']}: yes or no")
        return v
    if kind == "text":
        if not isinstance(v, str) or len(v) > 1000:
            raise ValueError(f"{spec['label']}: text of at most 1,000 characters")
        return v.strip()
    if kind == "choice":
        if v not in spec["choices"]:
            raise ValueError(f"{spec['label']}: one of {', '.join(map(str, spec['choices']))}")
        return v
    if kind == "exclusions":
        if not isinstance(v, list):
            raise ValueError("exclusions are a list of {subject, reason}")
        out = []
        for e in v:
            subj, why = str((e or {}).get("subject", "")).strip(), str((e or {}).get("reason", "")).strip()
            if not subj or not why:
                raise ValueError("every excluded subject needs a subject id and a reason")
            out.append({"subject": subj, "reason": why})
        return out
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{spec['label']}: a number")
    if spec["min"] is not None and v < spec["min"] or spec["max"] is not None and v > spec["max"]:
        raise ValueError(f"{spec['label']}: between {spec['min']} and {spec['max']}")
    return v


def settings_for(method: str, given: dict | None, fda: dict | None = None) -> tuple[dict, list]:
    """Every input's value (the user's or the default) and the adjustments made. With `fda`, the criteria
    FDA states for this catalogue row are the defaults, so using them is no adjustment."""
    fixed = (fda or {}).get("criteria", {})
    m = _method(method)
    given = dict(given or {})
    specs = {s["name"]: s for s in m["inputs"]}
    unknown = set(given) - set(specs)
    if unknown:
        raise ValueError(f"unknown setting(s) for {method}: {', '.join(sorted(unknown))}")
    out, changes = {}, []
    for name, spec in specs.items():
        v = given.get(name)
        default = spec["default"]
        if spec.get("default_by"):                    # the default follows another setting (the agency)
            by, table = spec["default_by"]
            default = table[out[by]]
        default = fixed.get(name, default)
        if v is None:
            if spec["required"]:
                raise ValueError(f"{spec['label']} is needed: {spec['reason']}")
            out[name] = default
            continue
        v = _coerce(spec, v)
        if spec["kind"] == "number" and isinstance(spec["default"], int) and not isinstance(spec["default"], bool):
            if int(v) != v:
                raise ValueError(f"{spec['label']}: a whole number")
            v = int(v)
        out[name] = v
        if spec["adjusts"] and v != default:
            if name == "scale" and fda and not fda["scale_stated"]:
                continue                      # FDA does not say, so neither scale departs from it
            if name == "fda_reading" and out.get("agency", given.get("agency", "FDA")) != "FDA":
                continue                      # the reading only applies under FDA rules
            if name == "exclude":
                changes += [f"subject {e['subject']} excluded: {e['reason']}" for e in v]
            else:
                changes.append(f"{spec['label']}: {v} instead of {default}")
    for name in ("c_t", "n_t", "c_r", "n_r"):
        if name in out and int(out[name]) != out[name]:
            raise ValueError(f"{specs[name]['label']}: a whole number")
    if _needs_justification(m, specs, out, fixed) and not out.get("justification"):
        raise ValueError("A limit other than the common ones needs a justification: write it under the criteria.")
    if changes and out.get("justification"):
        changes.append(f"Justification: {out['justification']}")
    return out, changes


def _needs_justification(m: dict, specs: dict, s: dict, fixed: dict | None = None) -> bool:
    """A changed acceptance limit that is not one of the common ones (owner, 2026-11-08, C1). A Plan is
    a what-if: it asks for none."""
    keys = m.get("limit_keys")
    if m["mode"] != "analyse" or not keys or all(s[k] == (fixed or {}).get(k, specs[k]["default"]) for k in keys):
        return False
    return not any(all(abs(p["set"][k] - s[k]) < 1e-9 for k in keys) for p in m["presets"])


# ---- running ------------------------------------------------------------------------------

def _rows(method: str, req: dict) -> list:
    tab = intake.read(_raw(req), req.get("filename"), sheet=req.get("sheet"))
    cols = req.get("columns")
    if not cols:
        raise ValueError("confirm the column card first")
    rows = intake.apply(tab, cols, req.get("codes"), value=req.get("value"))
    if req.get("_split") is not None:                     # one analysis per distance, model and profile, or condition
        role = SPLIT_ROLE[method]
        rows = [r for r in rows if str(r.get(role, "")).strip() == req["_split"]]
    return rows


SPLIT_ROLE = {"pbe": "distance", "langmuir": "condition"}


def _splits(method: str, req: dict) -> list:
    """The distinct values of the distance (PBE) or condition (binding) column, numbers in numeric order; none when
    one analysis is enough."""
    col = (req.get("columns") or {}).get(SPLIT_ROLE.get(method, ""))
    if method not in SPLIT_ROLE or not col:
        return []
    tab = intake.read(_raw(req), req.get("filename"), sheet=req.get("sheet"))
    if col not in tab.columns:
        raise ValueError(f"no column {col!r}")
    vals = [v.strip() for v in tab.column(col)]
    if any(not v or v.upper() in intake.MISSING for v in vals):
        raise ValueError(f"every row needs a value in the column {col}")

    def order(v):
        try:
            return (0, float(v), "")
        except ValueError:
            return (1, 0.0, v)
    uniq = sorted(set(vals), key=order)
    return uniq if len(uniq) > 1 else []


def _f2_rule(s: dict) -> str:
    if s["agency"] != "FDA":
        return s["agency"]
    return "FDA" if s["fda_reading"] == "both" else "FDA-either"


def _compute(method: str, s: dict, rows: list | None):
    if method in ("abe", "mixed", "rsabe", "nti"):
        drop = {e["subject"] for e in s["exclude"]}
        missing = drop - {str(r["subject"]) for r in rows}
        if missing:
            raise ValueError(f"no subject {', '.join(sorted(missing))} in the data")
        use = [r for r in rows if str(r["subject"]) not in drop]
        kw = {"log": not s["already_log"]}
        if method in ("abe", "mixed"):
            kw.update(alpha=s["alpha"], limits=(s["lower"], s["upper"]))
        res = {"abe": abe, "mixed": mixed_abe, "rsabe": rsabe, "nti": nti}[method](use, **kw)
        for e in s["exclude"]:
            res.excluded.append((f"subject {e['subject']}", f"excluded by the user: {e['reason']}"))
        return res
    if method == "ratio":
        return ratio_of_means(rows, log=not s["already_log"], scale=s["scale"], variances=s["variances"], decision=s["decision"],
                              level=s["level"], limits=(s["lower"], s["upper"]))
    if method == "ivrt":
        return ivrt(rows, limits=(s["lower"], s["upper"]))
    if method == "emd":
        return emd_pbe(rows, locations=s["locations"], limit=s["limit"], epsilon=s["epsilon"], one_sided=s["one_sided"])
    if method == "langmuir":
        return langmuir(rows, fit=s["fit"], scale=s["scale"], variances=s["variances"], decision=s["decision"],
                        level=s["level"], limits=(s["lower"], s["upper"]))
    if method == "pbe":
        return pbe(rows, log=not s["already_log"], one_sided=s["one_sided"], limit=s["limit"], epsilon=s["epsilon"])
    if method in ("f2", "bootf2"):
        times, test, ref = intake.f2_profiles(rows)
        if method == "f2":
            return f2(times, test, ref, rule=_f2_rule(s), early=s["early"] if s["early"] == "first" else int(s["early"]),
                      limit=s["limit"], early_cv=s["early_cv"], late_cv=s["late_cv"])
        return boot_f2(times, test, ref, B=s["B"], seed=s["seed"], quantile_type=s["quantile_type"],
                       statistic=s["statistic"], rule=_f2_rule(s), limit=s["limit"], level=s["level"])
    if method == "clinical":
        return diff_rates(int(s["c_t"]), int(s["n_t"]), int(s["c_r"]), int(s["n_r"]), margin=s["margin"], z=s["z"],
                          yates=s["yates"])
    if method == "plan_abe":
        return sample_size_abe(s["cv"], s["gmr"], target=s["target"], design=s["design"], agency=s["agency"],
                               alpha=s["alpha"], limits=(s["lower"], s["upper"]), dropout=s["dropout"])
    if method in ("plan_rsabe", "plan_nti"):
        return sample_size_scaled(method[5:], s["cv_wr"], s["gmr"], target=s["target"], cv_wt=s["cv_wt"],
                                  design=s["design"], dropout=s["dropout"], nsims=s["nsims"], seed=s["seed"])
    raise ValueError(f"unknown method {method!r}")


def label_for(method: str, s: dict, changes: list) -> str:
    if changes:
        return "adjusted"
    if method == "plan_abe" and not (s["design"] == "2x2" or (s["design"] == "2x2x4" and s["agency"] == "FDA")):
        return "checked"                      # power.py: only these cells reproduce Davit 2012 Table I
    return METHODS[method]["label"]


def _verdict(res) -> str:
    return VERDICT[res.passed] or "No verdict"


# Criteria FDA states for catalogue rows run through the ratio method (F7). Held here, not sent by the browser, so the label
# "adjusted" cannot be avoided by naming a limit. scale_stated False: FDA does not say arithmetic or geometric.
_RATIO_8125 = {"lower": 0.80, "upper": 1.25, "decision": "interval"}
FDA_CRITERIA = {
    "BIND.K2": {"criteria": {"lower": 0.80, "upper": 1.20, "decision": "interval"}, "scale_stated": False, "says": "90% CI of the T/R ratio of k2 within 80% to 120%"},
    "BIND.K2.NL": {"criteria": {"decision": "none"}, "scale_stated": False, "says": "90% CI of the T/R ratio of k2; no limits stated"},
    "BIND.PT": {"criteria": {"lower": 0.90, "upper": 1.10, "decision": "point"}, "scale_stated": False, "says": "T/R binding ratio, point estimate within 0.9 to 1.1"},
    "RES.CI:95.00-105.26": {"criteria": {"lower": 0.95, "upper": 1.0526, "decision": "interval"}, "scale_stated": False, "says": "90% CI of the T/R ratio within 95.00% to 105.26%"},
    "RES.CI:95.47-105.65": {"criteria": {"lower": 0.9547, "upper": 1.0565, "decision": "interval"}, "scale_stated": False, "says": "90% CI of the T/R ratio within 95.47% to 105.65%"},
    "REL.T50": {"criteria": _RATIO_8125, "scale_stated": False, "says": "90% CI of the T/R ratio of T50% within 80% to 125%"},
    "PD.TR": {"criteria": _RATIO_8125, "scale_stated": False, "says": "90% CI of the T/R ratios within 0.8 to 1.25"},
    "CL.OIDP": {"criteria": _RATIO_8125, "scale_stated": False, "says": "90% CI of the T/R ratio within 80.00% to 125.00%"},
    "PD.GLU.CMAX": {"criteria": {**_RATIO_8125, "scale": "arithmetic"}, "scale_stated": True, "says": "90% CI of the arithmetic mean T/R ratio within 0.8 to 1.25"},
    "PD.GLU.AUEC": {"criteria": {"lower": 0.80, "upper": 1.25, "decision": "point", "scale": "arithmetic"}, "scale_stated": True, "says": "point estimate of the arithmetic mean T/R ratio within 0.8 to 1.25"},
    **{r: {"criteria": {**_RATIO_8125, "scale": "arithmetic"}, "scale_stated": True, "says": "90% CI of the ratio of means within 0.80 to 1.25"}
       for r in ("CL.ABS.REF", "CL.PCT.REF", "CL.CONT.REF", "CL.CONT.OWN")},
}


def psg_tests(key: str) -> dict:
    """The parameter-first view of one guidance: its options, studies and parameters (owner, 2026-11-09)."""
    return _catalogue.view(str(key), FDA_CRITERIA, {k: m["label"] for k, m in METHODS.items()})


def _fda_row(method: str, row):
    if row is None:
        return None
    if method not in ("ratio", "langmuir") or row not in FDA_CRITERIA or (method == "langmuir" and not row.startswith("BIND.K2"))             or (method == "ratio" and row == "BIND.K2.NL"):            # the ratio method has no report-only criterion
        raise ValueError("this catalogue row has no criteria for this method")
    return FDA_CRITERIA[row]


# What the one-line overview of several endpoints shows, when the method has it (E8).
OVERVIEW = [("ratio", "T/R"), ("k1_ratio", "k1 T/R"), ("geometric_mean_ratio", "T/R (geometric)"), ("point_estimate", "Point estimate"), ("ci_lower", "CI lower"),
            ("ci_upper", "CI upper"), ("sigma_T/sigma_R", "sigma_T/sigma_R"), ("upper_bound_95", "95% upper bound"), ("f2", "f2")]


def run(method: str, req: dict) -> dict:
    """One endpoint, or several with `values`: each run on its own, with one report (E8)."""
    vals = req.get("values")
    picked = req.get("picked") or {}
    if not isinstance(picked, dict):
        raise ValueError("the outliers to exclude are not readable")
    splits = _splits(method, req)
    if vals is not None and (not isinstance(vals, list) or not vals or not all(isinstance(v, str) for v in vals)):
        raise ValueError("choose at least one column of values")
    if vals is None and not splits:
        return _run_one(method, {**req, "_picks": picked.get("")})
    if vals is not None and len(vals) == 1 and not splits:
        return _run_one(method, {**req, "value": vals[0], "values": None, "_picks": picked.get("")})
    col = (req.get("columns") or {}).get(SPLIT_ROLE.get(method, ""))
    runs = []
    for v in vals if vals is not None else [req.get("value")]:
        for d in splits or [None]:
            name = ", ".join(x for x in (v, None if d is None else f"{col}: {d}") if x)
            try:
                one = _run_one(method, {**req, "value": v, "values": None, "_endpoint": name, "_split": d, "_picks": picked.get(name)})
            except ValueError as e:
                raise ValueError(f"{name}: {e}") from None
            one["endpoint"] = name
            runs.append(one)
    rows = []
    for o in runs:
        sm = o["result"]["summary"]
        nums = {lab: sm[k] for k, lab in OVERVIEW if isinstance(sm.get(k), (int, float)) and not isinstance(sm.get(k), bool)}
        rows.append({"endpoint": o["endpoint"], "passed": o["result"]["passed"], "label": o["label"], "numbers": nums})
    cols = list(dict.fromkeys(k for r in rows for k in r["numbers"]))
    head = ["# Results by endpoint", "", "| Endpoint | Result | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
    head += [f"| {r['endpoint']} | {VERDICT[r['passed']] or 'No verdict'}{' (adjusted)' if r['label'] == 'adjusted' else ''} | "
             + " | ".join(f"{r['numbers'][c]:.6g}" if c in r["numbers"] else "-" for c in cols) + " |" for r in rows]
    return {"method": method, "endpoints": runs, "overview": rows, "overview_columns": cols,
            "report_md": "\n".join(head) + "\n\n---\n\n" + "\n\n---\n\n".join(o["report_md"] for o in runs)}


def _used_rows(method: str, s: dict, rows: list | None) -> list | None:
    """The rows that enter the calculation, for the plain statistics."""
    if rows is None or not s.get("exclude"):
        return rows
    drop = {e["subject"] for e in s["exclude"]}
    return [r for r in rows if str(r["subject"]) not in drop]


def _checked_picks(picks, primary: dict | None) -> list:
    """The user's choice from the note under a finished result (owner, 2026-11-08): only what the
    primary analysis flagged can be picked, each with a reason."""
    if not picks:
        return []
    if not isinstance(picks, list) or primary is None:
        raise ValueError("the outliers to exclude are not readable")
    flagged = {o["drop"]: o["drop_label"] for o in primary["outliers"]}
    out = []
    for p in picks:
        key, why = str((p or {}).get("key", "")), str((p or {}).get("reason", "")).strip()
        if key not in flagged:
            raise ValueError("only a value the primary analysis flagged can be excluded here")
        if not why:
            raise ValueError("every exclusion needs a reason")
        out.append({"key": key, "label": flagged[key], "reason": why[:500]})
    return out


def _picker(primary: dict | None, picks: list) -> list:
    """What the note under the result offers: each flagged subject, container or unit."""
    if not primary:
        return []
    chosen = {p["key"]: p["reason"] for p in picks}
    items: dict = {}
    for o in primary["outliers"]:
        e = items.setdefault(o["drop"], {"key": o["drop"], "label": o["drop_label"], "values": [],
                                         "picked": o["drop"] in chosen, "reason": chosen.get(o["drop"], "")})
        e["values"].append({"id": o["id"], "value": o["value"]})
    return list(items.values())


def _run_one(method: str, req: dict) -> dict:
    m = _method(method)
    fda = _fda_row(method, req.get("fda_row"))
    s, changes = settings_for(method, req.get("settings"), fda)
    rows = _rows(method, req) if m["roles"] else None
    logged = s.get("already_log", False)
    loc = s.get("locations", "log")
    primary = plain_statistics(method, _used_rows(method, s, rows), already_log=logged, locations=loc) if rows else None
    picks = _checked_picks(req.get("_picks"), primary)
    keys = {p["key"] for p in picks}
    kept = [r for r in rows if drop_key(method, r) not in keys] if picks else rows
    res = _compute(method, s, kept)
    if fda:
        res.notes.append(f"Criteria as FDA states them: {fda['says']}.")
        if not fda["scale_stated"]:
            res.notes.append(f"FDA does not state whether the ratio is arithmetic or geometric. Used here: {s['scale']} means.")
    for p in picks:
        res.excluded.append((p["label"], f"possible outlier, excluded by the user after the primary analysis: {p['reason']}"))
        changes.append(f"{p['label']} excluded after the primary analysis: {p['reason']}")
    label = label_for(method, s, changes)
    source = req.get("filename") or ("pasted table" if m["roles"] else "numbers entered in the form")
    if req.get("_endpoint"):
        source = f"{source}, column {req['_endpoint']}"
    plain = plain_statistics(method, _used_rows(method, s, kept), already_log=logged, locations=loc) if picks else primary
    md = to_markdown(res, source=source, plain=plain, marks=primary["outliers"] if primary else None)
    out = {"method": method, "label": label, "label_text": LABELS[label],
           "base_label": METHODS[method]["label"] if label == "adjusted" else None,
           "settings": s, "changes": changes, "result": to_dict(res, source=source),
           "report_md": md, "data_csv": data_csv(res), "standard": None, "plain": plain,
           "picker": _picker(primary, picks), "picked": bool(picks)}
    if changes:
        std_s, _ = settings_for(method, {k: v for k, v in (req.get("settings") or {}).items()
                                         if not next(i for i in m["inputs"] if i["name"] == k)["adjusts"]}, fda)
        try:
            std = _compute(method, std_s, rows)
            std_line = f"The standard method gives **{_verdict(std)}**: {std.criterion}"
            out["standard"] = {"passed": std.passed, "summary": to_dict(std)["summary"], "criterion": std.criterion,
                               "method": std.method}
        except ValueError as e:              # e.g. geometric means of changes from baseline: the standard cannot run on these data
            std_line = f"The standard method cannot be run on these data: {e}."
            out["standard"] = {"passed": None, "summary": {}, "criterion": std_line, "method": m["name"]}
        head = ["# Adjusted result", "",
                std_line, "",
                f"This result is adjusted and gives **{_verdict(res)}**. Changes from the standard method:", ""]
        head += [f"- {c}" for c in changes] + ["", "---", ""]
        out["report_md"] = "\n".join(head) + md
    if req.get("guided"):
        g_ = req["guided"]
        if not isinstance(g_, dict) or not isinstance(g_.get("params"), list):
            raise ValueError("the guidance reference is not readable")
        f = psg_facts(g_.get("key", ""))
        asked = _catalogue.what_fda_asks(f["key"], g_.get("test"), g_["params"], FDA_CRITERIA, {k: x["label"] for k, x in METHODS.items()})
        out["guided"] = {"key": f["key"], "ingredient": f["ingredient"], "url": f["url"], "test": asked["test"], "params": asked["params"]}
        lines = ["# What FDA asks", "", f"PSG {f['key']}: {f['ingredient']}, {f['form'].lower()}, {f['route'].lower()}, version {f['date']}. {f['url']}", "",
                 f"Study: {asked['test']}.", ""]
        for p in asked["params"]:
            where = f"{p['source']}" + (f", p. {p['page']}" if p["page"] else "")
            lines.append(f"- **{p['name']}**: {p['statistic']}" + (f"; {p['criterion']}" if p["criterion"] else "") + (f". \"{p['quote']}\" ({where})" if p["quote"] else "."))
        out["report_md"] = "\n".join(lines + ["", "---", ""]) + out["report_md"]
    if req.get("psg"):
        f = psg_facts(req["psg"])
        note = psg_check(method, req["psg"])
        out["psg"] = {k: f[k] for k in ("key", "ingredient", "brands", "form", "route", "url", "date", "approaches")}
        out["psg_note"] = note
        g = ["# Guidance checked", "",
             f"PSG {f['key']}: {f['ingredient']}, {f['form'].lower()}, {f['route'].lower()} "
             f"({', '.join(f['brands']) or 'no brand listed'}), version {f['date']}. {f['url']}", "",
             "It asks for: " + ("; ".join(a["name"] for a in f["approaches"]) or "no statistical approach stated") + ".",
             "", f"**Differs from the guidance.** {note}" if note else "This method is one the guidance asks for.",
             "", "---", ""]
        out["report_md"] = "\n".join(g) + out["report_md"]
    return out
