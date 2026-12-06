# Reference library

Every source behind the built-in methods, and what each one supports.

## Regulatory

| Source | Supports |
|---|---|
| [FDA, Statistical Approaches to Establishing Bioequivalence (final, May 2026)](https://www.fda.gov/media/163638/download) | ABE, FDA mixed model, RSABE (Appendix G), NTI (Appendix F), PBE (Appendices D, E) |
| [FDA, Dissolution Testing of Immediate Release Solid Oral Dosage Forms (1997)](https://www.fda.gov/media/70936/download) | f2, the 85% rule, CV conditions |
| [FDA, SUPAC-IR (1995)](https://www.fda.gov/media/70949/download) | f2 in post-approval changes |
| [FDA, Statistical Information from the June 1999 Draft Guidance](https://www.fda.gov/media/70878/download) | PBE: batches, units, life stages |
| [FDA, BA and BE Studies for Nasal Aerosols and Nasal Sprays for Local Action (draft, 2003)](https://www.fda.gov/media/70867/download) | in vitro tests for nasal products |
| [ICH M13A, Bioequivalence for Immediate-Release Solid Oral Dosage Forms](https://www.fda.gov/media/165049/download) | ABE |
| [ICH M9, Biopharmaceutics Classification System-Based Biowaivers](https://www.fda.gov/media/148472/download) | f2, early CV points |
| [FDA, budesonide inhalation suspension PSG (020929)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020929.pdf) | PBE, the worked example |
| [FDA, fluticasone propionate nasal spray PSG (020121)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_020121.pdf) | one-sided PBE |
| [FDA, glucagon PSG (210134)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_210134.pdf) | one-sided PBE |
| [FDA, progesterone PSG (019781)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Progesterone_caps_19781_RC02-11.pdf) | FDA mixed model, RSABE code |
| [FDA, warfarin PSG (009218)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_009218.pdf) | RSABE and NTI code |
| [FDA, cholestyramine PSG (016640, 019669)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Cholestyramine_oral%20powder_74557%20and%2074558_RV06-15.pdf) | equilibrium binding: the Langmuir protocol, k1 and k2, 80–120% |
| [FDA, sevelamer hydrochloride PSG (021179)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Sevelamer_HCl_tab_021179_RV12-14.pdf) | phosphate binding by condition, 12 repetitions |
| [FDA, lanthanum carbonate PSG (021468)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/PSG_021468.pdf) | phosphate binding, the 90% CI of k2 without limits |
| [FDA, cyclosporine ophthalmic emulsion PSG (050790)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Cyclosporine_ophthalmic%20emulsion_RLD%20050790_RV09-16.pdf) | size distribution shape: EMD to the RLD centre, then PBE |
| [FDA, barium sulfate for oral suspension PSG (208036)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Barium%20sulfate_oral%20supension_NDA%20208036_RC11-17.pdf) | the same, for a particle size distribution |
| [FDA, SUPAC-SS: Nonsterile Semisolid Dosage Forms (1997)](https://www.fda.gov/media/71141/download) | IVRT: the two-stage procedure, ranks, 75–133.33%, a worked example |
| [FDA, In Vitro Release Test Studies for Topical Drug Products Submitted in ANDAs (draft, 2022)](https://www.fda.gov/media/162476/download) | IVRT: the pivotal comparison by USP <1724>; linearity |
| [FDA, mebendazole PSG (017481)](https://www.accessdata.fda.gov/drugsatfda_docs/psg/Mebendazole_draft_Oral%20tab%20chewable_RLD%2017481_RC02-09.pdf) | clinical endpoint formula |
| [EMA, Guideline on the Investigation of Bioequivalence, CPMP/EWP/QWP/1401/98 Rev. 1](https://www.ema.europa.eu/en/documents/scientific-guideline/guideline-investigation-bioequivalence-rev1_en.pdf) | ABE, Method A, f2 Appendix I |
| [EMA, Clinical pharmacology and pharmacokinetics Q&A](https://www.ema.europa.eu/en/scientific-guidelines/clinical-pharmacology-pharmacokinetics-questions-answers) | f2 time points, bootstrap f2 (3.11) |
| [EMA, Annex I: statistical methods compatible with the guideline](https://www.ema.europa.eu/en/documents/other/31-annex-i-statistical-analysis-methods-compatible-ema-bioequivalence-guideline_en.pdf) | ABE |
| [EMA, Annex II: example dataset](https://www.ema.europa.eu/en/documents/other/31-annex-ii-statistical-analysis-bioequivalence-study-example-data-set_en.pdf) | ABE |
| [EMA, Reflection paper on the dissolution specification for generic IR products](https://www.ema.europa.eu/en/documents/scientific-guideline/reflection-paper-dissolution-specification-generic-solid-oral-immediate-release-products-systemic-action-first-version_en.pdf) | early CV points |
| [EMA, Equivalence studies for locally applied, locally acting products in the GI tract, CPMP/EWP/239/95 Rev. 1](https://www.ema.europa.eu/en/documents/scientific-guideline/guideline-equivalence-studies-demonstration-therapeutic-equivalence-locally-applied-locally-acting-products-gastrointestinal-tract-revision-1_en.pdf) | in vitro binding studies as surrogates; ±10% for in vitro similarity |
| [WHO, Multisource (generic) pharmaceutical products, TRS 1003 Annex 6 (2017)](https://www.who.int/docs/default-source/medicines/norms-and-standards/guidelines/regulatory-standards/trs1003-annex6-who-multisource-pharmaceutical-products-interchangeability.pdf) | the WHO f2 rules |

## Papers

| Source | Supports |
|---|---|
| [Schütz, Labes & Fuglsang. AAPS J 2014;16:1292](https://doi.org/10.1208/s12248-014-9661-0) | ABE 2×2 reference results |
| [Schütz, Labes, Tomashevskiy et al. AAPS J 2020;22:44](https://doi.org/10.1208/s12248-020-0427-6) | replicate-design reference results |
| [Park, Kim & Bae. Transl Clin Pharmacol 2020;28:175](https://doi.org/10.12793/tcp.2020.28.e20) | ABE against SAS PROC GLM |
| [Patterson & Jones. Pharm Stat 2012;11:1](https://doi.org/10.1002/pst.498) | RSABE estimation steps against SAS 9.1 |
| [Shumaker & Metzler. Drug Inf J 1998;32:1063](https://doi.org/10.1177/009286159803200426) | full replicate dataset (phenytoin) |
| [Davit et al. AAPS J 2012;14:915](https://doi.org/10.1208/s12248-012-9406-x) | RSABE background; ABE sample size Table I |
| [Jiang et al. AAPS J 2015;17:891](https://doi.org/10.1208/s12248-015-9753-5) | NTI method; scaled sample size |
| [Anno et al. AAPS J 2025;27:42](https://doi.org/10.1208/s12248-025-01020-1) | NTI background |
| [Alloway et al. PLoS Med 2017](https://doi.org/10.1371/journal.pmed.1002428) | NTI background |
| [Howe. J Am Stat Assoc 1974;69:789](https://doi.org/10.1080/01621459.1974.10480206) | the upper bound in RSABE and NTI |
| [Owen. Biometrika 1965;52:437](https://doi.org/10.1093/biomet/52.3-4.437) | exact power |
| [Shah, Tsong, Sathe & Liu. Pharm Res 1998;15:889](https://doi.org/10.1023/A:1011976615750) | f2, bootstrap f2, bias-corrected f2 |
| [Diaz et al. AAPS J 2016;18:15](https://doi.org/10.1208/s12248-015-9830-9) | f2; agencies' rules compared |
| [Stevens et al. AAPS J 2015;17:301](https://doi.org/10.1208/s12248-015-9723-y) | FDA's view of f2 and bootstrap |
| [Noce et al. Eur J Pharm Sci 2020;146:105259](https://doi.org/10.1016/j.ejps.2020.105259) | bootstrap f2 reference results named by EMA |
| [Ma, Lin & Liu. Stat Sin 1999;9:1011](https://www3.stat.sinica.edu.tw/statistica/j9n4/j9n48/j9n48.htm) | expected f2 |
| [Ma, Wang, Liu & Tsong. J Biopharm Stat 2000;10:229](https://doi.org/10.1081/BIP-100101024) | expected f2 |
| [Hyndman & Fan. Am Stat 1996;50:361](https://doi.org/10.1080/00031305.1996.10473566) | the nine percentile definitions |
| [Efron & Tibshirani. An Introduction to the Bootstrap (1993)](https://doi.org/10.1201/9780429246593) | BCa |
| [Mendyk et al. Dissolut Technol 2013;20:13](https://doi.org/10.14227/DT200113P13) | PhEq_bootstrap |
| [Zhang et al. AAPS J 2010;12:263](https://doi.org/10.1208/s12248-010-9185-1) | DDSolver |
| [Newcombe. Stat Med 1998;17:873](https://doi.org/10.1002/%28SICI%291097-0258%2819980430%2917:8%3C873::AID-SIM779%3E3.0.CO;2-I) | clinical endpoint reference results |
| [Swearingen et al. J Pharm Biomed Anal 2002;29:195](https://doi.org/10.1016/S0731-7085(02)00007-9) | Langmuir constants of sevelamer; how k1 and k2 are read from the line |
| [Yang et al. J Pharm Sci 2016;105:864](https://doi.org/10.1002/jps.24572) | FDA's binding study of sevelamer; the 90% CI of the k2 ratio |
| [Hu et al. AAPS J 2018;20:62](https://doi.org/10.1208/s12248-018-0212-y) | EMD then PBE for size distributions; log locations |
| [Hu et al. AAPS J 2020, correction](https://doi.org/10.1208/s12248-020-00479-4) | correction to the 2018 paper's measurement description |
| [Rubner, Tomasi & Guibas. Int J Comput Vis 2000;40:99](https://doi.org/10.1023/A:1026543900054) | the earth mover's distance |
| [Tiffner et al. Int J Pharm 2021;609:121186](https://doi.org/10.1016/j.ijpharm.2021.121186) | IVRT applied to six acyclovir products |
| [Grmaš J, Lužar-Stiffler V, Dreu R, Injac R. AAPS PharmSciTech 2019;20:38](https://doi.org/10.1208/s12249-018-1223-9) | ABE against PBE for nasal sprays |

## Software and public results

| Source | Supports |
|---|---|
| [ReplicateBE.jl validation table (Arnautov)](https://github.com/PharmCat/ReplicateBE.jl) | FDA mixed model reference results (SPSS MIXED) |
| [BEBAC forum, entry 8245](https://forum.bebac.at/forum_entry.php?id=8245) | RSABE: Phoenix with FDA's code |
| [BEBAC forum, entry 22547](https://forum.bebac.at/forum_entry.php?id=22547) | RSABE: the reference table |
| [BEBAC forum, entry 17757](https://forum.bebac.at/forum_entry.php?id=17757) | NTI: s_WT/s_WR |
| [replicateBE (R package)](https://cran.r-project.org/package=replicateBE) | replicate-design analyses |
| [bootf2 (R package)](https://cran.r-project.org/package=bootf2) | f2 readings; R code in reports |
| [PowerTOST (R package)](https://cran.r-project.org/package=PowerTOST) | exact power; RSABE and NTI sizing |
| [NIST Statistical Reference Datasets, Misra1d](https://www.itl.nist.gov/div898/strd/nls/data/misra1d.shtml) | certified values for the Langmuir curve (nonlinear fit) |
| [PHUSE CAMIS, independent proportions](https://psiaims.github.io/CAMIS/) | clinical endpoint reference results |
