# Equilibrium binding, Langmuir k1 and k2

**Status: checked.** The way k1 and k2 are taken from the line reproduces all 18 constants Swearingen
et al. (2002) print in their Table 1, from the slopes and intercepts printed beside them, within their
rounding. The reverse reading of the line does not. The nonlinear fit reproduces NIST's certified values for
Misra1d, a monomolecular adsorption study fitted by the same curve. The linear fit agrees with numpy's least squares,
the nonlinear fit with an independent least-squares solver, and simulated studies return the
constants they were made from. No published paper gives the raw binding data together with its
result, so the method cannot yet be tested against one.

## What it answers

Do the test and reference bind the same amount, at the same strength? For each replicate set the
binding data give two constants: k2, the most that can be bound per amount of binder (capacity), and
k1, how strongly it binds (affinity). Bioequivalence rests on the 90% confidence interval of the T/R
ratio of k2; the T/R ratio of k1 is reported beside it.

## When to use it

- The in vitro equilibrium binding study of the binding PSGs: bile acid sequestrants such as
  [cholestyramine](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Cholestyramine_oral%20powder_74557%20and%2074558_RV06-15.pdf)
  and colestipol (bile salts), and phosphate binders such as
  [sevelamer hydrochloride](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Sevelamer_HCl_tab_021179_RV12-14.pdf),
  sevelamer carbonate and [lanthanum carbonate](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_021468.pdf).
- FDA asks for at least eight concentrations, spaced until the maximum binding is clear, and for each
  binding study to be repeated at least 12 times, at each condition the PSG names (pH, with and
  without acid pre-treatment).
- The kinetic binding study is not this method: it compares bound amounts over time, by T/R ratios
  or f2.

## How it works

1. One row per product, replicate set and concentration: the unbound concentration at equilibrium
   (Ceq) and the amount bound per amount of binder (x/m). The initial concentration is optional; it
   groups the plain statistics.
2. The Langmuir equation is x/m = k1 k2 Ceq / (1 + k1 Ceq). Rearranged, Ceq/(x/m) = 1/(k1 k2) + Ceq/k2,
   a straight line in Ceq.
3. Linear fit (default): least squares of Ceq/(x/m) on Ceq gives the slope a and the intercept b; then
   k2 = 1/a and k1 = a/b. Nonlinear fit: least squares of x/m on the Langmuir curve directly.
4. The k2 values of the sets give the T/R ratio of means and its confidence interval, as in the ratio
   of means method: geometric (the default), or arithmetic with Fieller's interval. The k1 values
   give the T/R ratio of k1 the same way.
5. The criterion: the 90% confidence interval of the k2 ratio within 80% to 120%.
6. With a condition column, each condition is analysed on its own, with one report.

## Assumptions and limits

- Binding is monomolecular, so the Langmuir plot is a straight line. A low r² says it is not, as
  Swearingen saw at pH 4.0; the report notes any set with r² below 0.95.
- The replicate sets are independent units, as in FDA's own study of sevelamer (Yang 2016). FDA's
  protocol runs test and reference side by side in each set; a paired analysis is not built.
- A set needs a positive slope and intercept for its constants; otherwise the calculation stops and
  names the set, which can be checked or excluded with a reason.
- Unbound concentrations and amounts bound must be above zero.
- The amount bound is taken as given. It is the initial minus the unbound concentration, times the
  volume, per amount of binder.

## Choices made in Pill-ot Stats

- The linear fit is the default, as FDA's protocol describes; the nonlinear fit is not an adjustment.
- Geometric means of the sets' k2 by default. The binding PSGs do not state the scale; FDA's
  statistics guidance bases in vitro BE metrics on the log scale. Arithmetic means with Fieller's
  interval, which that guidance names for untransformed data and which FDA's own binding study
  (Yang 2016) used, are offered and are not an adjustment.
- Unequal variances by default (Welch's interval, Satterthwaite's degrees of freedom).
- Limits 80% to 120%, as the binding PSGs state. The lanthanum carbonate PSG asks for the interval
  without limits, so there the interval is reported with no verdict; 80–120% can be chosen. Other
  limits are an adjustment; EMA's ±10% (its guideline for locally acting GI products), 80–125% and
  90–111.11% are offered as common ones, any other needs a justification.
- Fewer than eight concentrations or 12 sets give a note, never a block.

## Options and alternatives

- **Nonlinear fit** of the Langmuir curve instead of the line.
- **Arithmetic means** of k2, with Fieller's interval.
- **EMA's ±10%** as the limits: EMA accepts in vitro binding studies for these products and judges in
  vitro similarity within ±10% unless justified; it names no Langmuir constants and no statistic.
- **Equal variances:** the pooled-variance interval.
- **Not built:** an interval by the delta method (the ratio ± t times its standard error), which Yang
  2016 used; a paired analysis by replicate set; the Freundlich model.

## Sources

- [FDA, cholestyramine PSG (016640, 019669)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Cholestyramine_oral%20powder_74557%20and%2074558_RV06-15.pdf): the equilibrium binding protocol, the Langmuir plot, k1 and k2, the 90% CI of k2 within 80–120%.
- [FDA, sevelamer hydrochloride PSG (021179)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Sevelamer_HCl_tab_021179_RV12-14.pdf): phosphate binding at pH 4 and 7, with and without acid pre-treatment, 12 repetitions.
- [FDA, lanthanum carbonate PSG (021468)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_021468.pdf): the 90% CI of k2, no limits stated.
- [Swearingen RA et al. J Pharm Biomed Anal 2002;29:195](https://doi.org/10.1016/S0731-7085(02)00007-9): the Langmuir approximation for sevelamer; Table 1 checks how k1 and k2 are read from the line.
- [NIST Statistical Reference Datasets, Misra1d](https://www.itl.nist.gov/div898/strd/nls/data/misra1d.shtml): certified values for the Langmuir curve fitted to adsorption data.
- [EMA, Guideline on equivalence studies for locally applied, locally acting products in the GI tract (CPMP/EWP/239/95 Rev. 1)](https://www.ema.europa.eu/en/documents/scientific-guideline/guideline-equivalence-studies-demonstration-therapeutic-equivalence-locally-applied-locally-acting-products-gastrointestinal-tract-revision-1_en.pdf): in vitro equilibrium and dynamic binding studies as surrogates; ±10% for in vitro similarity.
- [FDA, Statistical Approaches to Establishing Bioequivalence (2026)](https://www.fda.gov/media/163638/download): in vitro BE metrics on the log scale; Fieller's interval for untransformed data.
- [Yang Y et al. J Pharm Sci 2016;105:864](https://doi.org/10.1002/jps.24572): FDA's study of sevelamer binding; independent replicate sets and the 90% CI of the k2 ratio.
