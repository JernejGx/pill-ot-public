# Dissolution similarity factor f2 (FDA time-point rule) — Meets the criterion

## 1. Result

**Meets the criterion.** Similar when f2 >= 50 (here 60.03) and the variability allows f2.

| Quantity | Value |
|---|---|
| f2 | 60.02987673 |
| time_points | [30.0, 60.0, 90.0, 180.0] |
| similar | True |
| rule | FDA |
| f2_other_reading | 57.46923812 |
| other_reading | FDA-either |

## 2. Method

Dissolution similarity factor f2 (FDA time-point rule).

- FDA, Dissolution Testing of Immediate Release Solid Oral Dosage Forms (1997), f2 and the 85% rule; FDA SUPAC-IR (1995).
- EMA, Guideline on the Investigation of Bioequivalence (CPMP/EWP/QWP/1401/98 Rev. 1), Appendix I; Clinical pharmacology and PK Q&A 3.11 (> 85% rule).
- Answer key: Shah VP et al., In vitro dissolution profile comparison - statistics and analysis of the similarity factor, f2. Pharm Res 1998;15:889.

## 3. Data

- Source: Shah et al. 1998, test batch 1 against the reference
- Rows used: 96; columns: product, unit, time, value
- Rows excluded: 0
- SHA-256 of the data as used (CSV in Appendix A): `f0029b39a5970cb2783d709591eab345592c0354dfa5e3ad099061a4932928b5`

## 4. Settings

| Setting | Value |
|---|---|
| 85% rule | FDA: one point after both means reach 85% (conventional reading) |
| f2 limit | 50 |
| early points (CV limit 20%) | the first point used |
| CV limit early % | 20 |
| CV limit later % | 10 |
| units T | 12 |
| units R | 12 |

## 5. Procedure

1. Average the units of each product at every time point; compute the CV.
2. Keep the points after time 0 under the rule 'FDA: one point after both means reach 85% (conventional reading)' (4 points: 30.0, 60.0, 90.0, 180.0).
3. Sum the squared differences of the mean profiles over those points.
4. f2 = 50 log10(100 / sqrt(1 + sum / n)).
5. Check the CVs (<= 20% at the first point used, <= 10% at the others); similar when f2 >= 50 and the CVs allow f2.

## 6. Formulas

- **mean profile**: `R_t, T_t = mean % dissolved over the units at time t`
- **time points**: `t > 0, up to and including the first t where: EMA either mean > 85%; FDA both means >= 85%; FDA-either either mean >= 85%; WHO the reference mean >= 85%`
- **f2**: `f2 = 50 * log10(100 / sqrt(1 + sum_t (R_t - T_t)^2 / n))   (n = time points used)`
- **CV**: `CV_t = 100 * SD_t / mean_t (sample SD, n - 1)`
- **criterion**: `similar when f2 >= 50; CV <= 20% at the early points (first point, or up to 10 or 15 min) and <= 10% at the others`

## 7. Calculation

| Quantity | Value | How |
|---|---|---|
| R - T at t=30 | -5.4225 | R mean 34.917, T mean 40.339, CV R 6.7%, CV T 10.6% |
| R - T at t=60 | -7.645833333 | R mean 59.500, T mean 67.146, CV R 4.8%, CV T 9.9% |
| R - T at t=90 | -7.740833333 | R mean 79.267, T mean 87.007, CV R 3.8%, CV T 5.7% |
| R - T at t=180 | -2.65 | R mean 95.075, T mean 97.725, CV R 2.9%, CV T 1.6% |
| points used | 4 | FDA: one point after both means reach 85% (conventional reading) |
| sum of squared differences | 154.8052743 |  |
| f2 | 60.02987673 | similar when >= 50 |
| f2, other FDA reading (FDA-either) | 57.46923812 | points 30, 60, 90 |

## 8. Notes

- A check of the calculation, not a validated analysis for a regulatory submission. Every input, formula and intermediate value is listed so it can be redone independently. It does not replace review by a qualified statistician.

## 9. Reproduce

Excel:

```
Put the reference means of the points used in B2:B5 and the test means in C2:C5:
=50*LOG10(100/SQRT(1+SUMXMY2(B2:B5,C2:C5)/4))
```

## 10. Software

Python 3.10.16, numpy 1.24.4, scipy 1.15.2; method `pillot/be_calc/f2.py`.

## Appendix A. Data as used

