# Size distribution profiles: earth mover's distance, then PBE

**Status: checked.** The earth mover's distance agrees with scipy's Wasserstein distance and with the
solution of Rubner's transport problem by linear programming. The PBE step is the tested PBE method
applied to the distances. Simulated studies behave as Hu et al. (2018) report: a test made like the
reference passes, a shifted or reweighted one fails. No published paper gives size profiles together
with their result, so the method cannot yet be tested against one.

## What it answers

Does the test's particle or globule size distribution have the same shape as the reference's, peaks
included? PBE on D50 and SPAN can miss a second peak. Here every sample's whole profile is compared
with the average reference profile, and the test's distances are judged against the reference's own.

## When to use it

- The PSGs for [cyclosporine ophthalmic emulsion (050790)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Cyclosporine_ophthalmic%20emulsion_RLD%20050790_RV09-16.pdf)
  and [barium sulfate for oral suspension (208036)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Barium%20sulfate_oral%20supension_NDA%20208036_RC11-17.pdf)
  and 208143, where the distribution may not be monomodal.
- Any size distribution measured on a fixed set of bins, by laser diffraction or light scattering,
  where the shape matters.
- FDA names this as one approach; another justified approach may be proposed.

## How it works

1. One row per product, batch, sample, replicate measurement (optional) and size bin, with the amount
   in the bin (for example volume %). Every profile must use the same bins.
2. Each profile is scaled to sum to 1.
3. The reference centre is the bin-by-bin mean of all reference profiles.
4. The earth mover's distance of each profile to the centre: the least work needed to move one
   profile's mass onto the other's, where moving a unit of mass costs the distance between bins. In
   one dimension it is the sum over bins of the gap between the two cumulative profiles times the
   width to the next bin.
5. Bins sit at the logarithm of their size by default, as Hu et al. found more sensitive.
6. PBE, as in the budesonide PSG, on the ln of the distances: batch, sample and replicate measurement
   are the levels. The 95% upper bound of the linearized criterion must be at most 0.

## Assumptions and limits

- Every profile has the same bins, and the amounts are not below zero.
- The distances are judged by PBE, which assumes their logarithms are roughly normal.
- The PBE is two-sided: a test whose profiles sit closer to the reference centre than the reference's
  own also counts as a difference. The report notes when this happens.
- A profile exactly equal to the centre has distance 0 and no logarithm; the calculation stops.
- The method compares shapes. It does not replace the D50 and SPAN comparisons a PSG may also ask for.

## Choices made in Pill-ot Stats

- Log locations by default; linear locations are a choice, not an adjustment, as FDA does not say.
- PBE on the ln of the distances, since PBE's criterion is built on ln 1.11. Hu et al. do not state
  the scale explicitly.
- The PBE settings are the budesonide PSG's: 0.90 / 1.11, ε 0.01, σ0² 0.01, 95% upper bound. A
  different limit or ε is an adjustment, with the standard result beside it.
- Replicate measurements of a sample are the level within the sample, as in Hu et al.'s lot, sample
  and replicate structure.

## Options and alternatives

- **Linear locations** instead of log.
- **The modified one-sided PBE** (FDA's statistics guidance, Appendix E), which does not count it
  against the test when its profiles sit closer to the reference centre. FDA's EMD guidances point
  to the standard PBE, so this is an adjustment, with the standard result beside it.
- **Not built:** the Kolmogorov–Smirnov or Euclidean distance (Hu et al. found them less sensitive or
  less discriminating), and PBE on D50 and SPAN (available through the PBE method). PBE on the raw
  distances is not offered: FDA defines PBE on log-transformed values. EMA has no guidance on comparing
  size distributions this way.

## Sources

- [FDA, cyclosporine ophthalmic emulsion PSG (050790)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Cyclosporine_ophthalmic%20emulsion_RLD%20050790_RV09-16.pdf): the RLD centre, EMD to it, PBE on the distances.
- [FDA, barium sulfate for oral suspension PSG (208036)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Barium%20sulfate_oral%20supension_NDA%20208036_RC11-17.pdf): the same approach for a particle size distribution.
- [Hu M et al. AAPS J 2018;20:62](https://doi.org/10.1208/s12248-018-0212-y): the EMD-PBE approach, log locations, simulations; [correction 2020](https://doi.org/10.1208/s12248-020-00479-4).
- [Rubner Y, Tomasi C, Guibas LJ. Int J Comput Vis 2000;40:99](https://doi.org/10.1023/A:1026543900054): the earth mover's distance.
- [FDA, Statistical Approaches to Establishing Bioequivalence (2026)](https://www.fda.gov/media/163638/download): the EMD profile comparison (section III.A.6) and PBE on log-transformed values.
- [FDA, budesonide inhalation suspension PSG (020929)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020929.pdf): the PBE method used on the distances.
