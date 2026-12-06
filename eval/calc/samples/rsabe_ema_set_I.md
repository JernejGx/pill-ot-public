# Reference-scaled average BE (RSABE), highly variable drug, FDA — Meets the criterion

## 1. Result

**Meets the criterion.** s_WR 0.4464 >= 0.294, so reference-scaled: BE when the 95% upper bound <= 0 (here -0.09208) and the point estimate is within 0.8000-1.2500 (here 1.1546).

| Quantity | Value |
|---|---|
| geometric_mean_T | 2514.965766 |
| geometric_mean_R | 2156.865512 |
| s_wr | 0.4464454621 |
| cv_wr | 0.4696430716 |
| point_estimate | 1.154613074 |
| critbound | -0.09207633223 |
| scaled | True |

## 2. Method

Reference-scaled average BE (RSABE), highly variable drug, FDA.

- FDA, Statistical Approaches to Establishing Bioequivalence (guidance for industry, final May 2026), Appendix G (highly variable drugs) and Appendix F (narrow therapeutic index drugs), with SAS code; the same code in the progesterone (019781) and warfarin (009218) PSGs. Upper bound by Howe's Approximation I (Howe, J Am Stat Assoc 1974;69:789).
- Answer keys: Phoenix/WinNonlin with FDA's code on EMA dataset I (forum.bebac.at entry 8245) and the BEBAC reference table (entry 22547); s_WT/s_WR interval: replicateBE and the Phoenix template (entry 17757).

## 3. Data

- Source: EMA dataset I (DS01.csv, 2020 reference set)
- Rows used: 298; columns: subject, period, treatment, value, sequence
- Rows excluded: 0
- SHA-256 of the data as used (CSV in Appendix A): `c2a94079400d36fcb00b2be08bc5668585005ecaec6fd32038c1a853be92501d`

## 4. Settings

| Setting | Value |
|---|---|
| log-transform | True |
| theta | (ln 1.25 / 0.25)^2 = 0.796689 |
| s_WR cut-off | 0.294 |
| point estimate limits | 0.8000-1.2500 |
| sequences | RTRT, TRTR |

## 5. Procedure

