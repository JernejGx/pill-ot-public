# Average bioequivalence (ABE), replicate design, FDA mixed model (SAS PROC MIXED FA0(2)) — Meets the criterion

## 1. Result

**Meets the criterion.** ABE when the 90% CI of the T/R ratio lies within 80.00-125.00% (here 107.10-124.89%, PE 115.66%).

| Quantity | Value |
|---|---|
| geometric_mean_T | 2514.965789 |
| geometric_mean_R | 2156.865422 |
| point_estimate | 1.156576479 |
| ci_lower | 1.071044105 |
| ci_upper | 1.248939371 |
| df | 207.7349619 |
| s2_wt | 0.1173942081 |
| s2_wr | 0.202118093 |
| m2reml | 530.144513 |
| subjects | 77 |

## 2. Method

Average bioequivalence (ABE), replicate design, FDA mixed model (SAS PROC MIXED FA0(2)).

- FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026), and the replicate-design PSGs (e.g. progesterone 019781): SAS PROC MIXED, RANDOM TRT/TYPE=FA0(2), REPEATED/GRP=TRT, DDFM=SATTERTH.
- Answer keys: SPSS MIXED results in the ReplicateBE.jl validation table (Arnautov, github.com/PharmCat/ReplicateBE.jl), incl. EMA dataset I; Phoenix/WinNonlin for EMA dataset I (forum.bebac.at entry 8245).

## 3. Data

- Source: EMA dataset I as natural logs (DF4 of the ReplicateBE.jl validation set)
- Rows used: 298; columns: subject, period, treatment, value, sequence
- Rows excluded: 0
- SHA-256 of the data as used (CSV in Appendix A): `48e9213d028be6fcccc07f45fb4c64ad83944ba75e33103a4f6bd004da38441b`

## 4. Settings

| Setting | Value |
|---|---|
| log-transform | False |
| alpha | 0.05 |
| limits | 0.8-1.25 |
| covariance | FA0(2) / unstructured G, residual by formulation |
| estimation | REML |
| df | Satterthwaite |

## 5. Procedure

1. Take the natural log of each value; drop missing values (the subject keeps its other periods).
2. Fit the mixed model by REML: fixed sequence, period, formulation; a random (T, R) effect per subject with unstructured covariance G; separate within-subject variances for T and R.
3. Take the T - R estimate and its variance from the generalized least squares fit.
4. Satterthwaite degrees of freedom from the variance's sensitivity to the variance parameters.
5. Build the 90% confidence interval and back-transform.
6. ABE when the interval lies within 80.00-125.00%.

## 6. Formulas

- **model**: `ln(y) = sequence + period + formulation + subject effect for that formulation + error`
- **random effects**: `(b_T, b_R) per subject ~ N(0, G), G = [[G_TT, G_TR], [G_TR, G_RR]] (FA0(2): G = L L')`
- **within-subject**: `error variance s2_WT for T values, s2_WR for R values`
- **V**: `V_i = Z_i G Z_i' + diag(s2_W of each value), per subject i`
- **REML**: `-2 l_R = (N - p) ln(2 pi) + ln|V| + ln|X'V^-1 X| + r'V^-1 r,  r = y - X b`
- **estimate**: `b = (X'V^-1 X)^-1 X'V^-1 y;  d = T - R coefficient, var(d) = [(X'V^-1 X)^-1]_TT`
- **Satterthwaite df**: `df = 2 var(d)^2 / (g' A g),  g = d var(d) / d theta,  A = inverse observed information`
- **90% CI**: `exp(d -/+ t(1 - alpha, df) sqrt(var(d)))`
- **criterion**: `ABE when lower >= 0.80 and upper <= 1.25`

## 7. Calculation

