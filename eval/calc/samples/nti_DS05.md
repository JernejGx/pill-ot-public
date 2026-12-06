# Reference-scaled average BE for a narrow therapeutic index drug (NTI), FDA — Meets the criterion

## 1. Result

**Meets the criterion.** BE when (a) the 95% upper bound <= 0 (here -0.001443: met), (b) the unscaled 90% CI is within 80.00-125.00% (here 103.80-112.06%: met) and (c) the upper 90% limit of s_WT/s_WR <= 2.500 (here 1.4344: met).

| Quantity | Value |
|---|---|
| geometric_mean_T | 2.090035872 |
| geometric_mean_R | 1.937877314 |
| s_wr | 0.1187989376 |
| s_wt | 0.1209902034 |
| point_estimate | 1.078518158 |
| critbound | -0.001442762081 |
| ratio | 1.018445164 |
| ratio_upper | 1.434439274 |
| ci_lower | 1.038034631 |
| ci_upper | 1.12058055 |

## 2. Method

Reference-scaled average BE for a narrow therapeutic index drug (NTI), FDA.

- FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026), Appendix G (highly variable drugs) and Appendix F (narrow therapeutic index drugs), with SAS code; the same code in the progesterone (019781) and warfarin (009218) PSGs. Upper bound by Howe's Approximation I (Howe, J Am Stat Assoc 1974;69:789).
- Answer keys: Phoenix/WinNonlin with FDA's code on EMA dataset I (forum.bebac.at entry 8245) and the BEBAC reference table (entry 22547); s_WT/s_WR interval: replicateBE and the Phoenix template (entry 17757).

## 3. Data

- Source: DS05.csv of the 2020 reference set (TRRT/RTTR)
- Rows used: 104; columns: subject, period, treatment, value, sequence
- Rows excluded: 0
- SHA-256 of the data as used (CSV in Appendix A): `6b3677182544bfb9ea22514f2c8aefacfeb167b2477bcebdbb6f68c1858e4ca8`

## 4. Settings

| Setting | Value |
|---|---|
| log-transform | True |
| theta | (ln 1.11111 / 0.10)^2 = 1.110063 |
| s_WT/s_WR limit | 2.5 |
| unscaled limits | 80.00-125.00% |
| sequences | RTTR, TRRT |

## 5. Procedure

1. Take the natural log of each value.
2. Per subject: I = mean(T) - mean(R), D_R = R1 - R2, D_T = T1 - T2.
3. Fit I = sequence (estimate, SE, 90% CI); fit D_R and D_T = sequence: s2_WR and s2_WT = MSE / 2.
4. 95% upper bound of (mu_T - mu_R)^2 - theta s2_WR with theta = (ln 1.11111 / 0.1)^2 (Howe).
5. Unscaled ABE with FDA's mixed model: 90% CI within 80.00-125.00%.
6. 90% CI of s_WT / s_WR from the F distribution; upper limit <= 2.5.
7. BE when all three conditions hold.

## 6. Formulas

- **per subject**: `I = mean(T) - mean(R) (subjects with every period of their sequence);  D = R1 - R2`
- **I model**: `I = sequence + error;  est = mean of sequence means, SE = sqrt(MSE_I sum(1/n_i)) / m, df = n - m`
- **s2_WR**: `s2_WR = MSE_D / 2 from D = sequence + error,  dfd = n_D - m`
- **x, boundx**: `x = est^2 - SE^2;  boundx = max(|est - t SE|, |est + t SE|)^2,  t = t(0.95, df)`
- **y, boundy**: `y = -theta s2_WR;  boundy = y dfd / chi2(0.95, dfd)`
- **critbound**: `(x + y) + sqrt((boundx - x)^2 + (boundy - y)^2)   (95% upper bound, Howe)`
- **theta**: `HVD: (ln 1.25 / 0.25)^2;  NTI: (ln 1.11111 / 0.10)^2`
- **s_WT / s_WR (NTI)**: `90% CI: (s_WT/s_WR) / sqrt(F(0.95; nu1, nu2)), (s_WT/s_WR) / sqrt(F(0.05; nu1, nu2))`

## 7. Calculation

