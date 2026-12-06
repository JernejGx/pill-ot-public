# Reference-scaled ABE for highly variable drugs (FDA RSABE)

**Status: tested.** EMA dataset I equals Phoenix/WinNonlin running FDA's code in every
intermediate value to 6 digits; [BEBAC's reference table](https://forum.bebac.at/forum_entry.php?id=22547) examples 3 and 4 to the printed
digits; [Patterson & Jones](https://doi.org/10.1002/pst.498) (2012, SAS 9.1, n = 51) for the estimate, its interval and s²_WR.

## What it answers

For a highly variable reference (within-subject CV above about 30%), may the BE limits widen
with the reference's own variability? FDA's answer: scale when s_WR ≥ 0.294, and then the
product is bioequivalent when the 95% upper bound of (μT − μR)² − θ·s²_WR is ≤ 0 and the point
estimate is within 0.80–1.25.

## When to use it

- The PSG says the drug is highly variable and allows reference scaling (101 PSGs).
- Partial (TRR/RTR/RRT) or full (TRTR/RTRT) replicate design.

## How it works

[FDA's statistics guidance](https://www.fda.gov/media/163638/download), Appendix G (SAS code; the same in the progesterone and warfarin PSGs):

1. Per subject: I = mean(T) − mean(R) (subjects with every period of their sequence) and
   D = R1 − R2 (subjects with both R values).
2. I fitted with sequence only: estimate = mean of the sequence means, its SE, df = n − m.
3. D fitted with sequence only: s²_WR = residual mean square / 2.
4. If s_WR < 0.294: unscaled ABE with FDA's mixed model decides.
5. Otherwise Howe's 95% upper bound: x = est² − SE², bound from the 90% interval; y = −θ s²_WR,
   bound from χ²; critbound = (x + y) + √((boundx − x)² + (boundy − y)²), θ = (ln 1.25 / 0.25)².
6. Bioequivalent when critbound ≤ 0 and the point estimate is within 0.80–1.25.

## Assumptions and limits

- FDA's code is written for TRR/RTR/RRT and TRTR/RTRT; other sequences get a note.
- Subjects missing a period drop out of I or D as FDA's code drops them.
- The point estimate limits are compared at full precision.

## Choices made in Pill-ot Stats

- The criteria are fixed: the method is deliberately narrow.
- FDA's code followed step by step, including its I and D subsets.
- Without a sequence column, a subject with a missing value takes the one complete sequence
  that fits (otherwise it would form a sequence of its own and change the result).

## Options and alternatives

- **Adjusted**: excluding a subject with a reason.
- **EMA's ABEL** (widened Cmax limits up to 69.84–143.19%, CV-based): a different method,
  not built yet.
- **Unscaled ABE** (FDA mixed model) for comparison, or when the PSG does not allow scaling.
- **Plan**: "Sample size for RSABE (by simulation)".

## Sources

- [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download), Appendix G, with SAS code.
- [FDA, progesterone PSG (019781)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Progesterone_caps_19781_RC02-11.pdf) and [warfarin PSG (009218)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_009218.pdf): the same code.
- [Davit BM et al. AAPS J 2012;14:915](https://doi.org/10.1208/s12248-012-9406-x): FDA's account of the method.
- [Howe WG. J Am Stat Assoc 1974;69:789](https://doi.org/10.1080/01621459.1974.10480206): the upper bound.
- [BEBAC forum, entry 8245](https://forum.bebac.at/forum_entry.php?id=8245) (Phoenix with FDA's code on EMA dataset I) and [entry 22547](https://forum.bebac.at/forum_entry.php?id=22547) (the reference table): reference results.
- [Patterson SD, Jones B. Pharm Stat 2012;11:1](https://doi.org/10.1002/pst.498): SAS 9.1 results, n = 51. Its bound uses the FDA working group's early form, so only the estimate, interval and s²_WR are compared.
