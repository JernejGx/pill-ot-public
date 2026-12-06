# PBE — Meets the criterion

## 1. Result

**Meets the criterion.** Population BE when the 95% upper bound H_eta of the reference-scaled criterion is <= 0 (here -0.0314986).

| Quantity | Value |
|---|---|
| procedure | reference-scaled |
| sigma_R | 0.4046330031 |
| sigma_T | 0.4688091529 |
| sigma_T/sigma_R | 1.15860335 |
| geometric_mean_T | 406.1780684 |
| geometric_mean_R | 350.0761842 |
| geometric_mean_ratio | 1.160256215 |
| point_estimate | -0.2638956287 |
| upper_bound_95 | -0.031498576 |
| reference_scaled_bound | -0.031498576 |
| constant_scaled_bound | 0.2327367361 |

## 2. Method

PBE.

- FDA, Draft Guidance on Budesonide Inhalation Suspension (RLD 020929), appendix: statistical method for in vitro PBE, with a worked example (the method's answer key).

## 3. Data

- Source: FDA budesonide PSG (RLD 020929), appendix example
- Rows used: 180; columns: product, batch, container, stage, value
- Rows excluded: 0
- SHA-256 of the data as used (CSV in Appendix A): `3e6db59f59ed14e42286a79bd54c174f2ba70027ca62929c1ff4451fbee5604e`

## 4. Settings

| Setting | Value |
|---|---|
| log-transform | False |
| one-sided (020121) | False |
| average BE limit | 1.11 |
| allowance for the variance term | 0.01 |
| sigma_T0 | 0.1 |
| theta_p | 2.0891 |
| alpha | 0.05 |
| life stages m | 3 |

## 5. Procedure

1. Values used as given (already on the log scale); group by product, batch and container; each container needs every life stage.
2. For each product compute the container means, MSB and MSW (section 6).
3. Compute sigma_R and sigma_T; sigma_R > sigma_T0 = 0.1, so the reference-scaled criterion decides.
4. For both procedures compute each term E, its upper bound H (t or chi-square quantile) and U = (H - E)^2.
5. Eq = sum of E (minus theta_p sigma_T0^2 when constant-scaled); H_eta = Eq + sqrt(sum U).
6. Population BE when H_eta of the deciding procedure is <= 0.

## 6. Formulas

- **PBE limit**: `theta_p = ((ln L)^2 + epsilon) / sigma_T0^2   (FDA: L = 1.11, epsilon = 0.01, sigma_T0 = 0.1: 2.0891)`
- **container mean**: `Xbar_ij = sum_k X_ijk / m   (product i, container j, life stage k)`
- **MSB**: `MSB = m * sum_j (Xbar_j - Xbar)^2 / (N - 1)   (N = containers of the product)`
- **MSW**: `MSW = sum_j sum_k (X_jk - Xbar_j)^2 / (N (m - 1))`
- **total SD**: `sigma = sqrt(MSB/m + (m-1) MSW/m)`
- **procedure**: `reference-scaled if sigma_R > sigma_T0, else constant-scaled`
- **mean term**: `ED = delta^2,  delta = Xbar_T - Xbar_R;  HD = (|delta| + t(1-alpha, N_T+N_R-2) * sqrt(MSB_T/(N_T m) + MSB_R/(N_R m)))^2`
- **test terms**: `E1 = MSB_T/m,  E2 = (m-1) MSW_T/m;  H = df * E / chi2(alpha, df)`
- **reference terms**: `E3 = -f MSB_R/m,  E4 = -f (m-1) MSW_R/m;  H = df * E / chi2(1-alpha, df);  f = 1 + theta_p (reference-scaled) or 1 (constant-scaled)`
- **degrees of freedom**: `E1: N_T - 1;  E2: N_T (m-1);  E3: N_R - 1;  E4: N_R (m-1)`
- **U**: `U = (H - E)^2 for every term`
- **bound**: `Eq = sum E (constant-scaled also - theta_p sigma_T0^2);  H_eta = Eq + sqrt(sum U)`
- **criterion**: `population BE when H_eta <= 0`

## 7. Calculation

| Quantity | Value | How |
|---|---|---|
| MSB_T | 0.6592287409 | between-container mean square, test |
| MSW_T | 5.86623753e-05 | within-container mean square, test |
| MSB_R | 0.4909343357 | between-container mean square, reference |
| MSW_R | 0.0001246329045 | within-container mean square, reference |
| delta | 0.1486408556 | mean test minus mean reference |
| sigma_T | 0.4688091529 | total SD, test |
| sigma_R | 0.4046330031 | total SD, reference |
| m | 3 | life stages |
| containers T | 30 | 3 batches |
| containers R | 30 | 3 batches |
| theta_p | 2.0891 | regulatory constant |
| sigma_T0 | 0.1 | regulatory constant |
| reference-scaled: ED | 0.02209410394 | HD = 0.113976883, UD = 0.00844244516 |
| reference-scaled: E1 | 0.2197429136 | H1 = 0.359860669, U1 = 0.0196329853 |
| reference-scaled: E2 | 3.91082502e-05 | H2 = 5.43321587e-05, U2 = 2.3176739e-10 |
| reference-scaled: E3s | -0.5055150855 | H3s = -0.344477961, U3s = 0.0259329556 |
| reference-scaled: E4s | -0.0002566690036 | H4s = -0.000194736489, U4s = 3.83563636e-09 |
| reference-scaled: Eq | -0.2638956287 | linearized point estimate |
| reference-scaled: Uq | 0.05400839008 | sum of U |
| reference-scaled: H_eta | -0.031498576 | 95% upper bound; BE needs <= 0 |
| constant-scaled: ED | 0.02209410394 | HD = 0.113976883, UD = 0.00844244516 |
| constant-scaled: E1 | 0.2197429136 | H1 = 0.359860669, U1 = 0.0196329853 |
| constant-scaled: E2 | 3.91082502e-05 | H2 = 5.43321587e-05, U2 = 2.3176739e-10 |
| constant-scaled: E3c | -0.1636447786 | H3c = -0.11151402, U3c = 0.00271761594 |
| constant-scaled: E4c | -8.308860301e-05 | H4c = -6.30398786e-05, U4c = 4.0195135e-10 |
| constant-scaled: Eq | 0.05725725864 | linearized point estimate |
| constant-scaled: Uq | 0.03079304701 | sum of U |
| constant-scaled: H_eta | 0.2327367361 | 95% upper bound; BE needs <= 0 |

## 8. Notes

- The T/R ratio of geometric means (1.1603) is outside 0.901 to 1.11. The criterion is met because the test is less variable than the reference (sigma_T/sigma_R 1.159): a trade-off between mean and variance.
- A check of the calculation, not a validated analysis for a regulatory submission. Every input, formula and intermediate value is listed so it can be redone independently. It does not replace review by a qualified statistician.

## 9. Reproduce

Recompute with the formulas in section 6 on the data in Appendix A; every intermediate value is in section 7.

## 10. Software

Python 3.10.16, numpy 1.24.4, scipy 1.15.2; method `pillot/be_calc/pbe.py`.

## Appendix A. Data as used

| product | batch | container | stage | value |
|---|---|---|---|---|
| R | 1 | 31 | B | 5.957211 |
| R | 1 | 31 | M | 5.961802 |
| R | 1 | 31 | E | 5.967178 |
| R | 1 | 32 | B | 6.010251 |
| R | 1 | 32 | M | 6.004711 |
| R | 1 | 32 | E | 6.004797 |
| R | 1 | 33 | B | 5.884161 |
| R | 1 | 33 | M | 5.894085 |
| R | 1 | 33 | E | 5.895977 |
| R | 1 | 34 | B | 5.624705 |
| R | 1 | 34 | M | 5.632991 |
| R | 1 | 34 | E | 5.614428 |
| R | 1 | 35 | B | 5.957329 |
| R | 1 | 35 | M | 5.966059 |
| R | 1 | 35 | E | 5.968143 |
| R | 1 | 36 | B | 5.074298 |
| R | 1 | 36 | M | 5.063063 |
| R | 1 | 36 | E | 5.058519 |
| R | 1 | 37 | B | 5.418587 |
| R | 1 | 37 | M | 5.420591 |
| R | 1 | 37 | E | 5.418178 |
| R | 1 | 38 | B | 6.325178 |
| R | 1 | 38 | M | 6.321954 |
| R | 1 | 38 | E | 6.303148 |
| R | 1 | 39 | B | 5.656286 |
| R | 1 | 39 | M | 5.68025 |
| R | 1 | 39 | E | 5.675036 |
| R | 1 | 40 | B | 5.792299 |
| R | 1 | 40 | M | 5.775161 |
| R | 1 | 40 | E | 5.793083 |
| R | 2 | 41 | B | 5.601033 |
| R | 2 | 41 | M | 5.611223 |
| R | 2 | 41 | E | 5.601142 |
| R | 2 | 42 | B | 5.61553 |
| R | 2 | 42 | M | 5.587412 |
| R | 2 | 42 | E | 5.591004 |
| R | 2 | 43 | B | 5.682466 |
| R | 2 | 43 | M | 5.676472 |
| R | 2 | 43 | E | 5.671434 |
| R | 2 | 44 | B | 5.844336 |
| R | 2 | 44 | M | 5.855172 |
| R | 2 | 44 | E | 5.862329 |
| R | 2 | 45 | B | 5.898151 |
| R | 2 | 45 | M | 5.883657 |
| R | 2 | 45 | E | 5.878956 |
| R | 2 | 46 | B | 6.100662 |
| R | 2 | 46 | M | 6.105463 |
| R | 2 | 46 | E | 6.108098 |
| R | 2 | 47 | B | 6.294753 |
| R | 2 | 47 | M | 6.28534 |
| R | 2 | 47 | E | 6.302333 |
| R | 2 | 48 | B | 5.638072 |
| R | 2 | 48 | M | 5.627372 |
| R | 2 | 48 | E | 5.623516 |
| R | 2 | 49 | B | 5.113562 |
| R | 2 | 49 | M | 5.122454 |
| R | 2 | 49 | E | 5.109271 |
| R | 2 | 50 | B | 5.932752 |
| R | 2 | 50 | M | 5.913438 |
| R | 2 | 50 | E | 5.912427 |
| R | 3 | 51 | B | 5.961947 |
| R | 3 | 51 | M | 5.955332 |
| R | 3 | 51 | E | 5.943721 |
| R | 3 | 52 | B | 6.2334 |
| R | 3 | 52 | M | 6.250689 |
| R | 3 | 52 | E | 6.219668 |
| R | 3 | 53 | B | 6.041431 |
| R | 3 | 53 | M | 6.038234 |
| R | 3 | 53 | E | 6.080464 |
| R | 3 | 54 | B | 6.049713 |
| R | 3 | 54 | M | 6.039759 |
| R | 3 | 54 | E | 6.054218 |
| R | 3 | 55 | B | 6.834563 |
| R | 3 | 55 | M | 6.85264 |
| R | 3 | 55 | E | 6.857395 |
| R | 3 | 56 | B | 4.864966 |
| R | 3 | 56 | M | 4.907521 |
| R | 3 | 56 | E | 4.891049 |
| R | 3 | 57 | B | 5.895176 |
| R | 3 | 57 | M | 5.885851 |
| R | 3 | 57 | E | 5.874895 |
| R | 3 | 58 | B | 6.45826 |
| R | 3 | 58 | M | 6.443113 |
| R | 3 | 58 | E | 6.435882 |
| R | 3 | 59 | B | 6.090533 |
| R | 3 | 59 | M | 6.102835 |
| R | 3 | 59 | E | 6.077606 |
| R | 3 | 60 | B | 5.886724 |
| R | 3 | 60 | M | 5.920949 |
| R | 3 | 60 | E | 5.915749 |
| T | 4 | 1 | B | 6.894594 |
| T | 4 | 1 | M | 6.913011 |
| T | 4 | 1 | E | 6.895764 |
| T | 4 | 2 | B | 5.832334 |
| T | 4 | 2 | M | 5.846562 |
| T | 4 | 2 | E | 5.832269 |
| T | 4 | 3 | B | 6.235755 |
| T | 4 | 3 | M | 6.26231 |
| T | 4 | 3 | E | 6.245095 |
| T | 4 | 4 | B | 5.646185 |
| T | 4 | 4 | M | 5.635887 |
| T | 4 | 4 | E | 5.63034 |
| T | 4 | 5 | B | 5.960711 |
| T | 4 | 5 | M | 5.962902 |
| T | 4 | 5 | E | 5.961959 |
| T | 4 | 6 | B | 5.500354 |
| T | 4 | 6 | M | 5.508444 |
| T | 4 | 6 | E | 5.513115 |
| T | 4 | 7 | B | 6.663099 |
| T | 4 | 7 | M | 6.64733 |
| T | 4 | 7 | E | 6.651215 |
| T | 4 | 8 | B | 5.724774 |
| T | 4 | 8 | M | 5.72086 |
| T | 4 | 8 | E | 5.71411 |
| T | 4 | 9 | B | 6.183375 |
| T | 4 | 9 | M | 6.186433 |
| T | 4 | 9 | E | 6.182109 |
| T | 4 | 10 | B | 5.64053 |
| T | 4 | 10 | M | 5.648589 |
| T | 4 | 10 | E | 5.626395 |
| T | 5 | 11 | B | 6.69764 |
| T | 5 | 11 | M | 6.71128 |
| T | 5 | 11 | E | 6.699829 |
| T | 5 | 12 | B | 6.555609 |
| T | 5 | 12 | M | 6.549935 |
| T | 5 | 12 | E | 6.551611 |
| T | 5 | 13 | B | 5.009683 |
| T | 5 | 13 | M | 5.013969 |
| T | 5 | 13 | E | 5.010928 |
| T | 5 | 14 | B | 5.440976 |
| T | 5 | 14 | M | 5.42057 |
| T | 5 | 14 | E | 5.447687 |
| T | 5 | 15 | B | 6.477609 |
| T | 5 | 15 | M | 6.456082 |
| T | 5 | 15 | E | 6.448981 |
| T | 5 | 16 | B | 6.442601 |
| T | 5 | 16 | M | 6.426217 |
| T | 5 | 16 | E | 6.436262 |
| T | 5 | 17 | B | 5.640496 |
| T | 5 | 17 | M | 5.63846 |
| T | 5 | 17 | E | 5.640755 |
| T | 5 | 18 | B | 6.597718 |
| T | 5 | 18 | M | 6.599232 |
| T | 5 | 18 | E | 6.609437 |
| T | 5 | 19 | B | 6.007241 |
| T | 5 | 19 | M | 5.990695 |
| T | 5 | 19 | E | 5.984292 |
| T | 5 | 20 | B | 6.781806 |
| T | 5 | 20 | M | 6.774386 |
| T | 5 | 20 | E | 6.784001 |
| T | 6 | 21 | B | 5.993852 |
| T | 6 | 21 | M | 5.994287 |
| T | 6 | 21 | E | 5.993541 |
| T | 6 | 22 | B | 6.012322 |
| T | 6 | 22 | M | 6.006182 |
| T | 6 | 22 | E | 6.017961 |
| T | 6 | 23 | B | 5.965969 |
| T | 6 | 23 | M | 5.97125 |
| T | 6 | 23 | E | 5.967839 |
| T | 6 | 24 | B | 5.592609 |
| T | 6 | 24 | M | 5.581154 |
| T | 6 | 24 | E | 5.588877 |
| T | 6 | 25 | B | 6.002182 |
| T | 6 | 25 | M | 6.011583 |
| T | 6 | 25 | E | 6.018746 |
| T | 6 | 26 | B | 5.267014 |
| T | 6 | 26 | M | 5.272291 |
| T | 6 | 26 | E | 5.265213 |
| T | 6 | 27 | B | 5.766104 |
| T | 6 | 27 | M | 5.786727 |
| T | 6 | 27 | E | 5.773194 |
| T | 6 | 28 | B | 6.054975 |
| T | 6 | 28 | M | 6.05232 |
| T | 6 | 28 | E | 6.061088 |
| T | 6 | 29 | B | 5.838689 |
| T | 6 | 29 | M | 5.837566 |
| T | 6 | 29 | E | 5.842508 |
| T | 6 | 30 | B | 5.784255 |
| T | 6 | 30 | M | 5.789891 |
| T | 6 | 30 | E | 5.788662 |
