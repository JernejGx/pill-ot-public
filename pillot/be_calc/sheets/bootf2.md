# Bootstrap f2, 90% confidence interval (EMA Q&A 3.11)

**Status: tested.** Reproduces the reference results EMA names, [Noce et al. (2020)](https://doi.org/10.1016/j.ejps.2020.105259): Table 3 (f2,
expected f2, bias-corrected f2 under three time-point rules) exactly to 2 decimals; Table 4
(lower 90% limits on its dataset) within 0.18 of both programs; Table 5 ([Shah 1998](https://doi.org/10.1023/A:1011976615750)'s five
batches) within 0.35 of Shah's own published intervals and both programs. The bias-corrected
f2 equals [Shah 1998](https://doi.org/10.1023/A:1011976615750) Table 7 for all five batches. The nine percentile definitions equal
[Hyndman & Fan](https://doi.org/10.1080/00031305.1996.10473566)'s formulas. Also agrees with scipy.stats.bootstrap (percentile and BCa).

## What it answers

Are two dissolution profiles similar when the variability is too high for plain f2? The
bootstrap gives a 90% confidence interval of the expected f2; similar when its lower limit is
≥ 50.

## When to use it

- f2's CV conditions fail (≤ 20% early, ≤ 10% later).
- EMA expects this exact method ([Q&A 3.11](https://www.ema.europa.eu/en/scientific-guidelines/clinical-pharmacology-pharmacokinetics-questions-answers)); FDA has also applied a bootstrap interval of f2
  ([Stevens 2015](https://doi.org/10.1208/s12248-015-9723-y) describes FDA's use of BCa for mesalamine).

## How it works

1. Time points: up to and including the first where either mean is > 85% (EMA). The rule is
   applied to the original data and **again inside every bootstrap sample**, as the two programs Noce compares do; the report counts the samples whose
   points differed.
2. Draw at least 5,000 bootstrap samples: 12 (n) whole test unit profiles and 12 whole
   reference unit profiles, each with replacement, test and reference separately.
3. Each sample's expected f2 ([Ma et al.](https://doi.org/10.1081/BIP-100101024)): 50 log10(100 / √(1 + (1/P) Σ[(Rt − Tt)² + (S²R,t +
   S²T,t)/n])), the variances added because they inflate the plain f2.
4. The 5th and 95th percentiles of the bootstrap values: all nine [Hyndman & Fan](https://doi.org/10.1080/00031305.1996.10473566) definitions
   are reported; type 7 decides unless another is chosen. Type 3 is computed from the paper
   (nearest even order statistic on a tie), because numpy 1.24 takes the odd one.
5. Similar when the lower limit is ≥ 50; limits reported rounded to integers.
6. Beside it: the BCa interval (acceleration from the jackknife over units) and the
   bias-corrected f2 of [Shah 1998](https://doi.org/10.1023/A:1011976615750) (variances subtracted; undefined when they exceed the
   squared differences).

## Assumptions and limits

- Individual unit values are needed, at least 2 per product; EMA asks for 12.
- The interval depends on the seed: the same seed gives the same interval, another seed one
  slightly different. The protocol should state the seed, B and the percentile type.
- When the rule leaves fewer than 3 points in some samples, their f2 is computed over the
  points they have, and the note counts them.

## Choices made in Pill-ot Stats

- The limit of 50 and the confidence level can be changed in the criteria step. A limit other than 50 needs a justification, which the report prints. The result is then adjusted, with the standard result beside it.
- Expected f2 and the percentile interval, as EMA asks; type 7 by default; 10,000 samples by
  default; seed 20261106 by default.
- The 85% rule re-applied per sample (above). With points fixed from the original data, one
  Noce Table 4 case came out 0.4–0.6 below both programs.

## Options and alternatives

- **Settings** (not adjustments): number of samples (5,000–50,000), seed, percentile type.
- **Adjusted**: estimated f2 instead of expected f2; FDA or WHO time points instead of EMA's.
- **Plain f2** when the CVs allow it.
- **Not built yet**: individual-value resampling (Noce advises against it for standard data),
  normal and bootstrap-t intervals (Noce compares them), Mahalanobis distance.

## Sources

- [EMA, Clinical pharmacology and pharmacokinetics Q&A](https://www.ema.europa.eu/en/scientific-guidelines/clinical-pharmacology-pharmacokinetics-questions-answers), 3.11: the method, ≥ 5,000 samples, percentile, the > 85% rule, what to report.
- [Noce L, Gwaza L, Mangas-Sanjuan V, Garcia-Arieta A. Eur J Pharm Sci 2020;146:105259](https://doi.org/10.1016/j.ejps.2020.105259): the reference results EMA names.
- [Shah VP, Tsong Y, Sathe P, Liu JP. Pharm Res 1998;15:889](https://doi.org/10.1023/A:1011976615750): the bootstrap of f2, its BCa, the bias-corrected f2.
- [Ma M, Lin R, Liu J. Stat Sin 1999;9:1011](https://www3.stat.sinica.edu.tw/statistica/j9n4/j9n48/j9n48.htm) and [Ma MC, Wang BB, Liu JP, Tsong Y. J Biopharm Stat 2000;10:229](https://doi.org/10.1081/BIP-100101024): the expected f2.
- [Hyndman RJ, Fan Y. Am Stat 1996;50:361](https://doi.org/10.1080/00031305.1996.10473566): the nine percentile definitions.
- [Efron B, Tibshirani RJ. An Introduction to the Bootstrap (1993)](https://doi.org/10.1201/9780429246593): BCa.
- [Stevens RE et al. AAPS J 2015;17:301](https://doi.org/10.1208/s12248-015-9723-y): FDA's use of a bootstrap interval of f2.
- [Mendyk A et al. Dissolut Technol 2013;20:13](https://doi.org/10.14227/DT200113P13) (PhEq_bootstrap) and [Zhang Y et al. AAPS J 2010;12:263](https://doi.org/10.1208/s12248-010-9185-1) (DDSolver): the programs Noce compares.
- [bootf2 (R package)](https://cran.r-project.org/package=bootf2): the R code in the report.