| product | unit | time | value |
|---|---|---|---|
| T | unit01 | 30.0 | 38.75 |
| T | unit01 | 60.0 | 61.79 |
| T | unit01 | 90.0 | 85.14 |
| T | unit01 | 180.0 | 100.2 |
| T | unit02 | 30.0 | 36.16 |
| T | unit02 | 60.0 | 61.21 |
| T | unit02 | 90.0 | 84.25 |
| T | unit02 | 180.0 | 97.3 |
| T | unit03 | 30.0 | 38.49 |
| T | unit03 | 60.0 | 63.89 |
| T | unit03 | 90.0 | 84.94 |
| T | unit03 | 180.0 | 96.39 |
| T | unit04 | 30.0 | 37.27 |
| T | unit04 | 60.0 | 62.52 |
| T | unit04 | 90.0 | 85.65 |
| T | unit04 | 180.0 | 95.47 |
| T | unit05 | 30.0 | 48.12 |
| T | unit05 | 60.0 | 77.18 |
| T | unit05 | 90.0 | 95.32 |
| T | unit05 | 180.0 | 99.3 |
| T | unit06 | 30.0 | 48.45 |
| T | unit06 | 60.0 | 80.62 |
| T | unit06 | 90.0 | 95.05 |
| T | unit06 | 180.0 | 98.94 |
| T | unit07 | 30.0 | 41.08 |
| T | unit07 | 60.0 | 67.62 |
| T | unit07 | 90.0 | 84.94 |
| T | unit07 | 180.0 | 99.03 |
| T | unit08 | 30.0 | 39.64 |
| T | unit08 | 60.0 | 63.68 |
| T | unit08 | 90.0 | 80.73 |
| T | unit08 | 180.0 | 95.63 |
| T | unit09 | 30.0 | 36.06 |
| T | unit09 | 60.0 | 61.59 |
| T | unit09 | 90.0 | 82.22 |
| T | unit09 | 180.0 | 96.12 |
| T | unit10 | 30.0 | 36.69 |
| T | unit10 | 60.0 | 63.6 |
| T | unit10 | 90.0 | 84.5 |
| T | unit10 | 180.0 | 98.42 |
| T | unit11 | 30.0 | 39.95 |
| T | unit11 | 60.0 | 67.98 |
| T | unit11 | 90.0 | 87.4 |
| T | unit11 | 180.0 | 98.1 |
| T | unit12 | 30.0 | 43.41 |
| T | unit12 | 60.0 | 74.07 |
| T | unit12 | 90.0 | 93.95 |
| T | unit12 | 180.0 | 97.8 |
| R | unit01 | 30.0 | 36.1 |
| R | unit01 | 60.0 | 58.6 |
| R | unit01 | 90.0 | 80.0 |
| R | unit01 | 180.0 | 93.3 |
| R | unit02 | 30.0 | 33.0 |
| R | unit02 | 60.0 | 59.5 |
| R | unit02 | 90.0 | 80.8 |
| R | unit02 | 180.0 | 95.7 |
| R | unit03 | 30.0 | 35.7 |
| R | unit03 | 60.0 | 62.3 |
| R | unit03 | 90.0 | 83.0 |
| R | unit03 | 180.0 | 97.1 |
| R | unit04 | 30.0 | 32.1 |
| R | unit04 | 60.0 | 62.3 |
| R | unit04 | 90.0 | 81.3 |
| R | unit04 | 180.0 | 92.8 |
| R | unit05 | 30.0 | 36.1 |
| R | unit05 | 60.0 | 53.6 |
| R | unit05 | 90.0 | 72.6 |
| R | unit05 | 180.0 | 88.8 |
| R | unit06 | 30.0 | 34.1 |
| R | unit06 | 60.0 | 63.2 |
| R | unit06 | 90.0 | 83.0 |
| R | unit06 | 180.0 | 97.4 |
| R | unit07 | 30.0 | 32.4 |
| R | unit07 | 60.0 | 61.3 |
| R | unit07 | 90.0 | 80.0 |
| R | unit07 | 180.0 | 96.8 |
| R | unit08 | 30.0 | 39.6 |
| R | unit08 | 60.0 | 61.8 |
| R | unit08 | 90.0 | 80.4 |
| R | unit08 | 180.0 | 98.6 |
| R | unit09 | 30.0 | 34.5 |
| R | unit09 | 60.0 | 58.0 |
| R | unit09 | 90.0 | 76.9 |
| R | unit09 | 180.0 | 93.3 |
| R | unit10 | 30.0 | 38.0 |
| R | unit10 | 60.0 | 59.2 |
| R | unit10 | 90.0 | 79.3 |
| R | unit10 | 180.0 | 94.0 |
| R | unit11 | 30.0 | 32.2 |
| R | unit11 | 60.0 | 56.2 |
| R | unit11 | 90.0 | 77.2 |
| R | unit11 | 180.0 | 96.3 |
| R | unit12 | 30.0 | 35.2 |
| R | unit12 | 60.0 | 58.0 |
| R | unit12 | 90.0 | 76.7 |
| R | unit12 | 180.0 | 96.8 |