1. Take the natural log of each value.
2. Per subject: I = mean of T values - mean of R values (subjects with every period of their sequence); D = R1 - R2 (subjects with both R values).
3. Fit I = sequence: the estimate is the mean of the sequence means, with its SE and 90% CI.
4. Fit D = sequence: s2_WR = residual mean square / 2, dfd = its degrees of freedom.
5. If s_WR < 0.294, use unscaled ABE (FDA's mixed model) instead.
6. Else: x, boundx, y, boundy and the 95% upper bound (Howe's approximation).
7. BE when the bound is <= 0 and the point estimate is within 0.8000-1.2500.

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
| subjects in I | 69 | every period of their sequence present |
| subjects in D | 73 | both R values present |
| I estimate | 0.1437652874 | mean of sequence means, log scale |
| I SE | 0.0490802332 |  |
| I df | 67 | n - m |
| I lower 90% | 0.06190357555 | t = 1.667916 |
| I upper 90% | 0.2256269992 |  |
| point estimate | 1.154613074 | exp(I estimate) |
| MSE of D | 0.3986271012 |  |
| s2_WR | 0.1993135506 | MSE / 2 |
| s_WR | 0.4464454621 |  |
| dfd | 71 | n_D - m |
| theta | 0.7966887119 |  |
| x | 0.01825958857 | est^2 - SE^2 |
| boundx | 0.05090754278 | max(|lower|, |upper|)^2 |
| y | -0.1587908559 | -theta s2_WR |
| boundy | -0.1229859425 | y dfd / chi2(0.95, dfd) |
| critbound | -0.09207633223 | 95% upper bound (Howe); must be <= 0 |

## 8. Notes

- No sequence column: sequences taken from each subject's treatment order by period.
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
| 1 | 1 | R | 2285.96 | RTRT |
| 1 | 2 | T | 1955.82 | RTRT |
| 1 | 3 | R | 1345.94 | RTRT |
| 1 | 4 | T | 2856.24 | RTRT |
| 2 | 1 | T | 3151.72 | TRTR |
| 2 | 2 | R | 2589.3 | TRTR |
| 2 | 3 | T | 2992.94 | TRTR |
| 2 | 4 | R | 2413.4 | TRTR |
| 3 | 1 | T | 3264.74 | TRTR |
| 3 | 2 | R | 3257.92 | TRTR |
| 3 | 3 | T | 3100.54 | TRTR |
| 3 | 4 | R | 3094.16 | TRTR |
| 4 | 1 | T | 1206.36 | TRTR |
| 4 | 2 | R | 1306.56 | TRTR |
| 4 | 3 | T | 1583.12 | TRTR |
| 4 | 4 | R | 1349.44 | TRTR |
| 5 | 1 | R | 3880.9 | RTRT |
| 5 | 2 | T | 7322.88 | RTRT |
| 5 | 3 | R | 4429.66 | RTRT |
| 5 | 4 | T | 3322.88 | RTRT |
| 6 | 1 | R | 978.08 | RTRT |
| 6 | 2 | T | 1211.04 | RTRT |
| 6 | 3 | R | 973.88 | RTRT |
| 6 | 4 | T | 1150.8 | RTRT |
| 7 | 1 | T | 2924.06 | TRTR |
| 7 | 2 | R | 2289.98 | TRTR |
| 7 | 3 | T | 2494.28 | TRTR |
| 7 | 4 | R | 3239.14 | TRTR |
| 8 | 1 | R | 2425.46 | RTRT |
| 8 | 2 | T | 3705.74 | RTRT |
| 8 | 3 | R | 1891.06 | RTRT |
| 8 | 4 | T | 8979.12 | RTRT |
| 9 | 1 | R | 3825.02 | RTRT |
| 9 | 2 | T | 5315.04 | RTRT |
| 9 | 3 | R | 5813.16 | RTRT |
| 9 | 4 | T | 11475.9 | RTRT |
| 10 | 1 | R | 4112.26 | RTRT |
| 10 | 2 | T | 3822.86 | RTRT |
| 10 | 3 | R | 2459.82 | RTRT |
| 10 | 4 | T | 4616.76 | RTRT |
| 11 | 1 | T | 3170.3 | TRTR |
| 11 | 2 | R | 2267.1 | TRTR |
| 11 | 4 | R | 1703.32 | TRTR |
| 12 | 1 | T | 2997.18 | TRTR |
| 12 | 2 | R | 2954.78 | TRTR |
| 12 | 3 | T | 5252.66 | TRTR |
| 12 | 4 | R | 3744.54 | TRTR |
| 13 | 1 | T | 2055.7 | TRTR |
| 13 | 2 | R | 983.3 | TRTR |
| 13 | 3 | T | 1771.3 | TRTR |
| 13 | 4 | R | 3293.18 | TRTR |
| 14 | 1 | R | 1590.62 | RTRT |
| 14 | 2 | T | 1141.54 | RTRT |
| 14 | 3 | R | 1238.34 | RTRT |
| 14 | 4 | T | 1285.8 | RTRT |
| 15 | 1 | T | 1470.5 | TRTR |
| 15 | 2 | R | 1122.84 | TRTR |
| 15 | 3 | T | 1592.18 | TRTR |
| 15 | 4 | R | 1753.16 | TRTR |
| 16 | 1 | R | 1886.14 | RTRT |
| 16 | 2 | T | 2077.28 | RTRT |
| 16 | 3 | R | 2197.62 | RTRT |
| 16 | 4 | T | 2194.64 | RTRT |
| 17 | 1 | T | 629.16 | TRTR |
| 17 | 2 | R | 498.34 | TRTR |
| 17 | 3 | T | 551.74 | TRTR |
| 17 | 4 | R | 382.18 | TRTR |
| 18 | 1 | R | 464.96 | RTRT |
| 18 | 2 | T | 2949.84 | RTRT |
| 18 | 3 | R | 1205.58 | RTRT |
| 18 | 4 | T | 2145.96 | RTRT |
| 19 | 1 | R | 1889.26 | RTRT |
| 19 | 2 | T | 5837.14 | RTRT |
| 19 | 3 | R | 2375.84 | RTRT |
| 19 | 4 | T | 1673.46 | RTRT |
| 20 | 1 | T | 793.44 | TRTR |
| 20 | 2 | R | 1169.72 | TRTR |
| 20 | 4 | R | 1072.8 | TRTR |
| 21 | 1 | R | 2085.78 | RTRT |
| 21 | 2 | T | 2373.2 | RTRT |
| 21 | 3 | R | 1557 | RTRT |
| 21 | 4 | T | 2135.28 | RTRT |
| 22 | 1 | R | 288.06 | RTRT |
| 22 | 2 | T | 309.98 | RTRT |
| 22 | 3 | R | 324.18 | RTRT |
| 22 | 4 | T | 307.58 | RTRT |
| 23 | 1 | T | 524.8 | TRTR |
| 23 | 2 | R | 372.84 | TRTR |
| 23 | 3 | T | 518.92 | TRTR |
| 23 | 4 | R | 604.56 | TRTR |
| 24 | 1 | T | 5866.94 | TRTR |
| 24 | 3 | T | 5547.78 | TRTR |
| 24 | 4 | R | 4386.8 | TRTR |
| 25 | 1 | T | 4008.46 | TRTR |
| 25 | 2 | R | 1898.84 | TRTR |
| 25 | 3 | T | 1565.22 | TRTR |
| 25 | 4 | R | 4875.32 | TRTR |
| 26 | 1 | T | 1197.46 | TRTR |
| 26 | 2 | R | 330.82 | TRTR |
| 26 | 3 | T | 1276.16 | TRTR |
| 26 | 4 | R | 394.82 | TRTR |
| 27 | 1 | R | 13823.18 | RTRT |
| 27 | 2 | T | 7618.82 | RTRT |
| 27 | 3 | R | 9493.34 | RTRT |
| 27 | 4 | T | 8928.44 | RTRT |
| 28 | 1 | R | 940.86 | RTRT |
| 28 | 2 | T | 1188.7 | RTRT |
| 28 | 3 | R | 882.02 | RTRT |
| 28 | 4 | T | 1226.38 | RTRT |
| 29 | 1 | R | 2175.24 | RTRT |
| 29 | 2 | T | 2654.36 | RTRT |
| 29 | 3 | R | 3235.26 | RTRT |
| 29 | 4 | T | 3033.3 | RTRT |
| 30 | 1 | T | 1194.9 | TRTR |
| 30 | 2 | R | 826.66 | TRTR |
| 30 | 3 | T | 610.38 | TRTR |
| 30 | 4 | R | 594.14 | TRTR |
| 31 | 1 | R | 4108.68 | RTRT |
| 31 | 2 | T | 7399.52 | RTRT |
| 31 | 4 | T | 4461.62 | RTRT |
| 32 | 1 | T | 792.22 | TRTR |
| 32 | 2 | R | 999.74 | TRTR |
| 32 | 3 | T | 1179.4 | TRTR |
| 32 | 4 | R | 1678.96 | TRTR |
| 33 | 1 | R | 3925.52 | RTRT |
| 33 | 2 | T | 3789.74 | RTRT |
| 33 | 3 | R | 3463.82 | RTRT |
| 33 | 4 | T | 4576.64 | RTRT |
| 34 | 1 | R | 1708.58 | RTRT |
| 34 | 2 | T | 2500.84 | RTRT |
| 34 | 3 | R | 1263.3 | RTRT |
| 34 | 4 | T | 2048.42 | RTRT |
| 35 | 1 | T | 943.06 | TRTR |
| 35 | 2 | R | 769.22 | TRTR |
| 35 | 3 | T | 848.8 | TRTR |
| 35 | 4 | R | 1193.88 | TRTR |
| 36 | 1 | T | 2540.42 | TRTR |
| 36 | 2 | R | 2091.18 | TRTR |
| 36 | 3 | T | 2583.66 | TRTR |
| 36 | 4 | R | 1993.98 | TRTR |
| 37 | 1 | T | 851.44 | TRTR |
| 37 | 2 | R | 653.88 | TRTR |
| 37 | 3 | T | 2371.3 | TRTR |
| 37 | 4 | R | 1275.38 | TRTR |
| 38 | 1 | R | 6054.76 | RTRT |
| 38 | 2 | T | 7322.18 | RTRT |
| 38 | 3 | R | 6746.98 | RTRT |
| 38 | 4 | T | 7130.7 | RTRT |
| 39 | 1 | T | 5825.64 | TRTR |
| 39 | 2 | R | 6462.82 | TRTR |
| 39 | 3 | T | 7400.48 | TRTR |
| 39 | 4 | R | 6196.84 | TRTR |
| 40 | 1 | R | 1690.42 | RTRT |
| 40 | 2 | T | 1292.9 | RTRT |
| 40 | 3 | R | 1522.4 | RTRT |
| 40 | 4 | T | 1066.58 | RTRT |
| 41 | 1 | R | 2783.06 | RTRT |
| 41 | 2 | T | 1149.08 | RTRT |
| 41 | 3 | R | 877.92 | RTRT |
| 41 | 4 | T | 572.42 | RTRT |
| 42 | 1 | T | 4759.06 | TRTR |
| 42 | 2 | R | 5831.92 | TRTR |
| 42 | 4 | R | 4154.76 | TRTR |
| 43 | 1 | T | 5399.28 | TRTR |
| 43 | 2 | R | 5425.9 | TRTR |
| 43 | 3 | T | 4344.5 | TRTR |
| 43 | 4 | R | 4507.04 | TRTR |
| 44 | 1 | T | 5611.1 | TRTR |
| 44 | 2 | R | 5444.14 | TRTR |
| 44 | 3 | T | 4805.9 | TRTR |
| 44 | 4 | R | 4960.66 | TRTR |
| 45 | 1 | R | 707.68 | RTRT |
| 45 | 2 | T | 3681.66 | RTRT |
| 45 | 3 | R | 18454.26 | RTRT |
| 45 | 4 | T | 1003.46 | RTRT |
| 46 | 1 | T | 2400.64 | TRTR |
| 46 | 2 | R | 1420.6 | TRTR |
| 46 | 3 | T | 1146.68 | TRTR |
| 46 | 4 | R | 5005.72 | TRTR |
| 47 | 1 | R | 483.08 | RTRT |
| 47 | 2 | T | 1033.3 | RTRT |
| 47 | 3 | R | 644.54 | RTRT |
| 47 | 4 | T | 675.3 | RTRT |
| 48 | 1 | R | 2157.08 | RTRT |
| 48 | 2 | T | 3117.36 | RTRT |
| 48 | 3 | R | 2816.14 | RTRT |
| 48 | 4 | T | 2850.4 | RTRT |
| 49 | 1 | T | 14261.54 | TRTR |
| 49 | 2 | R | 26489.56 | TRTR |
| 49 | 3 | T | 23525.66 | TRTR |
| 49 | 4 | R | 21243.76 | TRTR |
| 50 | 1 | T | 1552.24 | TRTR |
| 50 | 2 | R | 1569.32 | TRTR |
| 50 | 3 | T | 2090 | TRTR |
| 50 | 4 | R | 1479.98 | TRTR |
| 51 | 1 | R | 3834.44 | RTRT |
| 51 | 2 | T | 4899.76 | RTRT |
| 51 | 3 | R | 3702.9 | RTRT |
| 51 | 4 | T | 5677.02 | RTRT |
| 52 | 1 | R | 5925.92 | RTRT |
| 52 | 2 | T | 967.9 | RTRT |
| 52 | 3 | R | 797.02 | RTRT |
| 52 | 4 | T | 939.38 | RTRT |
| 53 | 1 | T | 3528.48 | TRTR |
| 53 | 2 | R | 2037.36 | TRTR |
| 53 | 3 | T | 3211.68 | TRTR |
| 53 | 4 | R | 2906.74 | TRTR |
| 54 | 1 | R | 937.16 | RTRT |
| 54 | 2 | T | 6327.96 | RTRT |
| 54 | 3 | R | 1054.92 | RTRT |
| 54 | 4 | T | 1766.02 | RTRT |
| 55 | 1 | T | 3437.98 | TRTR |
| 55 | 2 | R | 3731.8 | TRTR |
| 55 | 3 | T | 4832.72 | TRTR |
| 55 | 4 | R | 3310.24 | TRTR |
| 56 | 1 | T | 1011.14 | TRTR |
| 56 | 2 | R | 654.02 | TRTR |
| 56 | 3 | T | 858.58 | TRTR |
| 56 | 4 | R | 908.12 | TRTR |
| 57 | 1 | R | 1003.34 | RTRT |
| 57 | 2 | T | 4739.94 | RTRT |
| 57 | 3 | R | 697.84 | RTRT |
| 57 | 4 | T | 2504.52 | RTRT |
| 58 | 1 | R | 6496.34 | RTRT |
| 58 | 2 | T | 5949.36 | RTRT |
| 58 | 3 | R | 6003.38 | RTRT |
| 58 | 4 | T | 6373.72 | RTRT |
| 59 | 1 | R | 1247.58 | RTRT |
| 59 | 2 | T | 1116.88 | RTRT |
| 59 | 3 | R | 1166.74 | RTRT |
| 59 | 4 | T | 2658.38 | RTRT |
| 60 | 1 | T | 33929.62 | TRTR |
| 60 | 2 | R | 24943.44 | TRTR |
| 60 | 3 | T | 19110.22 | TRTR |
| 60 | 4 | R | 12805.18 | TRTR |
| 62 | 1 | T | 2280.5 | TRTR |
| 62 | 2 | R | 1714.48 | TRTR |
| 62 | 3 | T | 4034.28 | TRTR |
| 62 | 4 | R | 3420.76 | TRTR |
| 63 | 1 | T | 3376.72 | TRTR |
| 63 | 2 | R | 2242.8 | TRTR |
| 63 | 3 | T | 1719.54 | TRTR |
| 63 | 4 | R | 2342.32 | TRTR |
| 64 | 1 | R | 912.34 | RTRT |
| 64 | 2 | T | 2104.42 | RTRT |
| 64 | 3 | R | 2061.04 | RTRT |
| 64 | 4 | T | 1496.5 | RTRT |
| 65 | 1 | R | 3957.94 | RTRT |
| 65 | 2 | T | 5895.6 | RTRT |
| 65 | 3 | R | 5859.58 | RTRT |
| 65 | 4 | T | 5073.48 | RTRT |
| 66 | 1 | T | 1165.7 | TRTR |
| 66 | 2 | R | 1248.62 | TRTR |
| 66 | 3 | T | 1168.68 | TRTR |
| 66 | 4 | R | 1300.42 | TRTR |
| 67 | 1 | R | 1197.4 | RTRT |
| 67 | 2 | T | 1119.34 | RTRT |
| 68 | 1 | R | 1709.72 | RTRT |
| 68 | 2 | T | 2532.4 | RTRT |
| 68 | 3 | R | 1581.02 | RTRT |
| 68 | 4 | T | 2807.4 | RTRT |
| 69 | 1 | T | 2798.84 | TRTR |
| 69 | 2 | R | 2454.1 | TRTR |
| 69 | 4 | R | 5334.84 | TRTR |
| 70 | 1 | R | 4318.42 | RTRT |
| 70 | 2 | T | 2182.66 | RTRT |
| 70 | 3 | R | 1649.16 | RTRT |
| 70 | 4 | T | 1620.32 | RTRT |
| 71 | 1 | T | 470.24 | TRTR |
| 71 | 2 | R | 208.04 | TRTR |
| 72 | 1 | T | 2098.3 | TRTR |
| 72 | 2 | R | 1919.76 | TRTR |
| 72 | 3 | T | 2817.76 | TRTR |
| 72 | 4 | R | 2041 | TRTR |
| 73 | 1 | T | 6667.32 | TRTR |
| 73 | 2 | R | 5289.84 | TRTR |
| 73 | 3 | T | 7300.28 | TRTR |
| 73 | 4 | R | 9711.84 | TRTR |
| 74 | 1 | R | 2036.76 | RTRT |
| 74 | 2 | T | 1948.04 | RTRT |
| 74 | 3 | R | 1539.58 | RTRT |
| 74 | 4 | T | 2079.14 | RTRT |
| 75 | 1 | T | 767.3 | TRTR |
| 75 | 2 | R | 1046.3 | TRTR |
| 75 | 3 | T | 1390.36 | TRTR |
| 75 | 4 | R | 3019.18 | TRTR |
| 76 | 1 | T | 12097.5 | TRTR |
| 76 | 2 | R | 12694.42 | TRTR |
| 76 | 3 | T | 10999.24 | TRTR |
| 76 | 4 | R | 9406.52 | TRTR |
| 77 | 1 | R | 1115.5 | RTRT |
| 77 | 2 | T | 1115.3 | RTRT |
| 77 | 3 | R | 1111.78 | RTRT |
| 77 | 4 | T | 2352.82 | RTRT |
| 78 | 1 | R | 20373.54 | RTRT |
| 78 | 2 | T | 13689.6 | RTRT |
| 78 | 3 | R | 20585.02 | RTRT |
| 78 | 4 | T | 24498.14 | RTRT |