| Quantity | Value | How |
|---|---|---|
| subjects in I | 26 | every period of their sequence present |
| subjects in D | 26 | both R values present |
| I estimate | 0.07558802345 | mean of sequence means, log scale |
| I SE | 0.02105283353 |  |
| I df | 24 | n - m |
| I lower 90% | 0.03956910782 | t = 1.710882 |
| I upper 90% | 0.1116069391 |  |
| point estimate | 1.078518158 | exp(I estimate) |
| MSE of D | 0.02822637514 |  |
| s2_WR | 0.01411318757 | MSE / 2 |
| s_WR | 0.1187989376 |  |
| dfd | 24 | n_D - m |
| theta | 1.110062754 |  |
| x | 0.005270327489 | est^2 - SE^2 |
| boundx | 0.01245610885 | max(|lower|, |upper|)^2 |
| y | -0.01566652386 | -theta s2_WR |
| boundy | -0.01032531315 | y dfd / chi2(0.95, dfd) |
| critbound | -0.001442762081 | 95% upper bound (Howe); must be <= 0 |
| subjects in D_T | 26 | both T values present |
| s2_WT | 0.01463862933 | MSE of T1 - T2, / 2 |
| s_WT / s_WR | 1.018445164 | nu1 = 24, nu2 = 24 |
| lower 90% of s_WT / s_WR | 0.7230912944 | / sqrt(F(0.95; nu1, nu2)) |
| upper 90% of s_WT / s_WR | 1.434439274 | / sqrt(F(0.05; nu1, nu2)); must be <= 2.5 |
| unscaled lower 90% CI | 1.038034631 | FDA mixed model |
| unscaled upper 90% CI | 1.12058055 |  |

## 8. Notes

- No sequence column: sequences taken from each subject's treatment order by period.
- The between-subject covariance G is at its boundary (rank 1); as in SAS, the boundary parameter is held fixed for the Satterthwaite degrees of freedom.
- A check of the calculation, not a validated analysis for a regulatory submission. Every input, formula and intermediate value is listed so it can be redone independently. It does not replace review by a qualified statistician.

## 9. Reproduce

SAS (FDA):

```
/* FDA's code (statistics guidance, Appendix G; fully replicate TRTR/RTRT shown) */
data scavbe; merge test1 test2 ref1 ref2; by seq subj;
  ilat = 0.5*(lat1t+lat2t-lat1r-lat2r); dlat = lat1r-lat2r; run;
proc mixed data=scavbe; class seq; model ilat=seq/ddfm=satterth;
  estimate 'average' intercept 1 seq 0.5 0.5 / e cl alpha=0.1; ods output Estimates=iout2; run;
proc mixed data=scavbe; class seq; model dlat=seq/ddfm=satterth;
  estimate 'average' intercept 1 seq 0.5 0.5 / e cl alpha=0.1;
  ods output CovParms=dout1 Estimates=dout2; run;
/* pointest=exp(estimate); x=estimate**2-stderr**2; boundx=(max(abs(lower),abs(upper)))**2;
   s2wr=estimate/2 (residual, DOUT1); dfd=df (DOUT2);
   theta=((log(1.25))/0.25)**2;   NTI: theta=((log(1.11111))/0.1)**2;
   y=-theta*s2wr; boundy=y*dfd/cinv(0.95,dfd);
   critbound=(x+y)+sqrt(((boundx-x)**2)+((boundy-y)**2)); */
```

## 10. Software

Python 3.10.16, numpy 1.24.4, scipy 1.15.2; method `pillot/be_calc/rsabe.py`.

## Appendix A. Data as used

