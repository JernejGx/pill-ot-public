# Clinical endpoint BE (difference in success rates) — Meets the criterion

## 1. Result

**Meets the criterion.** Equivalent when the 90% CI of pT - pR lies within -0.2 to +0.2 (here -0.0749 to 0.1749).

| Quantity | Value |
|---|---|
| difference | 0.05 |
| ci_lower | -0.07485587436 |
| ci_upper | 0.1748558744 |
| pT | 0.6 |
| pR | 0.55 |

## 2. Method

Clinical endpoint BE (difference in success rates).

- FDA PSGs with clinical endpoint BE studies (dichotomous endpoint): 90% CI of the difference in success rates with Yates' correction, equivalence margin -0.20 to +0.20.
- Answer keys: Newcombe RG, Interval estimation for the difference between independent proportions: comparison of eleven methods. Stat Med 1998;17:873, Table II (method 2).
- PHUSE CAMIS, Confidence intervals for independent proportions in R (psiaims.github.io/CAMIS), Wald and continuity-corrected Wald for 36/154 vs 12/77.

## 3. Data

- Source: illustration: 60/100 vs 55/100 successes
- Rows used: 2; columns: group, successes, patients
- Rows excluded: 0
- SHA-256 of the data as used (CSV in Appendix A): `d2a17a7e2ba0aa72181c2ca99ad54d24bd382ff3682cbeb694eeb01d744dddd8`

## 4. Settings

| Setting | Value |
|---|---|
| z | 1.645 |
| Yates' correction | True |
| margin | 0.2 |

## 5. Procedure

1. Success rate per group = successes / patients in the analysis population.
2. Difference test minus reference; its standard error from both rates.
3. Widen the interval by 1.645 se and by Yates' correction on each side.
4. Equivalent when the interval lies within -0.2 to +0.2.

## 6. Formulas

- **success rates**: `pT = cT / nT,  pR = cR / nR   (c = successes, n = patients in the analysis population)`
- **standard error**: `se = sqrt(pT (1 - pT) / nT + pR (1 - pR) / nR)`
- **Yates' correction**: `cc = (1/nT + 1/nR) / 2`
- **90% CI**: `L = (pT - pR) - z se - cc,  U = (pT - pR) + z se + cc,  z = 1.645`
- **criterion**: `equivalent when L >= -0.20 and U <= +0.20`

## 7. Calculation

| Quantity | Value | How |
|---|---|---|
| pT | 0.6 | 60 / 100 |
| pR | 0.55 | 55 / 100 |
| pT - pR | 0.05 |  |
| se | 0.06982120022 | sqrt(pT(1-pT)/nT + pR(1-pR)/nR) |
| cc | 0.01 | (1/nT + 1/nR)/2 |
| z | 1.645 | as FDA prints it |
| L | -0.07485587436 | (pT - pR) - z se - cc |
| U | 0.1748558744 | (pT - pR) + z se + cc |

## 8. Notes

- Superiority of test and reference over placebo is also required by these PSGs; it is not computed here.
- A check of the calculation, not a validated analysis for a regulatory submission. Every input, formula and intermediate value is listed so it can be redone independently. It does not replace review by a qualified statistician.

## 9. Reproduce

Excel:

```
cT in B1, nT in B2, cR in B3, nR in B4:
B5  =B1/B2-B3/B4                                    difference
B6  =SQRT(B1/B2*(1-B1/B2)/B2+B3/B4*(1-B3/B4)/B4)    se
B7  =(1/B2+1/B4)/2                                  Yates
B8  =B5-1.645*B6-B7                                 L
B9  =B5+1.645*B6+B7                                 U
```

## 10. Software

Python 3.10.16, numpy 1.24.4, scipy 1.15.2; method `pillot/be_calc/clinical.py`.

## Appendix A. Data as used

| group | successes | patients |
|---|---|---|
| T | 60 | 100 |
| R | 55 | 100 |
