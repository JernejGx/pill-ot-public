# Sample size for ABE (exact power)

**Status: tested** for the 2×2 crossover and the 4-period full replicate under FDA's degrees
of freedom: all 30 cells of [Davit et al. (2012)](https://doi.org/10.1208/s12248-012-9406-x) Table I. **Checked** for the other designs and
for EMA's replicate degrees of freedom (no published table reproduced yet); the label says so.

## What it answers

How many subjects does a study need to show ABE with the chosen power, given the expected
within-subject CV and T/R ratio? It also shows how the number moves when the CV or the ratio
is off.

## When to use it

- Planning a 2×2, replicate or parallel BE study judged by ABE (80.00–125.00%).

## How it works

Power is the probability that the 90% interval falls within the limits, computed exactly
(no simulation): the estimate is normal and the residual variance chi-squared, so power is
one integral over the variance (the same quantity as Owen's Q, PowerTOST's `method = "exact"`).
The smallest total n with power ≥ target is found, rounded to fill every sequence, then raised
for dropout.

| Design | Variance factor | df (FDA) | df (EMA) |
|---|---|---|---|
| 2×2 | 2 | n − 2 | n − 2 |
| 4-period full replicate (TRTR/RTRT) | 1 | n − 2 | 3n − 4 |
| 3-period full replicate (TRT/RTR) | 1.5 | n − 2 | 2n − 3 |
| 3-period partial replicate (TRR/RTR/RRT) | 1.5 | n − 2 | 2n − 3 |
| Parallel groups (total CV) | 4 | n − 2 | n − 2 |

## Assumptions and limits

- The CV is the within-subject CV (total CV for parallel groups); the answer depends strongly
  on it, so the sensitivity table is part of the result.
- ABE only: for highly variable or NTI drugs with scaling, use the RSABE or NTI planning.

## Choices made in Pill-ot Stats

- FDA's replicate df is n − 2 (FDA compares T and R within each subject); with it every
  4-period cell of [Davit 2012](https://doi.org/10.1208/s12248-012-9406-x) is reproduced. EMA's Method A has 3n − 4, which gives up to 2
  subjects fewer.
- Default ratio 0.95 and power 80%.

## Options and alternatives

- **Settings**: design, agency (df), target power, dropout.
- **Adjusted**: another alpha or other limits.
- **Sample size for RSABE / NTI** for scaled methods.

## Sources

- [Davit BM et al. AAPS J 2012;14:915](https://doi.org/10.1208/s12248-012-9406-x): Table I, sample sizes for 80% power, CV 15–75%, ratio 1.00/1.05/1.10.
- [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download): the analyses whose power this is.
- [Owen DB. Biometrika 1965;52:437](https://doi.org/10.1093/biomet/52.3-4.437): the exact power.
- [PowerTOST (R package)](https://cran.r-project.org/package=PowerTOST): the same exact power; a cross-check users may know.
