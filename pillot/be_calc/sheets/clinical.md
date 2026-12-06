# Clinical endpoint BE, difference in success rates

**Status: tested.** FDA's own formula, and it reproduces two independent publications:
[Newcombe (1998)](https://doi.org/10.1002/%28SICI%291097-0258%2819980430%2917:8%3C873::AID-SIM779%3E3.0.CO;2-I) Table II, methods 1 and 2, all 8 contrasts to the 4 printed decimals; PHUSE
CAMIS's intervals for 36/154 vs 12/77 to 6 decimals (three R packages).

## What it answers

In a clinical endpoint BE study with a success/failure endpoint, is the test's success rate
equivalent to the reference's? The 90% interval of the difference pT − pR, with Yates'
correction, must lie within −0.20 to +0.20.

## When to use it

- PSGs with a clinical endpoint BE study and a dichotomous endpoint (topical, local-acting
  products): 21 spell the formula out, the rest point to the same method.

## How it works

1. pT = cT / nT, pR = cR / nR (successes over patients in the analysis population).
2. se = √(pT(1 − pT)/nT + pR(1 − pR)/nR); Yates' correction cc = (1/nT + 1/nR)/2.
3. L = (pT − pR) − 1.645·se − cc; U = (pT − pR) + 1.645·se + cc.
4. Equivalent when L ≥ −0.20 and U ≤ +0.20.

## Assumptions and limits

- The analysis population (per-protocol for equivalence) is the user's choice; the counts
  entered are used as they are.
- Not computed: the PSGs also ask that test and reference are each superior to placebo; they
  name no single test for that.
- With very small counts a limit can pass ±1 (Newcombe's "overshoot"); a note covers it.

## Choices made in Pill-ot Stats

- The margin, z and Yates' correction can be changed in the criteria step. A margin other than 0.20 needs a justification, which the report prints. The result is then adjusted, with the standard result beside it.
- 1.645 as FDA prints it, not 1.6448536…; Yates' correction on, as FDA writes it.

## Options and alternatives

- **Adjusted**: another equivalence margin.
- **Not built yet**: other interval methods Newcombe compares (e.g. the score / hybrid score
  intervals); continuous endpoints (ratio of means); the superiority-to-placebo tests.

## Sources

- [FDA PSGs with clinical endpoint studies, e.g. mebendazole (017481)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Mebendazole_draft_Oral%20tab%20chewable_RLD%2017481_RC02-09.pdf): the formula with 1.645 and Yates' correction, margin ±0.20.
- [Newcombe RG. Stat Med 1998;17:873](https://doi.org/10.1002/%28SICI%291097-0258%2819980430%2917:8%3C873::AID-SIM779%3E3.0.CO;2-I): reference results, Table II.
- [PHUSE CAMIS, Confidence intervals for independent proportions](https://psiaims.github.io/CAMIS/): reference results, 36/154 vs 12/77.
