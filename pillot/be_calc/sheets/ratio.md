# Ratio of means, independent units

**Status: checked.** The interval of the geometric ratio agrees with scipy's two-sample t interval
on the same data, and the arithmetic interval satisfies its defining test at both limits. No
published worked example of this comparison has been reproduced yet.

## What it answers

Is the T/R ratio of means inside the limits? As a point estimate, or with a confidence interval.

## When to use it

- The PSG asks for a ratio of geometric means, as for plume angle and width in fluticasone
  propionate nasal spray ([020121](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf)): within 90–111%, on log-transformed data.
- Other T/R comparisons with product-specific limits, such as a binding ratio within 0.9–1.1 or a
  drop size within ±10%.
- With the interval as the criterion it is in effect in vitro ABE.

## How it works

1. Geometric: logs are taken once, and the ratio is exp(mean ln T − mean ln R). Values already on the
   log scale are not logged again. It is the difference of the means of the logs, back-transformed,
   not the mean of ratios.
2. Arithmetic: the ratio of the arithmetic means of the raw values.
3. The confidence interval: for the geometric ratio, the t interval of the difference of the ln means,
   back-transformed. For the arithmetic ratio, Fieller's interval.
4. The criterion: the point estimate within the limits, or the whole interval within them.

## Assumptions and limits

- All units of a product are pooled and treated as independent. Batches are not modelled.
- With batches of equal size the pooled geometric mean equals the geometric mean of the batch
  geometric means. With uneven batches the two differ slightly.
- Comparing against a label claim is not built yet.
- The arithmetic ratio accepts two negative means, as with a fall from baseline. It is refused when the means have opposite signs, when the reference mean is zero, and when the reference mean cannot be told apart from zero, because the interval then has no finite limits.
- A geometric ratio needs positive values.

## Choices made in Pill-ot Stats

- Point estimate as the criterion, within 0.90 to 1.11, as the PSGs ask for plume geometry. The result always shows the interval too.
- The interval is at 90%; 95% or another level can be chosen.
- Unequal variances by default (Welch's interval, Satterthwaite's degrees of freedom), so no equal spread is assumed.
- Any change in the criteria step gives an adjusted result, with the standard result beside it. The common limits are 0.90 / 1.11, 0.85 / 1.176, 0.80 / 1.25 and 0.75 / 1.333; any other needs a justification, which the report prints.

## Options and alternatives

- **Arithmetic means** instead of geometric means.
- **Equal variances:** the pooled-variance interval, the same as a one-way ANOVA.
- **The difference of means** is shown beside the arithmetic ratio for information, with its interval. It is not part of the criterion.
- **The interval as the criterion.**
- **PBE** where the PSG asks for it; comparing the two approaches belongs in Lab.

## Sources

- [FDA, fluticasone propionate nasal spray PSG (020121)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf): plume angle and width, ratio of geometric means within 90–111%.
- [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download): the log transformation and the interval of the T/R ratio.
- [Grmaš J, Lužar-Stiffler V, Dreu R, Injac R. AAPS PharmSciTech 2019;20:38](https://doi.org/10.1208/s12249-018-1223-9): in vitro ABE against PBE on nasal spray data.
