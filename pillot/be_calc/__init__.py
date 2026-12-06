"""
be_calc — the BE calculator's tested methods (C1, 8.3.0).

Fixed, tested Python does the arithmetic; the model only picks the method the PSG requires
and proposes the column mapping, which the user confirms (owner, 2026-11-04). A method is
"tested" only when `eval/eval_be_calc_v1_0.py` reproduces published results with it.
Plan and decisions: `docs/design/BE_CALC_PLAN.md`.

    pbe.pbe   in vitro population BE, FDA's linearized criterion (020929; one-sided 020121)
    abe.abe   average BE, fixed-effects ANOVA (2x2; replicate as EMA Method A)
    abe.s_wr  reference within-subject SD (EMA's estimator)
    mixed.mixed_abe  replicate-design ABE, FDA's mixed model (PROC MIXED FA0(2), Satterthwaite)
    rsabe.rsabe  reference-scaled ABE for highly variable drugs (FDA Appendix G)
    rsabe.nti    reference-scaled ABE for NTI drugs, with s_WT/s_WR (FDA Appendix F)
    f2.f2     dissolution similarity factor; time points by the EMA, FDA (both readings) or WHO 85% rule
    clinical.diff_rates  clinical endpoint, difference in rates (FDA's PSG formula; Newcombe 1998, CAMIS)
    power.sample_size_abe  Plan: ABE sample size, exact power (Davit 2012 Table I)
    power_scaled.sample_size_scaled  Plan: RSABE / NTI sample size by simulation (checked)
    bootf2.boot_f2  bootstrap 90% CI of the expected f2 (EMA Q&A 3.11; tested: Noce 2020, Shah 1998)
    report    the reproducible report every method returns (D9)
    service   Pill-ot Stats' only entry to this library: catalogue, column card, run, labels
    intake    paste / CSV / Excel -> a table, the column card, the rows a method takes
"""
