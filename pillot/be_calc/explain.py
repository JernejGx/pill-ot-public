"""
explain.py — what the page shows behind the info icon of every setting and criterion (owner,
2026-11-08, E9). The same four lines each: what it is; what raising or lowering it does; the
standard value by agency; the source with its link. The later chat reads the same text.

`explain_for(method, name)` takes a "method:name" entry first, then "name".
`eval/eval_stats_app_v1_0.py` holds every input of every method to all four lines.
"""
from __future__ import annotations

_FDA_STAT = ("FDA, Statistical Approaches to Establishing Bioequivalence (2026)", "https://www.fda.gov/media/163638/download")
_EMA_BE = ("EMA, Guideline on the Investigation of Bioequivalence",
           "https://www.ema.europa.eu/en/documents/scientific-guideline/guideline-investigation-bioequivalence-rev1_en.pdf")
_EMA_QA = ("EMA, Clinical pharmacology and pharmacokinetics Q&A, 3.11",
           "https://www.ema.europa.eu/en/scientific-guidelines/clinical-pharmacology-pharmacokinetics-questions-answers")
_FDA_DISS = ("FDA, Dissolution Testing of Immediate Release Solid Oral Dosage Forms (1997)",
             "https://www.fda.gov/media/70936/download")
_WHO = ("WHO, TRS 1003 Annex 6, section 10.2",
        "https://www.who.int/docs/default-source/medicines/norms-and-standards/guidelines/regulatory-standards/"
        "trs1003-annex6-who-multisource-pharmaceutical-products-interchangeability.pdf")
_PSG_FP = ("FDA, fluticasone propionate nasal spray PSG (020121)", "https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf")
_PSG_CLIN = ("FDA, mebendazole PSG (017481), an example of the method",
             "https://www.accessdata.fda.gov/drugsatfda_docs/psg/Mebendazole_draft_Oral%20tab%20chewable_RLD%2017481_RC02-09.pdf")
_DAVIT = ("Davit BM et al. AAPS J 2012;14:915", "https://doi.org/10.1208/s12248-012-9406-x")
_JIANG = ("Jiang W et al. AAPS J 2015;17:891", "https://doi.org/10.1208/s12248-015-9753-5")
_HF = ("Hyndman RJ, Fan Y. Am Stat 1996;50:361", "https://doi.org/10.1080/00031305.1996.10473566")
_NONE = "A planning choice; no guidance sets it"
_PSG_CHOL = ("FDA, cholestyramine PSG (016640, 019669), the equilibrium binding protocol",
             "https://www.accessdata.fda.gov/drugsatfda_docs/psg/Cholestyramine_oral%20powder_74557%20and%2074558_RV06-15.pdf")

_L = "Common limits are 0.90, 0.85, 0.80 and 0.75 with their inverses; any other needs a justification."

