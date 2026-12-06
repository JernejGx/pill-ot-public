# Average bioequivalence, FDA mixed model (replicate designs)

**Status: tested.** On 20 datasets where SPSS converged with an interior solution, the
interval and −2 REML equal SPSS MIXED to 6 digits and the degrees of freedom are within
0.0005 ([ReplicateBE.jl validation table](https://github.com/PharmCat/ReplicateBE.jl)). EMA dataset I equals Phoenix/WinNonlin
(1.0710–1.2489). Still missing: a SAS run of FDA's own code on a public dataset.

## What it answers

The same question as ABE (is the 90% interval of the T/R ratio within 80.00–125.00%?), for
replicate designs, with the model FDA asks for there.

## When to use it

- Partial (TRR/RTR/RRT) and full (TRTR/RTRT) replicate designs submitted to FDA.
- Inside RSABE when s_WR < 0.294, and inside the NTI method (its unscaled 80–125% part).

## How it works

FDA's SAS code (statistics guidance; the progesterone and warfarin PSGs):
`MODEL Y = SEQ PER TRT / DDFM=SATTERTH; RANDOM TRT / TYPE=FA0(2) SUB=SUBJ G;
REPEATED / GRP=TRT SUB=SUBJ;`

1. Fixed effects: sequence, period, formulation.
2. Each subject has a random (T, R) pair with a 2×2 covariance G, plus a separate
   within-subject variance for T and for R.
3. Fitted by REML (Fisher scoring); when G would not be positive semi-definite, the FA0(2)
   (Cholesky) form holds it on the boundary, as SAS does.
4. T − R estimate, its variance, Satterthwaite degrees of freedom from the observed
   information at the optimum; 90% interval as for ABE.

## Assumptions and limits

- Log-normal data; missing periods are allowed (REML uses what each subject has).
- In a partial replicate, T is given once per subject, so s²_WT and G_TT cannot both be
  estimated; the note says so.
- Where G has rank 1 (on the boundary), programs differ in the degrees of freedom; this one
  holds the boundary parameter fixed, as SAS does with FA0(2).

## Choices made in Pill-ot Stats

- Alpha and the limits can be changed in the criteria step. The common limits are 90.00–111.11%, 85.00–117.65% and 75.00–133.33%; any other needs a justification, which the report prints. The result is then adjusted, with the standard result beside it.
- Without a sequence column, each subject's sequence comes from the order of its treatments;
  a subject with a missing period takes the one complete sequence that fits.
- Alpha 0.05 per side and limits 0.80–1.25 by default.

## Options and alternatives

- **Adjusted**: another alpha, other limits, excluding a subject with a reason.
- **ABE as EMA's Method A** (fixed-effects ANOVA) for EMA submissions.
- **RSABE** for highly variable drugs where the PSG allows scaling.

## Sources

- [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download): the PROC MIXED code for replicate designs.
- [FDA, progesterone PSG (019781)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Progesterone_caps_19781_RC02-11.pdf): the same code.
- [ReplicateBE.jl validation table](https://github.com/PharmCat/ReplicateBE.jl): SPSS MIXED results for 30 public and generated datasets.
- [BEBAC forum, entry 8245](https://forum.bebac.at/forum_entry.php?id=8245): Phoenix/WinNonlin on EMA dataset I.
- [Patterson SD, Jones B. Pharm Stat 2012;11:1](https://doi.org/10.1002/pst.498): a partial replicate analysed in SAS.
- [Shumaker RC, Metzler CM. Drug Inf J 1998;32:1063](https://doi.org/10.1177/009286159803200426): a full replicate dataset (phenytoin).
