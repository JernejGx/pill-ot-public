# Reference-scaled ABE for narrow therapeutic index drugs (FDA NTI)

**Status: checked.** The s_WT/s_WR interval and its upper limit equal [replicateBE](https://cran.r-project.org/package=replicateBE) and the
Phoenix template on DS05 and DS10; the scaled part is the tested RSABE code with NTI's θ; the
unscaled part is the tested mixed model. No published upper bound for a public dataset was
found, so the whole method is not yet tested.

## What it answers

For a narrow therapeutic index drug (e.g. warfarin, tacrolimus), is the test
close enough to the reference by FDA's three tighter criteria, all of which must pass?

1. Reference-scaled: the 95% upper bound of (μT − μR)² − θ·s²_WR ≤ 0, θ = (ln 1.11111 / 0.10)².
2. Unscaled ABE: the 90% interval within 80.00–125.00%.
3. Variability: the upper limit of the 90% interval of s_WT/s_WR ≤ 2.5.

## When to use it

- The PSG names the drug as NTI and asks for a fully replicated TRTR/RTRT study (34 PSGs).

## How it works

[FDA's statistics guidance](https://www.fda.gov/media/163638/download), Appendix F:

1. Per subject: I = mean(T) − mean(R); D_R = R1 − R2; D_T = T1 − T2.
2. s²_WR and s²_WT from the D fits (sequence only); the scaled bound as in RSABE with NTI's θ.
3. Unscaled ABE by FDA's mixed model.
4. s_WT/s_WR interval from the F distribution: (s_WT/s_WR)/√F(0.95; ν1, ν2) to
   (s_WT/s_WR)/√F(0.05; ν1, ν2).
5. Passes when all three pass.

## Assumptions and limits

- Full replicate (TRTR/RTRT) only.
- Log-normal data; within-subject variances estimated from each product's two values.

## Choices made in Pill-ot Stats

- The criteria are fixed: the method is deliberately narrow.
- FDA's code step by step; the unscaled part uses the tested FDA mixed model.

## Options and alternatives

- **Adjusted**: excluding a subject with a reason.
- **EMA's approach** for NTI drugs: unscaled ABE with 90.00–111.11% (choose "ABE" and set the
  limits; the result is adjusted).
- **Plan**: "Sample size for NTI reference-scaled ABE (by simulation)".

## Sources

- [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download), Appendix F, with SAS code; [warfarin PSG (009218)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_009218.pdf).
- [Jiang W et al. AAPS J 2015;17:891](https://doi.org/10.1208/s12248-015-9753-5): the method and its simulations.
- [replicateBE (R package)](https://cran.r-project.org/package=replicateBE) and the [Phoenix template, BEBAC forum entry 17757](https://forum.bebac.at/forum_entry.php?id=17757): reference results for the s_WT/s_WR interval.
- [Anno KA et al. AAPS J 2025;27:42](https://doi.org/10.1208/s12248-025-01020-1): FDA's survey of NTI submissions; background.
- [Alloway RR et al. PLoS Med 2017](https://doi.org/10.1371/journal.pmed.1002428): tacrolimus; background.