EXPLAIN = {
    "already_log": ("Whether the column already holds natural logs rather than raw values.",
                    "Ticked, logs are not taken a second time. The wrong choice changes every result.",
                    "BE statistics are computed on the ln scale; the column may hold either.", _FDA_STAT),
    "alpha": ("The significance level of each of the two one-sided tests.",
              "A lower alpha widens the confidence interval and makes passing harder.",
              "FDA and EMA: 0.05, which is the 90% confidence interval.", _FDA_STAT),
    "lower": ("The lowest T/R ratio of geometric means the confidence interval may reach.",
              "A higher limit narrows the range and makes passing harder.",
              "FDA and EMA: 0.80. " + _L, _FDA_STAT),
    "upper": ("The highest T/R ratio of geometric means the confidence interval may reach.",
              "A lower limit narrows the range and makes passing harder.",
              "FDA and EMA: 1.25. " + _L, _FDA_STAT),
    "plan_abe:lower": ("The lowest T/R ratio the study should be sized to show.",
                       "A narrower range needs more subjects.", "FDA and EMA: 0.80.", _FDA_STAT),
    "plan_abe:upper": ("The highest T/R ratio the study should be sized to show.",
                       "A narrower range needs more subjects.", "FDA and EMA: 1.25.", _FDA_STAT),
    "plan_abe:alpha": ("The significance level of each one-sided test the study will use.",
                       "A lower alpha needs more subjects.", "FDA and EMA: 0.05.", _FDA_STAT),
    "exclude": ("Subjects left out of the analysis, each with a stated reason.",
                "They are removed from every calculation and the result becomes adjusted, with the full result beside it.",
                "No exclusion unless the protocol's pre-specified reasons apply.", _EMA_BE),
    "justification": ("Why this limit is used instead of the standard one.",
                      "It is printed in the report and changes no number.",
                      "Not needed for the common limits; needed for any other.",
                      "Your own reasoning, for example an agreement with the agency"),
    "one_sided": ("The modified PBE that drops the mean term when the test mean is below the reference.",
                  "When the test mean is lower, only the variances are compared, so passing is easier.",
                  "FDA uses it only where the PSG asks, as for drug in small particles.", _PSG_FP),
    "limit": ("The limit on the T/R ratio of geometric means inside the PBE criterion.",
              "A wider limit raises θP and makes the criterion easier to meet.",
              "FDA: 0.90 to 1.11, so 1.11 enters θP. " + _L, _FDA_STAT),
    "epsilon": ("FDA's allowance for the variance term in θP.",
                "A larger allowance raises θP and makes the criterion easier to meet.",
                "FDA: 0.01. FDA says it may be adjusted depending on the average BE limit, after further "
                "communication with the Agency.", _FDA_STAT),
    "f2:limit": ("The value f2 must reach for the profiles to be called similar.",
                 "A higher limit makes similarity harder to show.", "FDA, EMA and WHO: 50.", _FDA_DISS),
    "bootf2:limit": ("The value the lower limit of the interval must reach.",
                     "A higher limit makes similarity harder to show.", "EMA: 50.", _EMA_QA),
    "level": ("The confidence level of the bootstrap interval.",
              "A higher level widens the interval, lowers its lower limit and makes similarity harder to show.",
              "EMA: 90%.", _EMA_QA),
    "early_cv": ("The highest CV allowed at the early time points for f2 to be used.",
                 "A higher limit lets more variable early points through.", "FDA, EMA and WHO: 20%.", _FDA_DISS),
    "late_cv": ("The highest CV allowed at the other time points for f2 to be used.",
                "A higher limit lets more variable points through.", "FDA, EMA and WHO: 10%.", _FDA_DISS),
    "agency": ("Which agency's 85% rule picks the time points that count.",
               "Stopping earlier uses fewer points, usually the steeper part of the profile, and f2 moves with it.",
               "EMA: first point where either mean is > 85%. FDA: one point after both reach 85%. WHO: one point after "
               "the reference reaches 85%.", _WHO),
    "bootf2:agency": ("Which agency's 85% rule picks the time points, in the data and in each bootstrap sample.",
                      "Stopping earlier uses fewer points, and the interval moves with it.",
                      "EMA's method: first point where either mean is > 85%. Other rules give an adjusted result.", _EMA_QA),
    "fda_reading": ("How to read FDA's 1997 sentence on the 85% rule.",
                    "'Either' stops sooner than 'both', so it can change f2. Both readings are always shown.",
                    "'Both reach 85%' is the conventional reading.", _FDA_DISS),
    "early": ("Which time points count as early, with the higher CV limit.",
              "Calling more points early lets more variable points through.",
              "EMA and WHO: up to 10 minutes. FDA: up to 15 minutes. The first point is always early.", _FDA_DISS),
    "B": ("How many bootstrap samples are drawn.",
          "More samples make the limits more stable and take longer.", "EMA: at least 5,000.", _EMA_QA),
    "bootf2:seed": ("The starting point of the random numbers.",
                    "The same seed gives the same interval; another gives a slightly different one.",
                    "EMA asks that the analysis can be repeated; state the seed in the protocol.", _EMA_QA),
    "quantile_type": ("Which of the nine published definitions of a percentile is used.",
                      "It can move the limits slightly. All nine are reported.",
                      "EMA accepts any of them; the protocol should name one. Type 7 is the R and numpy default.", _HF),
    "statistic": ("Which f2 is resampled.",
                  "The expected f2 includes the units' variance and is lower than the estimated f2.",
                  "EMA asks for the expected f2.", _EMA_QA),
    "c_t": ("Patients with treatment success on the test product.", "Raises the test success rate.",
            "Counted in the analysis population the PSG names.", _PSG_CLIN),
    "n_t": ("Patients on the test product in the analysis population.", "A larger group gives a narrower interval.",
            "The population the PSG names.", _PSG_CLIN),
    "c_r": ("Patients with treatment success on the reference product.", "Raises the reference success rate.",
            "Counted in the analysis population the PSG names.", _PSG_CLIN),
    "n_r": ("Patients on the reference product in the analysis population.", "A larger group gives a narrower interval.",
            "The population the PSG names.", _PSG_CLIN),
    "margin": ("How far apart the two success rates may be.", "A wider margin makes passing easier.",
               "FDA's PSGs: -0.20 to +0.20.", _PSG_CLIN),
    "z": ("The normal quantile that sets the width of the interval.",
          "A larger z widens the interval and makes passing harder.",
          "FDA prints 1.645, which is the 90% interval.", _PSG_CLIN),
    "yates": ("A continuity correction added on each side of the interval.",
              "Without it the interval is narrower and passing is easier.",
              "FDA's PSGs apply it.", _PSG_CLIN),
    "scale": ("Whether the ratio is of geometric or of arithmetic means.",
              "Geometric takes logs once and suits ratios; with skewed data the two can differ.",
              "FDA's PSGs ask for the geometric mean for plume geometry.", _PSG_FP),
    "variances": ("Whether the two products are assumed equally variable when the interval is computed.",
                  "Equal variances give the pooled interval; when spreads differ the two intervals differ.",
                  "Unequal is the default, so no equal spread is assumed.",
                  "A statistical choice; state it in the protocol"),
    "decision": ("What must lie within the limits.",
                 "The whole interval is harder to meet than the point estimate, and more so with few units.",
                 "FDA's PSGs: the point estimate for plume geometry. The interval is in effect in vitro ABE.", _PSG_FP),
    "ratio:level": ("The confidence level of the interval of the T/R ratio.",
                    "A higher level widens the interval.", "90% by default; 95% or another level can be chosen.", _FDA_STAT),
    "ratio:lower": ("The lowest T/R ratio allowed.", "A higher limit narrows the range and makes passing harder.",
                    "FDA's PSGs for plume geometry: 90%. " + _L, _PSG_FP),
    "ratio:upper": ("The highest T/R ratio allowed.", "A lower limit narrows the range and makes passing harder.",
                    "FDA's PSGs for plume geometry: 111%. " + _L, _PSG_FP),
    "langmuir:fit": ("How k1 and k2 are obtained from each replicate set.",
                     "Linear fits Ceq/(x/m) against Ceq; nonlinear fits the Langmuir curve to x/m. Where the line "
                     "bends the two can differ.",
                     "FDA: the linear plot, or a nonlinear regression program, both named in the protocol.", _PSG_CHOL),
    "langmuir:scale": ("Whether the k2 ratio is of geometric or of arithmetic means of the sets.",
                       "Geometric takes logs once; with few or skewed sets the two can differ.",
                       "The PSGs do not say. Geometric by default, as FDA's statistics guidance bases in vitro BE metrics on "
                       "the log scale; arithmetic (Fieller), as FDA's own binding study (Yang 2016), is offered.",
                       _PSG_CHOL),
    "langmuir:decision": ("What must lie within the limits, or none when the guidance states no limits.",
                          "The whole interval is harder to meet than the point estimate; none gives no verdict.",
                          "FDA: the 90% confidence interval of the k2 ratio; lanthanum carbonate states no limits.", _PSG_CHOL),
    "emd:one_sided": ("The modified one-sided PBE, which drops the mean term when the test's distances are smaller.",
                      "Ticked, a test more uniform than the reference is not penalised for it.",
                      "FDA's EMD guidances point to the standard PBE; the one-sided form is FDA's Appendix E.", _FDA_STAT),
    "langmuir:level": ("The confidence level of the interval of the k2 ratio.", "A higher level widens the interval.",
                       "FDA: 90%.", _PSG_CHOL),
    "langmuir:lower": ("The lowest T/R ratio of k2 the interval may reach.", "A higher limit makes passing harder.",
                       "FDA's binding PSGs: 80%. The lanthanum carbonate PSG states no limit. EMA's GI guideline: in vitro "
                       "similarity within ±10% unless justified.", _PSG_CHOL),
    "langmuir:upper": ("The highest T/R ratio of k2 the interval may reach.", "A lower limit makes passing harder.",
                       "FDA's binding PSGs: 120%. The lanthanum carbonate PSG states no limit. EMA's GI guideline: in vitro "
                       "similarity within ±10% unless justified.", _PSG_CHOL),
    "ivrt:lower": ("The lowest ratio of the median release rates the 90% interval may reach.",
                   "A higher limit makes passing harder.", "SUPAC-SS and USP <1724>: 75%.",
                   ("FDA, SUPAC-SS (1997), section VII", "https://www.fda.gov/media/71141/download")),
    "ivrt:upper": ("The highest ratio of the median release rates the 90% interval may reach.",
                   "A lower limit makes passing harder.", "SUPAC-SS and USP <1724>: 133.33%.",
                   ("FDA, SUPAC-SS (1997), section VII", "https://www.fda.gov/media/71141/download")),
    "emd:locations": ("Where the size bins sit when mass is moved between them: at the ln of the size or at the size.",
                      "Log locations weigh a shift among small particles as much as the same relative shift among large ones.",
                      "FDA's PSGs do not say. Hu et al. 2018 (FDA) found log locations more sensitive.",
                      ("Hu M et al. AAPS J 2018;20:62", "https://doi.org/10.1208/s12248-018-0212-y")),
    "cv": ("The variability you expect, as a fraction.",
           "A higher CV needs more subjects.",
           "Within-subject CV for crossover and replicate designs, total CV for parallel groups; from a pilot or the "
           "literature.", _DAVIT),
    "gmr": ("The T/R ratio you expect.", "The further from 1, the more subjects are needed.",
            "A usual planning assumption is 0.95; 0.90 is cautious for highly variable drugs.", _DAVIT),
    "target": ("The chance the study should have of meeting the criterion.", "Higher power needs more subjects.",
               "80% is the usual minimum; 90% is common.", _NONE),
    "design": ("The study design.", "Replicate designs need fewer subjects but more periods.",
               "The design the PSG asks for.", _DAVIT),
    "plan_abe:agency": ("Which agency's analysis of a replicate design is assumed.",
                        "It changes only the degrees of freedom of replicate designs.",
                        "FDA: n - 2. EMA Method A: 3n - 4 or 2n - 3.", _EMA_BE),
    "dropout": ("The share of subjects expected not to finish.", "More dropout means more subjects to dose.",
                "Subjects to dose = evaluable / (1 - dropout).", _NONE),
    "cv_wr": ("The reference's within-subject CV, as a fraction.",
              "For scaled methods the limits move with it, so the sample size may fall or rise.",
              "From a pilot, the literature or an earlier replicate study.", _DAVIT),
    "plan_nti:cv_wr": ("The reference's within-subject CV, as a fraction.",
                       "For NTI drugs a lower CV tightens the limits.",
                       "From a pilot, the literature or an earlier replicate study.", _JIANG),
    "cv_wt": ("The test's within-subject CV, as a fraction.", "A more variable test needs more subjects.",
              "Left empty, the test is assumed as variable as the reference.", _NONE),
    "nsims": ("How many studies are simulated.", "More studies make the power more precise and take longer.",
              "100,000 gives a Monte Carlo standard error of about 0.1% on the power.", _DAVIT),
    "seed": ("The starting point of the random numbers.", "The same seed gives the same power.",
             "State it with the result, so it can be repeated.", _NONE),
}


def explain_for(method: str, name: str) -> dict | None:
    e = EXPLAIN.get(f"{method}:{name}") or EXPLAIN.get(name)
    if e is None:
        return None
    what, effect, standard, source = e
    text, url = source if isinstance(source, tuple) else (source, None)
    return {"what": what, "effect": effect, "standard": standard, "source": {"text": text, "url": url}}
