# Average bioequivalence (ABE), replicate design, fixed-effects ANOVA (EMA Method A) — Meets the criterion

## 1. Result

**Meets the criterion.** ABE when the 90% CI of the T/R ratio lies within 80.00-125.00% (here 97.32-107.46%, PE 102.26%).

| Quantity | Value |
|---|---|
| geometric_mean_T | 2917.128321 |
| geometric_mean_R | 2852.535516 |
| point_estimate | 1.022643997 |
| ci_lower | 0.9731554687 |
| ci_upper | 1.074649198 |
| cv_within | 0.1185557472 |
| df | 45 |
| subjects | 24 |
| design | replicate |

## 2. Method

Average bioequivalence (ABE), replicate design, fixed-effects ANOVA (EMA Method A).

- FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026): ln-transformed data, ANOVA, 90% confidence interval within 80.00-125.00%.
- Answer keys: Schütz, Labes & Fuglsang, AAPS J 2014;16:1292 (2x2); Schütz et al., AAPS J 2020;22:44 (replicate designs, EMA Method A).

## 3. Data

- Source: EMA dataset II (DS02.csv, 2020 reference set)
- Rows used: 72; columns: subject, period, treatment, value
- Rows excluded: 0
- SHA-256 of the data as used (CSV in Appendix A): `3a34b8ec3e088d324caeaa539bd708951aed98799b9abf739fa735a6cb9ef6a7`

## 4. Settings

| Setting | Value |
|---|---|
| log-transform | True |
| alpha | 0.05 |
| limits | 0.8-1.25 |
| design | replicate |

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
| subjects | 24 | with at least one value |
| values | 72 | after removing missing |
| treatment difference | 0.02239142705 | T - R on the log scale |
| SE | 0.02953557503 | standard error of the difference |
| MSE | 0.01395760308 | residual mean square |
| df | 45 | residual degrees of freedom |
| t | 1.679427393 | t(1-0.05, df) |
| lower (log scale) | -0.02721142672 | difference - t * SE |
| upper (log scale) | 0.07199428082 | difference + t * SE |
| point estimate | 1.022643997 | exp(difference) |
| lower 90% CI | 0.9731554687 | back-transformed |
| upper 90% CI | 1.074649198 | back-transformed |

## 8. Notes

- Replicate design analysed as fixed-effects ANOVA (EMA Method A). FDA asks for a mixed model (SAS PROC MIXED) for replicate-design ABE.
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
| 1 | 1 | R | 4053.6 |
| 1 | 2 | T | 3970.4 |
| 1 | 3 | R | 3748.8 |
| 2 | 1 | R | 2986.2 |
| 2 | 2 | T | 2378.8 |
| 2 | 3 | R | 2804.6 |
| 3 | 1 | R | 3464.4 |
| 3 | 2 | R | 3340.2 |
| 3 | 3 | T | 4028.8 |
| 4 | 1 | T | 4105 |
| 4 | 2 | R | 3191.2 |
| 4 | 3 | R | 3803.6 |
| 5 | 1 | T | 4767.8 |
| 5 | 2 | R | 4542.6 |
| 5 | 3 | R | 3940 |
| 6 | 1 | R | 3050.8 |
| 6 | 2 | R | 3027.2 |
| 6 | 3 | T | 2419.6 |
| 7 | 1 | R | 2530.2 |
| 7 | 2 | T | 3072 |
| 7 | 3 | R | 2962.6 |
| 8 | 1 | T | 2205 |
| 8 | 2 | R | 2041.4 |
| 8 | 3 | R | 2018 |
| 9 | 1 | R | 4647.6 |
| 9 | 2 | T | 4159.6 |
| 9 | 3 | R | 3400 |
| 10 | 1 | T | 2228.2 |
| 10 | 2 | R | 2360.4 |
| 10 | 3 | R | 2221.2 |
| 11 | 1 | R | 1863.8 |
| 11 | 2 | R | 2212.4 |
| 11 | 3 | T | 2394.4 |
| 12 | 1 | R | 2278.4 |
| 12 | 2 | R | 3170.4 |
| 12 | 3 | T | 3927.2 |
| 13 | 1 | R | 2640.4 |
| 13 | 2 | R | 2430.4 |
| 13 | 3 | T | 2869.2 |
| 14 | 1 | R | 3030.8 |
| 14 | 2 | T | 2459.8 |
| 14 | 3 | R | 2970.4 |
| 15 | 1 | R | 2254.4 |
| 15 | 2 | T | 1994.8 |
| 15 | 3 | R | 2724.4 |
| 16 | 1 | T | 2959.6 |
| 16 | 2 | R | 3442 |
| 16 | 3 | R | 3342.6 |
| 17 | 1 | T | 2396.8 |
| 17 | 2 | R | 2659.4 |
| 17 | 3 | R | 2172 |
| 18 | 1 | R | 2725 |
| 18 | 2 | R | 2805.6 |
| 18 | 3 | T | 3146.6 |
| 19 | 1 | R | 2418.8 |
| 19 | 2 | T | 2749.8 |
| 19 | 3 | R | 2504 |
| 20 | 1 | R | 2662.4 |
| 20 | 2 | R | 2929.8 |
| 20 | 3 | T | 3037.2 |
| 21 | 1 | R | 2869.6 |
| 21 | 2 | R | 2666.4 |
| 21 | 3 | T | 3069 |
| 22 | 1 | T | 2949 |
| 22 | 2 | R | 2926.8 |
| 22 | 3 | R | 2855.4 |
| 23 | 1 | T | 3154.8 |
| 23 | 2 | R | 3185.6 |
| 23 | 3 | R | 3548.6 |
| 24 | 1 | R | 1874.8 |
| 24 | 2 | T | 1808.8 |
| 24 | 3 | R | 2730.8 |
