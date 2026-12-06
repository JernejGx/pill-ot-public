# Average bioequivalence (ABE), fixed-effects ANOVA

**Status: tested.** Reproduces the 8 published 2×2 datasets of [Schütz, Labes & Fuglsang (2014)](https://doi.org/10.1208/s12248-014-9661-0)
to the printed 2 decimals, the 30 replicate-design reference datasets of [Schütz et al. (2020)](https://doi.org/10.1208/s12248-020-0427-6) as EMA's Method A, and SAS PROC GLM on [Park, Kim & Bae (2020)](https://doi.org/10.12793/tcp.2020.28.e20) to 7 digits.

## What it answers

Is the test product's average exposure (AUC, Cmax) the same as the reference's? It gives the
test/reference geometric mean ratio and its 90% confidence interval; the products are
bioequivalent when the whole interval lies within 80.00–125.00%.

## When to use it

- A 2×2 crossover study (TR/RT): this is the analysis [FDA's statistics guidance](https://www.fda.gov/media/163638/download) and EMA's
  guideline both ask for. 1,920 PSGs ask for ABE.
- A replicate design analysed the EMA way (Method A, all values in one ANOVA).
- Not for a replicate design submitted to FDA: FDA asks for its mixed model there (use
  "Average bioequivalence, FDA mixed model").
- Not for a parallel-group study: not built yet.

## How it works

1. Take the natural log of every value (unless they are logs already).
2. Fit ln(value) = subject + period + treatment, all fixed effects (sequence is nested in
   subject, so it adds nothing once subject is in the model).
3. The treatment estimate d (T − R) and its standard error come from the residual mean
   square (MSE) and the design.
4. 90% interval: exp(d ± t(0.95, df) · SE). Point estimate exp(d). Within-subject CV =
   sqrt(exp(MSE) − 1).
5. Bioequivalent when the lower limit ≥ 0.80 and the upper limit ≤ 1.25.

## Assumptions and limits

- Log-normal data; no carry-over (an adequate washout); the same within-subject variability
  for test and reference.
- A row with a missing value is left out and listed in the report. In a 2×2 crossover a
  subject with only one period then adds nothing to the T − R estimate.
- The limits are compared at full precision, not after rounding the interval.
- For a replicate design the note says that FDA expects its mixed model instead.

## Choices made in Pill-ot Stats

- Alpha and the limits can be changed in the criteria step. The common limits are 90.00–111.11%, 85.00–117.65% and 75.00–133.33%; any other needs a justification, which the report prints. The result is then adjusted, with the standard result beside it.
- Fixed subject effects, as FDA's guidance and EMA's Method A use for this analysis.
- Alpha 0.05 per one-sided test (the 90% interval) and limits 0.80–1.25 by default, the same
  for FDA and EMA.

## Options and alternatives

- **Adjusted** (the standard result is shown beside): another alpha; other limits, such as
  EMA's 90.00–111.11% for narrow therapeutic index drugs; excluding a subject with a stated
  reason.
- **FDA mixed model**, for replicate designs submitted to FDA.
- **RSABE** when the reference is highly variable (s_WR ≥ 0.294) and the PSG allows it.
- **NTI scaled ABE** when the PSG names the drug as narrow therapeutic index.
- **EMA's widened Cmax limits (ABEL)** for highly variable drugs: not built yet.
- **Parallel-group analysis**: not built yet.

## Sources

- [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download): ln transform, ANOVA, 90% interval within 80.00–125.00%.
- [EMA, Guideline on the Investigation of Bioequivalence, CPMP/EWP/QWP/1401/98 Rev. 1](https://www.ema.europa.eu/en/documents/scientific-guideline/guideline-investigation-bioequivalence-rev1_en.pdf): the ANOVA, the limits, Method A for replicate designs.
- [EMA, Annex I: statistical methods compatible with the guideline](https://www.ema.europa.eu/en/documents/other/31-annex-i-statistical-analysis-methods-compatible-ema-bioequivalence-guideline_en.pdf), and [Annex II: the example dataset](https://www.ema.europa.eu/en/documents/other/31-annex-ii-statistical-analysis-bioequivalence-study-example-data-set_en.pdf).
- [Schütz H, Labes D, Fuglsang A. AAPS J 2014;16:1292](https://doi.org/10.1208/s12248-014-9661-0): reference results, datasets A–H.
- [Schütz H, Labes D, Tomashevskiy M, et al. AAPS J 2020;22:44](https://doi.org/10.1208/s12248-020-0427-6): reference results, 30 replicate-design datasets, EMA Method A.
- [Park, Kim & Bae. Transl Clin Pharmacol 2020;28:175](https://doi.org/10.12793/tcp.2020.28.e20): SAS PROC GLM and R sasLM on a small 2×2 with dropouts.