| subject | period | treatment | value | sequence |
|---|---|---|---|---|
| 1 | 1 | R | 1.63 | RTTR |
| 1 | 2 | T | 1.55 | RTTR |
| 1 | 3 | T | 2.2 | RTTR |
| 1 | 4 | R | 2.09 | RTTR |
| 2 | 1 | R | 2.26 | RTTR |
| 2 | 2 | T | 2.5 | RTTR |
| 2 | 3 | T | 1.98 | RTTR |
| 2 | 4 | R | 2.41 | RTTR |
| 3 | 1 | T | 1.5 | TRRT |
| 3 | 2 | R | 1.72 | TRRT |
| 3 | 3 | R | 1.37 | TRRT |
| 3 | 4 | T | 1.52 | TRRT |
| 4 | 1 | T | 2.64 | TRRT |
| 4 | 2 | R | 2.42 | TRRT |
| 4 | 3 | R | 2.2 | TRRT |
| 4 | 4 | T | 2.33 | TRRT |
| 5 | 1 | R | 1.97 | RTTR |
| 5 | 2 | T | 2.3 | RTTR |
| 5 | 3 | T | 2.28 | RTTR |
| 5 | 4 | R | 1.88 | RTTR |
| 6 | 1 | T | 1.62 | TRRT |
| 6 | 2 | R | 1.91 | TRRT |
| 6 | 3 | R | 1.69 | TRRT |
| 6 | 4 | T | 2.15 | TRRT |
| 7 | 1 | T | 2.83 | TRRT |
| 7 | 2 | R | 3.23 | TRRT |
| 7 | 3 | R | 2.6 | TRRT |
| 7 | 4 | T | 3.38 | TRRT |
| 8 | 1 | R | 1.85 | RTTR |
| 8 | 2 | T | 2.87 | RTTR |
| 8 | 3 | T | 2.18 | RTTR |
| 8 | 4 | R | 2.31 | RTTR |
| 9 | 1 | R | 2.17 | RTTR |
| 9 | 2 | T | 1.81 | RTTR |
| 9 | 3 | T | 1.91 | RTTR |
| 9 | 4 | R | 2.22 | RTTR |
| 10 | 1 | T | 1.74 | TRRT |
| 10 | 2 | R | 1.66 | TRRT |
| 10 | 3 | R | 2.23 | TRRT |
| 10 | 4 | T | 2.17 | TRRT |
| 11 | 1 | T | 2.3 | TRRT |
| 11 | 2 | R | 2.25 | TRRT |
| 11 | 3 | R | 2.6 | TRRT |
| 11 | 4 | T | 2.53 | TRRT |
| 12 | 1 | R | 1.99 | RTTR |
| 12 | 2 | T | 2.35 | RTTR |
| 12 | 3 | T | 2.31 | RTTR |
| 12 | 4 | R | 1.73 | RTTR |
| 13 | 1 | T | 1.92 | TRRT |
| 13 | 2 | R | 2.01 | TRRT |
| 13 | 3 | R | 1.84 | TRRT |
| 13 | 4 | T | 2.06 | TRRT |
| 14 | 1 | R | 1.81 | RTTR |
| 14 | 2 | T | 2.23 | RTTR |
| 14 | 3 | T | 1.98 | RTTR |
| 14 | 4 | R | 2.15 | RTTR |
| 15 | 1 | R | 1.57 | RTTR |
| 15 | 2 | T | 1.56 | RTTR |
| 15 | 3 | T | 1.55 | RTTR |
| 15 | 4 | R | 1.8 | RTTR |
| 16 | 1 | T | 2.1 | TRRT |
| 16 | 2 | R | 2.58 | TRRT |
| 16 | 3 | R | 2.32 | TRRT |
| 16 | 4 | T | 2.37 | TRRT |
| 17 | 1 | R | 1.39 | RTTR |
| 17 | 2 | T | 1.52 | RTTR |
| 17 | 3 | T | 1.58 | RTTR |
| 17 | 4 | R | 1.33 | RTTR |
| 18 | 1 | T | 2.22 | TRRT |
| 18 | 2 | R | 2.11 | TRRT |
| 18 | 3 | R | 1.79 | TRRT |
| 18 | 4 | T | 2.81 | TRRT |
| 19 | 1 | R | 2.52 | RTTR |
| 19 | 2 | T | 2.71 | RTTR |
| 19 | 3 | T | 2.47 | RTTR |
| 19 | 4 | R | 1.9 | RTTR |
| 20 | 1 | R | 1.94 | RTTR |
| 20 | 2 | T | 2.15 | RTTR |
| 20 | 3 | T | 2.34 | RTTR |
| 20 | 4 | R | 1.74 | RTTR |
| 21 | 1 | T | 2.27 | TRRT |
| 21 | 2 | R | 1.96 | TRRT |
| 21 | 3 | R | 1.88 | TRRT |
| 21 | 4 | T | 2.03 | TRRT |
| 22 | 1 | T | 2.24 | TRRT |
| 22 | 2 | R | 2.26 | TRRT |
| 22 | 3 | R | 1.79 | TRRT |
| 22 | 4 | T | 2.53 | TRRT |
| 23 | 1 | T | 1.67 | TRRT |
| 23 | 2 | R | 1.62 | TRRT |
| 23 | 3 | R | 2.05 | TRRT |
| 23 | 4 | T | 2.48 | TRRT |
| 24 | 1 | R | 1.55 | RTTR |
| 24 | 2 | T | 2.09 | RTTR |
| 24 | 3 | T | 1.87 | RTTR |
| 24 | 4 | R | 1.75 | RTTR |
| 25 | 1 | R | 1.73 | RTTR |
| 25 | 2 | T | 1.55 | RTTR |
| 25 | 3 | T | 2.13 | RTTR |
| 25 | 4 | R | 1.52 | RTTR |
| 26 | 1 | T | 1.76 | TRRT |
| 26 | 2 | R | 1.73 | TRRT |
| 26 | 3 | R | 1.45 | TRRT |
| 26 | 4 | T | 1.6 | TRRT |