| Quantity | Value | How |
|---|---|---|
| subjects | 77 |  |
| values | 298 | after removing missing |
| sequences | 1, 2 |  |
| G_TT | 0.6862577684 | between-subject variance, T |
| G_TR | 0.7066265931 | covariance |
| G_RR | 0.7275999852 | between-subject variance, R |
| s2_WT | 0.1173942081 | within-subject variance, T |
| s2_WR | 0.202118093 | within-subject variance, R |
| -2 REML log-likelihood | 530.144513 | incl. (N - p) ln(2 pi) |
| treatment difference | 0.14546433 | T - R on the log scale |
| SE | 0.04650123721 | sqrt(var(d)) |
| df | 207.7349619 | Satterthwaite |
| t | 1.652221807 | t(1-0.05, df) |
| lower (log scale) | 0.06863397181 |  |
| upper (log scale) | 0.2222946882 |  |
| point estimate | 1.156576479 | exp(d) |
| lower 90% CI | 1.071044105 |  |
| upper 90% CI | 1.248939371 |  |

## 8. Notes

- The between-subject covariance G is at its boundary (rank 1); as in SAS, the boundary parameter is held fixed for the Satterthwaite degrees of freedom.
- Partial replicate: T is given once per subject, so s2_WT and G_TT are not separately estimable; the T - R estimate and its CI are, as in SAS.
- A check of the calculation, not a validated analysis for a regulatory submission. Every input, formula and intermediate value is listed so it can be redone independently. It does not replace review by a qualified statistician.

## 9. Reproduce

SAS (PROC MIXED, FDA):

```
data be; infile 'data.csv' dsd firstobs=2; input subject $ sequence $ period $ treatment $ value;
  logval = log(value); run;
proc mixed data=be;
  class sequence subject period treatment;
  model logval = sequence period treatment / ddfm=satterth;
  random treatment / type=fa0(2) sub=subject g;
  repeated / grp=treatment sub=subject;
  estimate 'T vs. R' treatment -1 1 / cl alpha=0.1;   /* R before T in sort order */
run;
```

Julia (ReplicateBE.jl):

```
# nlme cannot fit FA0(2) with GRP= residuals in one call; ReplicateBE.jl (Julia) does:
#   using ReplicateBE, CSV, DataFrames
#   be = rbe(CSV.File("data.csv") |> DataFrame, dvar = :logval, subject = :subject,
#            formulation = :treatment, period = :period, sequence = :sequence)
#   confint(be)[end]
```

## 10. Software

Python 3.10.16, numpy 1.24.4, scipy 1.15.2; method `pillot/be_calc/mixed.py`.

## Appendix A. Data as used

