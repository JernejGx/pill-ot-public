# In vitro release test (IVRT), USP <1724>

**Status: checked.** It reproduces FDA's worked example in SUPAC-SS (stage 1: 103.43% to 128.63%),
and the ranks it computes from the exact Mann–Whitney distribution equal every rank SUPAC-SS and
USP <1724> print: the 8th and 29th of 36 ratios at the first stage, the 110th and 215th of 324 at
the second, and the 6th and 25th of 30 when one slope is missing. No second published dataset with
its result has been found, so it is not yet tested.

## What it answers

Do the test and reference release the drug at the same rate? The release rate of each diffusion
cell is compared through every test/reference ratio, and the 90% confidence interval of the ratio of
the median release rates must lie within 75% to 133.33%.

## When to use it

- The comparative IVRT that FDA's PSGs for topical creams, gels, lotions and ointments ask for, and
  that FDA's IVRT guidance (2022) says to analyse as USP <1724> describes.
- Post-approval changes to semisolids (SUPAC-SS), where the same procedure was first published.
- Where a PSG asks for IVRT and states no statistic, this method is your choice, not pre-filled.

## How it works

1. The release rate of each cell is the slope of the cumulative amount released per area against
   the square root of time, by least squares. Slopes measured elsewhere can be entered directly.
2. First stage: 6 cells per product. All 36 test/reference ratios are formed and ordered. The 8th
   and 29th are the lower and upper limits of the 90% interval.
3. If the interval lies within 75% to 133.33%, the products are equivalent and the test stops.
4. Otherwise, 4 more runs give 12 more slopes per product. All 18 of each give 324 ratios; the
   110th and 215th are the limits.
5. With other numbers of slopes, for example one missing, the ranks follow the same rule: the k-th
   and (mn + 1 − k)-th ratio, where k − 1 is the largest value of the Mann–Whitney statistic with
   a one-sided probability of at most 5%.

## Assumptions and limits

- The method is the distribution-free interval for a shift in the log slopes (Mann–Whitney,
  Hodges–Lehmann). It is resistant to an outlying cell, such as one with an air bubble.
- The cells are independent; the procedure does not model the runs, as SUPAC-SS explains.
- Each cell's release should be linear against the square root of time. FDA's IVRT guidance asks
  for r² of at least 0.97; the report notes any cell below it.
- Release rates must be above zero.

## Choices made in Pill-ot Stats

- The limits are 75% and 133.33%, as SUPAC-SS and USP <1724> state. Another limit is an adjustment,
  printed with its justification and the standard result beside it.
- The interval, the ranks and the stages are fixed, as FDA describes them.
- A stage column (1 or 2) tells which slopes belong to the second stage. If the first stage passes,
  the second-stage slopes are not used, and the report says so. If it fails and no second stage is
  given, the report says what to run.
- Plain statistics describe each cell's release rate.

## Options and alternatives

- **Slopes or release data:** enter one slope per cell, or the amounts at each sampling time.
- **EMA's approach** (guideline on locally applied, locally acting cutaneous products, Annex): the 90%
  interval of the ratio of means of the release rate and of the cumulative amount released within
  90.00–111.11%, widened up to 80.00–125.00% by scaling when the reference varies by more than 10%.
  Not built; the ratio of means method gives the unscaled form.
- **Not built:** validation statistics such as the intra-run and inter-run CV of the slopes.

## Sources

- [FDA, SUPAC-SS: Nonsterile Semisolid Dosage Forms (1997), section VII](https://www.fda.gov/media/71141/download): the two-stage procedure, the ranks, 75–133.33%, a worked example and the ranks with a missing slope.
- [USP General Chapter <1724> Semisolid Drug Products — Performance Tests](https://www.uspnf.com/): the same procedure, as FDA's IVRT guidance refers to it.
- [FDA, In Vitro Release Test Studies for Topical Drug Products Submitted in ANDAs (draft, 2022)](https://www.fda.gov/media/162476/download): the pivotal comparison by USP <1724>; linearity r² ≥ 0.97.
- [FDA, Statistical Approaches to Establishing Bioequivalence (2026), III.A.3](https://www.fda.gov/media/163638/download): the two-stage nonparametric approach for IVRT.
- [EMA, Quality and equivalence of locally applied, locally acting cutaneous products (2024)](https://www.ema.europa.eu/en/documents/scientific-guideline/guideline-quality-equivalence-locally-applied-locally-acting-cutaneous-products_en.pdf): EMA's IVRT parameters and 90.00–111.11%.
- [Tiffner KI et al. Int J Pharm 2021;609:121186](https://doi.org/10.1016/j.ijpharm.2021.121186): the procedure applied to six acyclovir creams and an ointment.
