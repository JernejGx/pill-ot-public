"""
pbe.py — population bioequivalence (PBE) for in vitro data, FDA's linearized criterion.

The method is the one FDA writes out step by step in the appendix of the budesonide
inhalation suspension PSG (RLD 020929); 108 other PSGs point to that guidance for it. The
appendix also carries a worked example with every intermediate value, which is this
module's answer key (`eval/eval_be_calc_v1_0.py`).

    Step 1  criterion  ((muT-muR)^2 + (sT^2 - sR^2)) / max(sR^2, sT0^2) <= theta_p
    Step 2  MSB, MSW per product (containers within batches, life stages within containers)
    Step 3  sigma_R decides reference-scaled (sigma_R > sigma_T0) or constant-scaled
    Step 4  linearized point estimate Eq and its 95% upper bound H_eta = Eq + sqrt(sum U)
    Step 5  bioequivalent when H_eta <= 0

`one_sided=True` is the modified one-sided PBE of the fluticasone propionate nasal spray PSG
(RLD 020121, drug in small particles by cascade impactor): when muT >= muR it is the method
above; when muT < muR the mean term is dropped and only the variances are compared.
Its constant-scaled table prints E3c = MSB_R/m without the minus sign that the budesonide
appendix and its own Step 3A carry; the minus is the method (sigma_T^2 - sigma_R^2).

Plain numbers in, plain numbers out: no model, no I/O. Values are ln-transformed here unless
`log=False` (the FDA example works on the log scale of the measurement).

The acceptance limit is theta_p = ((ln L)^2 + epsilon) / sigma_T0^2. FDA's standard is L = 1.11 and
epsilon = 0.01, which FDA states as 2.0891; another L or epsilon gives an adjusted result. sigma_T0
and alpha stay as FDA has them. The life stage is optional: without it there is one stage (m = 1).
Fewer than 3 batches or 10 units per batch, and uneven batches, are computed and noted, never refused.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from scipy import stats

from .intake import MISSING
from .report import Result

SIGMA_T0 = 0.1                                    # regulatory constant
THETA_P = 2.0891                                  # ((ln 1.11)^2 + 0.01) / 0.01, as FDA states it
ALPHA = 0.05
LIMIT = 1.11                                      # FDA's average BE limit for in vitro data (0.90 to 1.11)
EPSILON = 0.01                                    # FDA's allowance for the variance term

REFERENCES = [
    "FDA, Draft Guidance on Budesonide Inhalation Suspension (RLD 020929), appendix: statistical "
    "method for in vitro PBE, with a worked example (the method's answer key).",
    "FDA, Draft Guidance on Fluticasone Propionate Nasal Spray (RLD 020121): modified one-sided PBE.",
]
FORMULAS = [
    ("PBE limit", "theta_p = ((ln L)^2 + epsilon) / sigma_T0^2   (FDA: L = 1.11, epsilon = 0.01, sigma_T0 = 0.1: 2.0891)"),
    ("container mean", "Xbar_ij = sum_k X_ijk / m   (product i, container j, life stage k)"),
    ("MSB", "MSB = m * sum_j (Xbar_j - Xbar)^2 / (N - 1)   (N = containers of the product)"),
    ("MSW", "MSW = sum_j sum_k (X_jk - Xbar_j)^2 / (N (m - 1))"),
    ("total SD", "sigma = sqrt(MSB/m + (m-1) MSW/m)"),
    ("procedure", "reference-scaled if sigma_R > sigma_T0, else constant-scaled"),
    ("mean term", "ED = delta^2,  delta = Xbar_T - Xbar_R;  "
                  "HD = (|delta| + t(1-alpha, N_T+N_R-2) * sqrt(MSB_T/(N_T m) + MSB_R/(N_R m)))^2"),
    ("test terms", "E1 = MSB_T/m,  E2 = (m-1) MSW_T/m;  H = df * E / chi2(alpha, df)"),
    ("reference terms", "E3 = -f MSB_R/m,  E4 = -f (m-1) MSW_R/m;  H = df * E / chi2(1-alpha, df);  "
                        "f = 1 + theta_p (reference-scaled) or 1 (constant-scaled)"),
    ("degrees of freedom", "E1: N_T - 1;  E2: N_T (m-1);  E3: N_R - 1;  E4: N_R (m-1)"),
    ("U", "U = (H - E)^2 for every term"),
    ("bound", "Eq = sum E (constant-scaled also - theta_p sigma_T0^2);  H_eta = Eq + sqrt(sum U)"),
    ("criterion", "population BE when H_eta <= 0"),
]


def _group(rows, log):
    """rows: dicts with product ('T'/'R'), batch, container, stage, value.
    Returns {product: {(batch, container): [values by stage]}} and the stage count."""
    by = {"T": defaultdict(dict), "R": defaultdict(dict)}
    stages = set()
    used = []
    for r in rows:
        p = r["product"]
        if p not in by:
            raise ValueError(f"product must be T or R, got {p!r}")
        if str(r["value"]).strip().upper() in MISSING:      # not measured: left out, and said so
            continue
        used.append(r)
        v = float(r["value"])
        if log:
            if v <= 0:
                raise ValueError(f"a value of {v} cannot be log-transformed")
            v = math.log(v)
        key = (str(r["batch"]), str(r["container"]))
        st = str(r.get("stage", "1"))
        if st in by[p][key]:
            raise ValueError(f"two values for {p} batch {key[0]} container {key[1]} stage {st}")
        by[p][key][st] = v
        stages.add(st)
    m = len(stages)
    for p, cont in by.items():
        if not cont:
            raise ValueError(f"no {'test' if p == 'T' else 'reference'} rows")
        for key, vals in cont.items():
            if len(vals) != m:
                raise ValueError(f"{p} batch {key[0]} container {key[1]} has {len(vals)} of {m} life stages")
        if len(cont) < 2:
            raise ValueError(f"{'test' if p == 'T' else 'reference'}: PBE needs at least 2 containers")
    return by, m, used


def _ms(cont, m):
    """MSB, MSW, the grand mean and the container count (n_k * l_k) for one product."""
    means = [sum(v.values()) / m for v in cont.values()]
    N = len(means)
    grand = sum(means) / N
    msb = m * sum((x - grand) ** 2 for x in means) / (N - 1)
    msw = (sum((x - mu) ** 2 for v, mu in zip(cont.values(), means) for x in v.values())
           / (N * (m - 1))) if m > 1 else 0.0
    return msb, msw, grand, N


def _batches(cont):
    return len({b for b, _ in cont})


def _design_notes(by) -> list:
    """Below the usual design, or uneven: computed all the same, and said."""
    notes = []
    for p, name in (("T", "Test"), ("R", "Reference")):
        per = Counter(b for b, _ in by[p])
        if len(per) < 3:
            notes.append(f"{name}: {len(per)} batch{'es' if len(per) != 1 else ''}; FDA's PSGs ask for three or more. "
                         "Computed as given.")
        low = sorted(b for b, n in per.items() if n < 10)
        if low:
            notes.append(f"{name}: fewer than 10 units in batch {', '.join(low)}; FDA's PSGs ask for no fewer than 10 "
                         "from each batch. Computed as given.")
        if len(set(per.values())) > 1:
            counts = ", ".join(f"{b}: {n}" for b, n in sorted(per.items()))
            notes.append(f"{name}: the batches have different numbers of units ({counts}). All units are analysed "
                         "as one pooled set.")
    return notes


def pbe(rows, *, log=True, one_sided=False, sigma_t0=SIGMA_T0, limit=LIMIT, epsilon=EPSILON, theta_p=None,
        alpha=ALPHA) -> Result:
    if limit <= 1 or epsilon < 0:
        raise ValueError("the average BE limit must be above 1 and the allowance for the variance term not negative")
    standard = limit == LIMIT and epsilon == EPSILON
    if theta_p is None:
        theta_p = THETA_P if standard else (math.log(limit) ** 2 + epsilon) / sigma_t0 ** 2
    by, m, used_rows = _group(rows, log)
    msb_t, msw_t, mean_t, NT = _ms(by["T"], m)
    msb_r, msw_r, mean_r, NR = _ms(by["R"], m)
    delta = mean_t - mean_r
    sigma_r = math.sqrt(msb_r / m + (m - 1) * msw_r / m)
    sigma_t = math.sqrt(msb_t / m + (m - 1) * msw_t / m)
    scaled = "reference" if sigma_r > sigma_t0 else "constant"
    drop_mean = one_sided and delta < 0

    chi = stats.chi2.ppf
    t_q = stats.t.ppf(1 - alpha, NT + NR - 2)

    def comp(E, df, reference):
        """H for a variance term: df * E / chi2 quantile (alpha for test, 1-alpha for reference)."""
        H = df * E / chi(1 - alpha if reference else alpha, df)
        return H, (H - E) ** 2

    terms = {}
    ED = delta ** 2
    HD = (abs(delta) + t_q * math.sqrt(msb_t / (NT * m) + msb_r / (NR * m))) ** 2
    if not drop_mean:
        terms["D"] = (ED, HD, (HD - ED) ** 2)
    E1 = msb_t / m
    terms["1"] = (E1, *comp(E1, NT - 1, reference=False))
    if m > 1:
        E2 = (m - 1) * msw_t / m
        terms["2"] = (E2, *comp(E2, NT * (m - 1), reference=False))

    def criterion(kind):
        f = (1 + theta_p) if kind == "reference" else 1.0
        t = dict(terms)
        E3 = -f * msb_r / m
        t["3"] = (E3, *comp(E3, NR - 1, reference=True))
        if m > 1:
            E4 = -f * (m - 1) * msw_r / m
            t["4"] = (E4, *comp(E4, NR * (m - 1), reference=True))
        const = 0.0 if kind == "reference" else -theta_p * sigma_t0 ** 2
        Eq = sum(e for e, _, _ in t.values()) + const
        Uq = sum(u for _, _, u in t.values())
        return {"terms": t, "Eq": Eq, "Uq": Uq, "H_eta": Eq + math.sqrt(Uq)}

    ref, con = criterion("reference"), criterion("constant")
    used = ref if scaled == "reference" else con
    passed = used["H_eta"] <= 0

    ws = [("MSB_T", msb_t, "between-container mean square, test"),
          ("MSW_T", msw_t, "within-container mean square, test"),
          ("MSB_R", msb_r, "between-container mean square, reference"),
          ("MSW_R", msw_r, "within-container mean square, reference"),
          ("delta", delta, "mean test minus mean reference" + (" (log scale)" if log else "")),
          ("sigma_T", sigma_t, "total SD, test"), ("sigma_R", sigma_r, "total SD, reference"),
          ("m", m, "life stages"), ("containers T", NT, f"{_batches(by['T'])} batches"),
          ("containers R", NR, f"{_batches(by['R'])} batches"), ("theta_p", theta_p, "regulatory constant" if standard else f"((ln {limit:g})^2 + {epsilon:g}) / {sigma_t0:g}^2"),
          ("sigma_T0", sigma_t0, "regulatory constant")]
    for name, c in (("reference-scaled", ref), ("constant-scaled", con)):
        suffix = "s" if name.startswith("reference") else "c"
        for k, (E, H, U) in c["terms"].items():
            lab = k + (suffix if k in "34" else "")
            ws.append((f"{name}: E{lab}", E, f"H{lab} = {H:.9g}, U{lab} = {U:.9g}"))
        ws.append((f"{name}: Eq", c["Eq"], "linearized point estimate"))
        ws.append((f"{name}: Uq", c["Uq"], "sum of U"))
        ws.append((f"{name}: H_eta", c["H_eta"], "95% upper bound; BE needs <= 0"))

    notes = _design_notes(by)
    if len(used_rows) < len(rows):
        notes.append(f"{len(rows) - len(used_rows)} blank value(s) left out: those containers were not measured.")
    if drop_mean:
        notes.append("Modified one-sided PBE: test mean below reference, so the mean term is dropped.")
    if m == 1:
        notes.append("One life stage: MSW and the terms E2, E4 do not exist and are left out.")
    gmr = math.exp(delta)        # on the log scale either way: logs taken here, or supplied
    steps = [f"{'Log-transform each value (natural log); ' if log else 'Values used as given (already on the log scale); '}"
             "group by product, batch and container; each container needs every life stage.",
             "For each product compute the container means, MSB and MSW (section 6).",
             f"Compute sigma_R and sigma_T; sigma_R {'>' if scaled == 'reference' else '<='} sigma_T0 = {sigma_t0:g}, "
             f"so the {scaled}-scaled criterion decides.",
             "For both procedures compute each term E, its upper bound H (t or chi-square quantile) "
             "and U = (H - E)^2." + (" The mean term is dropped (one-sided, test mean lower)." if drop_mean else ""),
             "Eq = sum of E (minus theta_p sigma_T0^2 when constant-scaled); H_eta = Eq + sqrt(sum U).",
             "Population BE when H_eta of the deciding procedure is <= 0."]
    data = [{"product": r["product"], "batch": str(r["batch"]), "container": str(r["container"]),
             "stage": str(r.get("stage", "1")), "value": r["value"]} for r in used_rows]
    return Result(
        method="PBE (one-sided, modified)" if one_sided else "PBE",
        passed=passed,
        summary={"procedure": f"{scaled}-scaled", "sigma_R": sigma_r, "sigma_T": sigma_t,
                 "sigma_T/sigma_R": sigma_t / sigma_r, "geometric_mean_T": math.exp(mean_t),
                 "geometric_mean_R": math.exp(mean_r), "geometric_mean_ratio": gmr,
                 "point_estimate": used["Eq"], "upper_bound_95": used["H_eta"],
                 "reference_scaled_bound": ref["H_eta"], "constant_scaled_bound": con["H_eta"]},
        worksheet=ws, notes=notes,
        criterion=f"Population BE when the 95% upper bound H_eta of the {scaled}-scaled criterion is <= 0 "
                  f"(here {used['H_eta']:.6g}).",
        references=REFERENCES[:2] if one_sided else REFERENCES[:1],
        settings={"log-transform": log, "one-sided (020121)": one_sided, "average BE limit": limit,
                  "allowance for the variance term": epsilon, "sigma_T0": sigma_t0,
                  "theta_p": theta_p, "alpha": alpha, "life stages m": m},
        procedure=steps, formulas=FORMULAS, data=data, module="pillot/be_calc/pbe.py")
