# Average bioequivalence (ABE), 2x2 crossover, fixed-effects ANOVA — Meets the criterion

## 1. Result

**Meets the criterion.** ABE when the 90% CI of the T/R ratio lies within 80.00-125.00% (here 90.76-99.62%, PE 95.09%).

| Quantity | Value |
|---|---|
| geometric_mean_T | 139.722108 |
| geometric_mean_R | 146.942637 |
| point_estimate | 0.9508615801 |
| ci_lower | 0.907620839 |
| ci_upper | 0.9961623904 |
| cv_within | 0.08010207993 |
| df | 16 |
| subjects | 18 |
| design | 2x2 |

## 2. Method

Average bioequivalence (ABE), 2x2 crossover, fixed-effects ANOVA.

- FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026): ln-transformed data, ANOVA, 90% confidence interval within 80.00-125.00%.
- Answer keys: Schütz, Labes & Fuglsang, AAPS J 2014;16:1292 (2x2); Schütz et al., AAPS J 2020;22:44 (replicate designs, EMA Method A).

## 3. Data

- Source: Schütz, Labes & Fuglsang 2014, dataset A (ESM1.txt)
- Rows used: 36; columns: subject, period, treatment, value
- Rows excluded: 0
- SHA-256 of the data as used (CSV in Appendix A): `5a45ea9684e2a43049c963bd7c6559b83e9cc79a310a84dd837d21a505ab3d60`

## 4. Settings

| Setting | Value |
|---|---|
| log-transform | True |
| alpha | 0.05 |
| limits | 0.8-1.25 |
| design | 2x2 |

## 5. Procedure

1. Take the natural log of each value.
2. Drop missing values (0 here); a subject keeps its other periods.
3. Fit the fixed-effects model ln(y) = subject + period + treatment by least squares.
4. Take the treatment difference T - R, its standard error and the residual mean square.
5. Build the 90% confidence interval with t(1 - 0.05, df) and back-transform.
6. ABE when the interval lies within 80.00-125.00%.

## 6. Formulas

- **model**: `ln(y) = subject + period + treatment + error   (sequence is nested in subject)`
- **estimate**: `d = treatment effect T - R (least squares), SE(d) = sqrt(MSE * [(X'X)^-1]_TT)`
- **MSE**: `MSE = sum(residual^2) / df,  df = observations - rank(X)`
- **90% CI**: `exp(d -/+ t(1 - alpha, df) * SE(d))`
- **point estimate**: `PE = exp(d)`
- **within-subject CV**: `CVw = sqrt(exp(MSE) - 1)`
- **criterion**: `ABE when lower >= 0.80 and upper <= 1.25`

## 7. Calculation

| Quantity | Value | How |
|---|---|---|
| subjects | 18 | with at least one value |
| values | 36 | after removing missing |
| treatment difference | -0.05038677897 | T - R on the log scale |
| SE | 0.02665801133 | standard error of the difference |
| MSE | 0.006395846111 | residual mean square |
| df | 16 | residual degrees of freedom |
| t | 1.745883676 | t(1-0.05, df) |
| lower (log scale) | -0.09692856579 | difference - t * SE |
| upper (log scale) | -0.003844992154 | difference + t * SE |
| point estimate | 0.9508615801 | exp(difference) |
| lower 90% CI | 0.907620839 | back-transformed |
| upper 90% CI | 0.9961623904 | back-transformed |

## 8. Notes

- A check of the calculation, not a validated analysis for a regulatory submission. Every input, formula and intermediate value is listed so it can be redone independently. It does not replace review by a qualified statistician.

## 9. Reproduce

SAS (PROC GLM):

```
data be; infile 'data.csv' dsd firstobs=2; input subject $ period $ treatment $ value;
  logval = log(value); run;
proc glm data=be;
  class subject period treatment;
  model logval = subject period treatment / clparm alpha=0.10;
  estimate 'T-R' treatment -1 1;   /* R before T in sort order */
run; quit;
/* back-transform: exp(estimate), exp(lower), exp(upper) */
```

R:

```
d <- read.csv("data.csv", colClasses = c(subject = "factor", period = "factor"))
d$treatment <- factor(d$treatment, levels = c("R", "T"))
m <- lm(log(value) ~ subject + period + treatment, data = d)
exp(c(PE = unname(coef(m)["treatmentT"]), confint(m, "treatmentT", level = 0.90)))
```

## 10. Software

Python 3.10.16, numpy 1.24.4, scipy 1.15.2; method `pillot/be_calc/abe.py`.

## Appendix A. Data as used

| subject | period | treatment | value |
|---|---|---|---|
| 1 | 1 | R | 181.09 |
| 2 | 1 | R | 114.48 |
| 3 | 1 | T | 225.95 |
| 4 | 1 | R | 176.91 |
| 5 | 1 | T | 147.01 |
| 6 | 1 | T | 97.53 |
| 7 | 1 | R | 146.60 |
| 8 | 1 | T | 45.58 |
| 9 | 1 | R | 109.20 |
| 10 | 1 | R | 125.61 |
| 11 | 1 | T | 92.26 |
| 12 | 1 | R | 237.95 |
| 13 | 1 | T | 145.46 |
| 14 | 1 | T | 179.96 |
| 15 | 1 | T | 173.86 |
| 16 | 1 | R | 144.00 |
| 17 | 1 | R | 185.10 |
| 18 | 1 | T | 117.99 |
| 1 | 2 | T | 210.14 |
| 2 | 2 | T | 98.72 |
| 3 | 2 | R | 241.09 |
| 4 | 2 | T | 186.65 |
| 5 | 2 | R | 139.56 |
| 6 | 2 | R | 124.77 |
| 7 | 2 | T | 137.62 |
| 8 | 2 | R | 57.71 |
| 9 | 2 | T | 139.36 |
| 10 | 2 | T | 120.43 |
| 11 | 2 | R | 116.10 |
| 12 | 2 | T | 228.63 |
| 13 | 2 | R | 165.09 |
| 14 | 2 | R | 181.09 |
| 15 | 2 | R | 206.66 |
| 16 | 2 | T | 143.25 |
| 17 | 2 | T | 192.22 |
| 18 | 2 | R | 125.50 |