| subject | period | treatment | value | sequence |
|---|---|---|---|---|
| 1 | 1 | R | 7.734541 | 2 |
| 1 | 2 | T | 7.578565 | 2 |
| 1 | 3 | R | 7.204848 | 2 |
| 1 | 4 | T | 7.957261 | 2 |
| 2 | 1 | T | 8.055704 | 1 |
| 2 | 2 | R | 7.859143 | 1 |
| 2 | 3 | T | 8.004011 | 1 |
| 2 | 4 | R | 7.788792 | 1 |
| 3 | 1 | T | 8.090935 | 1 |
| 3 | 2 | R | 8.088844 | 1 |
| 3 | 3 | T | 8.039332 | 1 |
| 3 | 4 | R | 8.037272 | 1 |
| 4 | 1 | T | 7.095363 | 1 |
| 4 | 2 | R | 7.175153 | 1 |
| 4 | 3 | T | 7.367153 | 1 |
| 4 | 4 | R | 7.207445 | 1 |
| 5 | 1 | R | 8.263822 | 2 |
| 5 | 2 | T | 8.898759 | 2 |
| 5 | 3 | R | 8.396078 | 2 |
| 5 | 4 | T | 8.108587 | 2 |
| 6 | 1 | R | 6.885591 | 2 |
| 6 | 2 | T | 7.099235 | 2 |
| 6 | 3 | R | 6.881288 | 2 |
| 6 | 4 | T | 7.048213 | 2 |
| 7 | 1 | T | 7.980728 | 1 |
| 7 | 2 | R | 7.736298 | 1 |
| 7 | 3 | T | 7.821755 | 1 |
| 7 | 4 | R | 8.083063 | 1 |
| 8 | 1 | R | 7.793776 | 2 |
| 8 | 2 | T | 8.217638 | 2 |
| 8 | 3 | R | 7.544893 | 2 |
| 8 | 4 | T | 9.102657 | 2 |
| 9 | 1 | R | 8.249319 | 2 |
| 9 | 2 | T | 8.578296 | 2 |
| 9 | 3 | R | 8.66788 | 2 |
| 9 | 4 | T | 9.348004 | 2 |
| 10 | 1 | R | 8.321728 | 2 |
| 10 | 2 | T | 8.248754 | 2 |
| 10 | 3 | R | 7.807843 | 2 |
| 10 | 4 | T | 8.437448 | 2 |
| 11 | 1 | T | 8.061581 | 1 |
| 11 | 2 | R | 7.726257 | 1 |
| 11 | 4 | R | 7.440335 | 1 |
| 12 | 1 | T | 8.005427 | 1 |
| 12 | 2 | R | 7.991179 | 1 |
| 12 | 3 | T | 8.56649 | 1 |
| 12 | 4 | R | 8.228054 | 1 |
| 13 | 1 | T | 7.628372 | 1 |
| 13 | 2 | R | 6.890914 | 1 |
| 13 | 3 | T | 7.479469 | 1 |
| 13 | 4 | R | 8.099609 | 1 |
| 14 | 1 | R | 7.371879 | 2 |
| 14 | 2 | T | 7.040134 | 2 |
| 14 | 3 | R | 7.121527 | 2 |
| 14 | 4 | T | 7.159136 | 2 |
| 15 | 1 | T | 7.293358 | 1 |
| 15 | 2 | R | 7.023616 | 1 |
| 15 | 3 | T | 7.372859 | 1 |
| 15 | 4 | R | 7.469175 | 1 |
| 16 | 1 | R | 7.542288 | 2 |
| 16 | 2 | T | 7.638815 | 2 |
| 16 | 3 | R | 7.69513 | 2 |
| 16 | 4 | T | 7.693773 | 2 |
| 17 | 1 | T | 6.444386 | 1 |
| 17 | 2 | R | 6.211283 | 1 |
| 17 | 3 | T | 6.313077 | 1 |
| 17 | 4 | R | 5.945892 | 1 |
| 18 | 1 | R | 6.141951 | 2 |
| 18 | 2 | T | 7.989506 | 2 |
| 18 | 3 | R | 7.094716 | 2 |
| 18 | 4 | T | 7.671342 | 2 |
| 19 | 1 | R | 7.54394 | 2 |
| 19 | 2 | T | 8.671996 | 2 |
| 19 | 3 | R | 7.773106 | 2 |
| 19 | 4 | T | 7.422649 | 2 |
| 20 | 1 | T | 6.676378 | 1 |
| 20 | 2 | R | 7.06452 | 1 |
| 20 | 4 | R | 6.978027 | 1 |
| 21 | 1 | R | 7.642898 | 2 |
| 21 | 2 | T | 7.771995 | 2 |
| 21 | 3 | R | 7.350516 | 2 |
| 21 | 4 | T | 7.666353 | 2 |
| 22 | 1 | R | 5.663169 | 2 |
| 22 | 2 | T | 5.736508 | 2 |
| 22 | 3 | R | 5.781299 | 2 |
| 22 | 4 | T | 5.728735 | 2 |
| 23 | 1 | T | 6.263017 | 1 |
| 23 | 2 | R | 5.921149 | 1 |
| 23 | 3 | T | 6.25175 | 1 |
| 23 | 4 | R | 6.404501 | 1 |
| 24 | 1 | T | 8.677088 | 1 |
| 24 | 3 | T | 8.621153 | 1 |
| 24 | 4 | R | 8.386355 | 1 |
| 25 | 1 | T | 8.296162 | 1 |
| 25 | 2 | R | 7.548998 | 1 |
| 25 | 3 | T | 7.355782 | 1 |
| 25 | 4 | R | 8.491941 | 1 |
| 26 | 1 | T | 7.087958 | 1 |
| 26 | 2 | R | 5.801574 | 1 |
| 26 | 3 | T | 7.151611 | 1 |
| 26 | 4 | R | 5.97843 | 1 |
| 27 | 1 | R | 9.534102 | 2 |
| 27 | 2 | T | 8.938377 | 2 |
| 27 | 3 | R | 9.158346 | 2 |
| 27 | 4 | T | 9.096997 | 2 |
| 28 | 1 | R | 6.846794 | 2 |
| 28 | 2 | T | 7.080616 | 2 |
| 28 | 3 | R | 6.782215 | 2 |
| 28 | 4 | T | 7.111822 | 2 |
| 29 | 1 | R | 7.684894 | 2 |
| 29 | 2 | T | 7.883959 | 2 |
| 29 | 3 | R | 8.081865 | 2 |
| 29 | 4 | T | 8.017406 | 2 |
| 30 | 1 | T | 7.085818 | 1 |
| 30 | 2 | R | 6.717393 | 1 |
| 30 | 3 | T | 6.414082 | 1 |
| 30 | 4 | R | 6.387115 | 1 |
| 31 | 1 | R | 8.320857 | 2 |
| 31 | 2 | T | 8.90917 | 2 |
| 31 | 4 | T | 8.403267 | 2 |
| 32 | 1 | T | 6.674839 | 1 |
| 32 | 2 | R | 6.907495 | 1 |
| 32 | 3 | T | 7.072761 | 1 |
| 32 | 4 | R | 7.42593 | 1 |
| 33 | 1 | R | 8.275254 | 2 |
| 33 | 2 | T | 8.240053 | 2 |
| 33 | 3 | R | 8.150127 | 2 |
| 33 | 4 | T | 8.42872 | 2 |
| 34 | 1 | R | 7.443418 | 2 |
| 34 | 2 | T | 7.824382 | 2 |
| 34 | 3 | R | 7.141483 | 2 |
| 34 | 4 | T | 7.624824 | 2 |
| 35 | 1 | T | 6.84913 | 1 |
| 35 | 2 | R | 6.645377 | 1 |
| 35 | 3 | T | 6.743824 | 1 |
| 35 | 4 | R | 7.084964 | 1 |
| 36 | 1 | T | 7.840085 | 1 |
| 36 | 2 | R | 7.645484 | 1 |
| 36 | 3 | T | 7.856962 | 1 |
| 36 | 4 | R | 7.597888 | 1 |
| 37 | 1 | T | 6.746929 | 1 |
| 37 | 2 | R | 6.482924 | 1 |
| 37 | 3 | T | 7.771194 | 1 |
| 37 | 4 | R | 7.150999 | 1 |
| 38 | 1 | R | 8.7086 | 2 |
| 38 | 2 | T | 8.898663 | 2 |
| 38 | 3 | R | 8.81685 | 2 |
| 38 | 4 | T | 8.872165 | 2 |
| 39 | 1 | T | 8.670024 | 1 |
| 39 | 2 | R | 8.773821 | 1 |
| 39 | 3 | T | 8.9093 | 1 |
| 39 | 4 | R | 8.731795 | 1 |
| 40 | 1 | R | 7.432732 | 2 |
| 40 | 2 | T | 7.164643 | 2 |
| 40 | 3 | R | 7.328043 | 2 |
| 40 | 4 | T | 6.972213 | 2 |
| 41 | 1 | R | 7.931306 | 2 |
| 41 | 2 | T | 7.046717 | 2 |
| 41 | 3 | R | 6.777555 | 2 |
| 41 | 4 | T | 6.349873 | 2 |
| 42 | 1 | T | 8.467805 | 1 |
| 42 | 2 | R | 8.671102 | 1 |
| 42 | 4 | R | 8.33201 | 1 |
| 43 | 1 | T | 8.594021 | 1 |
| 43 | 2 | R | 8.598939 | 1 |
| 43 | 3 | T | 8.376666 | 1 |
| 43 | 4 | R | 8.413396 | 1 |
| 44 | 1 | T | 8.632502 | 1 |
| 44 | 2 | R | 8.602295 | 1 |
| 44 | 3 | T | 8.4776 | 1 |
| 44 | 4 | R | 8.509294 | 1 |
| 45 | 1 | R | 6.561992 | 2 |
| 45 | 2 | T | 8.211119 | 2 |
| 45 | 3 | R | 9.823051 | 2 |
| 45 | 4 | T | 6.911209 | 2 |
| 46 | 1 | T | 7.783491 | 1 |
| 46 | 2 | R | 7.258835 | 1 |
| 46 | 3 | T | 7.044626 | 1 |
| 46 | 4 | R | 8.518337 | 1 |
| 47 | 1 | R | 6.180182 | 2 |
| 47 | 2 | T | 6.940513 | 2 |
| 47 | 3 | R | 6.468537 | 2 |
| 47 | 4 | T | 6.515157 | 2 |
| 48 | 1 | R | 7.676511 | 2 |
| 48 | 2 | T | 8.044742 | 2 |
| 48 | 3 | R | 7.943122 | 2 |
| 48 | 4 | T | 7.955215 | 2 |
| 49 | 1 | T | 9.565322 | 1 |
| 49 | 2 | R | 10.184506 | 1 |
| 49 | 3 | T | 10.065847 | 1 |
| 49 | 4 | R | 9.963818 | 1 |
| 50 | 1 | T | 7.347454 | 1 |
| 50 | 2 | R | 7.358398 | 1 |
| 50 | 3 | T | 7.644919 | 1 |
| 50 | 4 | R | 7.299784 | 1 |
| 51 | 1 | R | 8.251779 | 2 |
| 51 | 2 | T | 8.496942 | 2 |
| 51 | 3 | R | 8.216872 | 2 |
| 51 | 4 | T | 8.644182 | 2 |
| 52 | 1 | R | 8.687091 | 2 |
| 52 | 2 | T | 6.875129 | 2 |
| 52 | 3 | R | 6.68088 | 2 |
| 52 | 4 | T | 6.84522 | 2 |
| 53 | 1 | T | 8.168622 | 1 |
| 53 | 2 | R | 7.61941 | 1 |
| 53 | 3 | T | 8.074549 | 1 |
| 53 | 4 | R | 7.974787 | 1 |
| 54 | 1 | R | 6.842854 | 2 |
| 54 | 2 | T | 8.752733 | 2 |
| 54 | 3 | R | 6.96122 | 2 |
| 54 | 4 | T | 7.476484 | 2 |
| 55 | 1 | T | 8.142639 | 1 |
| 55 | 2 | R | 8.224646 | 1 |
| 55 | 3 | T | 8.483165 | 1 |
| 55 | 4 | R | 8.104776 | 1 |
| 56 | 1 | T | 6.918834 | 1 |
| 56 | 2 | R | 6.483138 | 1 |
| 56 | 3 | T | 6.75528 | 1 |
| 56 | 4 | R | 6.811377 | 1 |
| 57 | 1 | R | 6.91109 | 2 |
| 57 | 2 | T | 8.46378 | 2 |
| 57 | 3 | R | 6.54799 | 2 |
| 57 | 4 | T | 7.825852 | 2 |
| 58 | 1 | R | 8.778994 | 2 |
| 58 | 2 | T | 8.691039 | 2 |
| 58 | 3 | R | 8.700078 | 2 |
| 58 | 4 | T | 8.759939 | 2 |
| 59 | 1 | R | 7.128961 | 2 |
| 59 | 2 | T | 7.018294 | 2 |
| 59 | 3 | R | 7.061969 | 2 |
| 59 | 4 | T | 7.885472 | 2 |
| 60 | 1 | T | 10.432044 | 1 |
| 60 | 2 | R | 10.124366 | 1 |
| 60 | 3 | T | 9.857979 | 1 |
| 60 | 4 | R | 9.457605 | 1 |
| 62 | 1 | T | 7.73215 | 1 |
| 62 | 2 | R | 7.446865 | 1 |
| 62 | 3 | T | 8.302583 | 1 |
| 62 | 4 | R | 8.137618 | 1 |
| 63 | 1 | T | 8.12466 | 1 |
| 63 | 2 | R | 7.71548 | 1 |
| 63 | 3 | T | 7.449812 | 1 |
| 63 | 4 | R | 7.758897 | 1 |
| 64 | 1 | R | 6.816013 | 2 |
| 64 | 2 | T | 7.651795 | 2 |
| 64 | 3 | R | 7.630966 | 2 |
| 64 | 4 | T | 7.310884 | 2 |
| 65 | 1 | R | 8.283479 | 2 |
| 65 | 2 | T | 8.681962 | 2 |
| 65 | 3 | R | 8.675833 | 2 |
| 65 | 4 | T | 8.531782 | 2 |
| 66 | 1 | T | 7.061077 | 1 |
| 66 | 2 | R | 7.129794 | 1 |
| 66 | 3 | T | 7.06363 | 1 |
| 66 | 4 | R | 7.170443 | 1 |
| 67 | 1 | R | 7.087908 | 2 |
| 67 | 2 | T | 7.020495 | 2 |
| 68 | 1 | R | 7.444085 | 2 |
| 68 | 2 | T | 7.836923 | 2 |
| 68 | 3 | R | 7.365825 | 2 |
| 68 | 4 | T | 7.940014 | 2 |
| 69 | 1 | T | 7.93696 | 1 |
| 69 | 2 | R | 7.805515 | 1 |
| 69 | 4 | R | 8.582014 | 1 |
| 70 | 1 | R | 8.370645 | 2 |
| 70 | 2 | T | 7.6883 | 2 |
| 70 | 3 | R | 7.408021 | 2 |
| 70 | 4 | T | 7.390379 | 2 |
| 71 | 1 | T | 6.153243 | 1 |
| 71 | 2 | R | 5.33773 | 1 |
| 72 | 1 | T | 7.648883 | 1 |
| 72 | 2 | R | 7.559955 | 1 |
| 72 | 3 | T | 7.943698 | 1 |
| 72 | 4 | R | 7.621195 | 1 |
| 73 | 1 | T | 8.804973 | 1 |
| 73 | 2 | R | 8.573543 | 1 |
| 73 | 3 | T | 8.895668 | 1 |
| 73 | 4 | R | 9.181101 | 1 |
| 74 | 1 | R | 7.619116 | 2 |
| 74 | 2 | T | 7.574579 | 2 |
| 74 | 3 | R | 7.339265 | 2 |
| 74 | 4 | T | 7.63971 | 2 |
| 75 | 1 | T | 6.642878 | 1 |
| 75 | 2 | R | 6.953015 | 1 |
| 75 | 3 | T | 7.237318 | 1 |
| 75 | 4 | R | 8.012741 | 1 |
| 76 | 1 | T | 9.400754 | 1 |
| 76 | 2 | R | 9.448918 | 1 |
| 76 | 3 | T | 9.305581 | 1 |
| 76 | 4 | R | 9.149158 | 1 |
| 77 | 1 | R | 7.017058 | 2 |
| 77 | 2 | T | 7.016879 | 2 |
| 77 | 3 | R | 7.013718 | 2 |
| 77 | 4 | T | 7.76337 | 2 |
| 78 | 1 | R | 9.921992 | 2 |
| 78 | 2 | T | 9.524392 | 2 |
| 78 | 3 | R | 9.932319 | 2 |
| 78 | 4 | T | 10.106352 | 2 |
