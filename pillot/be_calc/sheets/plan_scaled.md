# Sample size for RSABE and NTI (by simulation)

**Status: checked.** No published power table for these methods was found, so they are not
tested. Checks: [Jiang 2015](https://doi.org/10.1208/s12248-015-9753-5)'s ~80% pass rate for the s_WT/s_WR criterion at n = 10 with equal
variances (79.2%); the point-estimate limit dominating at high CV ([Davit 2012](https://doi.org/10.1208/s12248-012-9406-x)); and whole
simulated datasets analysed by the tested `rsabe()` / `nti()` agree with the simulation at
five design points (|z| ≤ 1.3).

## What it answers

How many subjects does a replicate study need to pass FDA's RSABE (highly variable drugs) or
FDA's NTI method with the chosen power, given the expected CVs and T/R ratio?

## When to use it

- Planning a study the PSG says is judged by RSABE (partial or full replicate) or by FDA's NTI
  method (full replicate only).

## How it works

As FDA sized these designs ([Davit 2012](https://doi.org/10.1208/s12248-012-9406-x); [Jiang 2015](https://doi.org/10.1208/s12248-015-9753-5), Eqs. 7–10): each simulated study draws the
statistics FDA's code computes rather than raw data.

1. Estimate ~ N(ln GMR, var_I · c), with var_I = σ²_D + (σ²_WT + σ²_WR)/2 (full replicate) or
   σ²_D + σ²_WT + σ²_WR/2 (partial replicate).
2. MSE_I, s²_WR (and s²_WT for NTI) from scaled chi-square draws with their degrees of freedom.
3. FDA's decision applied to each study (Howe's bound, the point-estimate limits, the 0.294
   cut-off; for NTI also 80–125% and s_WT/s_WR ≤ 2.5); power = share passing.
4. The smallest n (in steps of the number of sequences) reaching the target; then dropout.

## Assumptions and limits

- Below s_WR 0.294 FDA uses its mixed model; here the unscaled interval comes from I, the same
  quantity for complete data.
- Results carry a Monte Carlo standard error (about 0.1% at 100,000 studies); the same seed
  gives the same answer.
- For RSABE at CV_WR below about 30%, the plain ABE sample size is the better plan; a note says so.

## Choices made in Pill-ot Stats

- 100,000 simulated studies and seed 20261106 by default.
- Default ratio 0.90 for RSABE and 0.95 for NTI.

## Options and alternatives

- **Settings**: test CV (if different from the reference), design (RSABE), target power,
  dropout, number of studies, seed.
- **EMA's ABEL sizing**: not built yet.

## Sources

- [Davit BM et al. AAPS J 2012;14:915](https://doi.org/10.1208/s12248-012-9406-x): how FDA sized RSABE.
- [Jiang W et al. AAPS J 2015;17:891](https://doi.org/10.1208/s12248-015-9753-5): Eqs. 7–10 and the NTI pass rates.
- [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download), Appendices F and G: the decisions simulated.
- [PowerTOST (R package)](https://cran.r-project.org/package=PowerTOST): an independent implementation users may know (not yet compared).
