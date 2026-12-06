# Population bioequivalence (PBE), in vitro

**Status: tested.** Reproduces FDA's own worked example in the budesonide inhalation
suspension PSG (RLD [020929](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020929.pdf), appendix) to about 7 significant figures (FDA printed the data to
6 decimals). The one-sided branch is checked against the same example's terms without the
mean term (−0.0725279 vs −0.0725281): no PSG prints a worked one-sided example.

## What it answers

For in vitro tests of nasal and inhalation products and similar (droplet or particle size,
spray pattern, single actuation content), do the test and reference agree in both mean and
spread across batches, containers and life stages?

## When to use it

- The PSG asks for PBE on an in vitro test (141 PSGs; about 108 point to the budesonide
  guidance for the method).
- The one-sided form: fluticasone propionate nasal spray ([020121](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf)), drug in small particles by
  cascade impactor; also glucagon ([210134](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_210134.pdf)).

## How it works

FDA's linearized criterion, step by step as in the [020929](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020929.pdf) appendix:

1. Criterion: ((μT − μR)² + (σ²T − σ²R)) / max(σ²R, σ²T0) ≤ θp, with σT0 = 0.1 and
   θp = 2.0891 ((ln 1.11)² + 0.01) / 0.01. FDA sets the 0.01 as the allowance for the variance term and
   says it may be adjusted depending on the average BE limit, after further communication with the Agency.
2. For each product, mean squares between batches (MSB) and within (MSW), with containers
   within batches and life stages within containers.
3. σR > σT0: reference-scaled; otherwise constant-scaled.
4. The linearized point estimate Eq and its 95% upper bound H_η = Eq + √ΣU.
5. Bioequivalent when H_η ≤ 0.

One-sided ([020121](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf)): when the test mean is lower than the reference mean, the mean term is
dropped and only the variances are compared; otherwise as above.

## Assumptions and limits

- Values are log-transformed unless they are logs already (FDA's example works on the log
  scale).
- Every container needs every life stage.
- FDA's PSGs ask for three or more batches of each product, with no fewer than 10 units from each
  batch (for example [020121](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf)). Fewer are computed, with a note. More are allowed.
- The [020121](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf) constant-scaled table prints one term without its minus sign; the minus is the
  method (σ²T − σ²R), as the [020929](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020929.pdf) appendix and [020121](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf)'s own step 3A have it.

## Choices made in Pill-ot Stats

- The average BE limit or the allowance for the variance term ε can be changed in the criteria step, and θp is recalculated as ((ln L)² + ε) / 0.01. The common limits are 0.90 / 1.11, 0.85 / 1.176, 0.80 / 1.25 and 0.75 / 1.333; any other needs a justification, which the report prints. The result is then adjusted, with the standard result beside it.
- σT0 and alpha are not changeable.
- The life stage is optional. Without it there is one stage, and the terms within containers do not exist.
- All units are analysed as one pooled set. Batches may differ in size; the result says so.
- FDA's constants as FDA states them (θp = 2.0891, σT0 = 0.1).

## Options and alternatives

- **One analysis per distance, or per mouth-throat model and breathing profile:** an optional column splits the data. Droplet size is analysed separately at each distance, with B and E as the life stages. Each analysis is reported side by side in one report.

- **One-sided PBE** where the PSG asks for it (a setting, not an adjustment).
- **Other agencies' in vitro comparisons** for these products: not built.

## Sources

- [FDA, budesonide inhalation suspension PSG (020929)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020929.pdf), appendix: the method and the worked example with every intermediate value.
- [FDA, fluticasone propionate nasal spray PSG (020121)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf): the one-sided form.
- [FDA, glucagon PSG (210134)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_210134.pdf): one-sided PBE.
- [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download), section III.A and Appendices D and E: the criterion and its constants.
- [FDA, Statistical Information from the June 1999 Draft Guidance](https://www.fda.gov/media/70878/download): batches, units, life stages.
- [FDA, BA and BE Studies for Nasal Aerosols and Nasal Sprays for Local Action (draft, 2003)](https://www.fda.gov/media/70867/download): the in vitro tests.
- [Grmaš J, Lužar-Stiffler V, Dreu R, Injac R. AAPS PharmSciTech 2019;20:38](https://doi.org/10.1208/s12249-018-1223-9): ABE against PBE on spray pattern and droplet size; variance trade-off, log transformation.
