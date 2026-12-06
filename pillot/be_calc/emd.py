"""
emd.py — particle or globule size distributions that may not be monomodal: the earth mover's distance (EMD) of each
profile to the reference centre, then population bioequivalence on the distances (owner, 2026-11-14: "Build as checked").

What FDA asks (cyclosporine ophthalmic emulsion 050790, barium sulfate for oral suspension 208036): where the shape of
the distribution may not be monomodal, PBE on D50 and SPAN may not be enough. One approach: the average profile of all
RLD samples is the RLD centre; the EMD between each RLD sample and the centre, and between each test sample and the
centre; then PBE, as in the budesonide PSG (020929), between the two groups of distances. FDA says other justified
approaches may be proposed. The method is Hu et al. 2018 (FDA), EMD from Rubner, Tomasi & Guibas 2000.

    profile       amounts in size bins, each profile scaled to sum 1 (Hu: "standardized by its summation")
    centre        bin by bin, the mean of all reference profiles
    EMD           the least work to move one profile's mass onto the other's, with the distance between bin
                  locations as the ground distance (Rubner 2000). For one dimension with equal total mass this is
                  sum over bins of |F_P - F_C| times the gap to the next location, F the cumulative profile.
    locations     ln of the bin size by default: Hu 2018 (Fig. 8) found log-scaled locations more sensitive
    PBE           pbe.py on the distances: lot = batch, sample = container, replicate measurement = the level within
                  the container; the distances are ln-transformed, as PBE's criterion (ln 1.11) presumes

Status: checked. The EMD equals scipy's Wasserstein distance and the solution of Rubner's transport problem by linear
programming; the PBE step is the tested pbe() on the distances; simulated studies behave as Hu 2018 reports (a test
made like the reference passes, a shifted one fails) (`eval/eval_be_calc_v1_0.py`). No published paper gives
profiles with their result, so it cannot be tested.

Plain numbers in, plain numbers out: no model, no I/O.
"""
from __future__ import annotations

import math

from .intake import MISSING
from .pbe import EPSILON, LIMIT, pbe
from .report import Result

REFERENCES = [
    "FDA, Draft Guidance on Cyclosporine Ophthalmic Emulsion (050790) and on Barium Sulfate for Oral Suspension (208036): "
    "the RLD centre, EMD of each sample to it, PBE between the two groups of distances; other justified approaches allowed.",
    "Hu M et al. AAPS J 2018;20:62 (correction AAPS J 2020): the EMD-PBE approach, log-scaled locations, simulations.",
    "Rubner Y, Tomasi C, Guibas LJ. Int J Comput Vis 2000;40:99-121: the earth mover's distance.",
    "FDA, Draft Guidance on Budesonide Inhalation Suspension (020929), appendix: the PBE method used on the distances.",
]
FORMULAS = [
    ("profile", "p_i = amount in bin i / sum of the profile's amounts"),
    ("reference centre", "c_i = mean over all reference profiles of p_i"),
    ("location", "x_i = ln(size_i) (log-scaled) or size_i (linear), bins in increasing size"),
    ("EMD", "EMD(p, c) = sum_{i<n} |P_i - C_i| (x_{i+1} - x_i),  P_i = p_1 + ... + p_i,  C_i likewise"),
    ("PBE on the distances", "the PBE method (budesonide 020929) with the EMD values as the measurement: batch, container, "
                             "replicate measurement as the level within the container; ln of the distances"),
]


def _float(v, what):
    s = str(v).strip()
    if s.upper() in MISSING:
        return None
    try:
        x = float(s)
    except ValueError:
        raise ValueError(f"{what} {s!r} is not a number") from None
    if not math.isfinite(x):
        raise ValueError(f"{what} is not a finite number")
    return x


def emd_1d(p, q, locations) -> float:
    """EMD between two profiles on the same increasing locations, each summing to 1."""
    total, cp, cq = 0.0, 0.0, 0.0
    for i in range(len(locations) - 1):
        cp += p[i]
        cq += q[i]
        total += abs(cp - cq) * (locations[i + 1] - locations[i])
    return total


def profiles(rows):
    """{(product, batch, container, replicate): {size: amount}} and the sizes, checked to be the same for every profile."""
    prof, used = {}, []
    for r in rows:
        p = r["product"]
        if p not in ("T", "R"):
            raise ValueError(f"product must be T or R, got {p!r}")
        key = (p, str(r.get("batch", "")).strip(), str(r.get("container", "")).strip(), str(r.get("stage") or "").strip())
        if not key[1] or not key[2]:
            raise ValueError("every row needs a batch and a sample (container)")
        where = f"{p}, batch {key[1]}, sample {key[2]}" + (f", replicate {key[3]}" if key[3] else "")
        size = _float(r["size"], f"{where}: the size")
        amt = _float(r["value"], f"{where}: the amount")
        if size is None or amt is None:
            raise ValueError(f"{where}: every bin needs a size and an amount (0 where there is none)")
        if amt < 0:
            raise ValueError(f"{where}: an amount below zero ({amt:g}) in the bin at {size:g}")
        d = prof.setdefault(key, {})
        if size in d:
            raise ValueError(f"{where}: the bin at {size:g} appears twice")
        d[size] = amt
        used.append(r)
    sizes = None
    for key, d in prof.items():
        s = sorted(d)
        if sizes is None:
            sizes = s
        elif s != sizes:
            raise ValueError(f"{key[0]}, batch {key[1]}, sample {key[2]}: its size bins differ from the first profile's; "
                             "every profile needs the same bins")
        if sum(d.values()) <= 0:
            raise ValueError(f"{key[0]}, batch {key[1]}, sample {key[2]}: the amounts sum to zero")
    if not sizes or len(sizes) < 2:
        raise ValueError("at least 2 size bins are needed")
    return prof, sizes, used


def distances(rows, locations="log") -> dict:
    """Each profile scaled to 1, the reference centre and every profile's EMD to it; also the mean scaled profile of
    each product, for the plain statistics' chart. {dist: {(p, batch, sample, replicate): d}, sizes, centre, mean, used}."""
    if locations not in ("log", "linear"):
        raise ValueError("locations are 'log' or 'linear'")
    prof, sizes, used = profiles(rows)
    if locations == "log" and sizes[0] <= 0:
        raise ValueError("a size of zero or below has no logarithm; use linear locations")
    x = [math.log(s) for s in sizes] if locations == "log" else list(sizes)
    norm = {k: [d[s] / sum(d.values()) for s in sizes] for k, d in prof.items()}
    refs = [v for k, v in norm.items() if k[0] == "R"]
    if len(refs) < 2 or not any(k[0] == "T" for k in norm):
        raise ValueError("at least 2 reference profiles and 1 test profile are needed")
    centre = [sum(v[i] for v in refs) / len(refs) for i in range(len(sizes))]
    mean = {p: [sum(v[i] for k, v in norm.items() if k[0] == p) / sum(1 for k in norm if k[0] == p) for i in range(len(sizes))]
            for p in ("T", "R")}
    return {"dist": {k: emd_1d(v, centre, x) for k, v in norm.items()}, "sizes": sizes, "centre": centre, "mean": mean,
            "used": used, "n_ref": len(refs)}


def emd_pbe(rows, *, locations="log", limit=LIMIT, epsilon=EPSILON, one_sided=False) -> Result:
    info = distances(rows, locations)
    dist, sizes, used = info["dist"], info["sizes"], info["used"]
    refs = range(info["n_ref"])
    zero = [k for k, d in dist.items() if d <= 0]
    if zero:
        k = zero[0]
        raise ValueError(f"{k[0]}, batch {k[1]}, sample {k[2]} is exactly the reference centre (distance 0), which has no "
                         "logarithm for PBE")
    drows = [{"product": k[0], "batch": k[1], "container": k[2], **({"stage": k[3]} if k[3] else {}), "value": d}
             for k, d in dist.items()]
    res = pbe(drows, log=True, limit=limit, epsilon=epsilon, one_sided=one_sided)
    order = sorted(dist, key=lambda k: (k[0] != "T", k[1], k[2], k[3]))
    ws = [(f"EMD {k[0]}, batch {k[1]}, sample {k[2]}" + (f", replicate {k[3]}" if k[3] else ""), dist[k],
           "to the reference centre") for k in order]
    mean_d = {p: sum(d for k, d in dist.items() if k[0] == p) / sum(1 for k in dist if k[0] == p) for p in ("T", "R")}
    ws += [("mean EMD, T", mean_d["T"], "test to the reference centre"), ("mean EMD, R", mean_d["R"], "reference to its centre")]
    ws += [("PBE " + n, v, h) for n, v, h in res.worksheet]
    data = []
    for r in used:
        d = {"product": r["product"], "batch": str(r["batch"]), "sample": str(r["container"])}
        if r.get("stage") not in (None, ""):
            d["replicate"] = str(r["stage"])
        d["size"] = r["size"]
        d["amount"] = r["value"]
        data.append(d)
    notes = list(res.notes)
    notes.append("FDA names this as one approach; another scientifically justified approach may be proposed.")
    if mean_d["T"] < mean_d["R"] and not one_sided:
        notes.append("The test profiles are on average closer to the reference centre than the reference profiles are. The "
                     "two-sided PBE still counts this difference against the test.")
    return Result(
        method=f"Size distribution profiles: earth mover's distance to the reference centre ({locations} locations), then PBE",
        passed=res.passed,
        summary={**res.summary, "mean_emd_T": mean_d["T"], "mean_emd_R": mean_d["R"], "profiles_T": sum(1 for k in dist if k[0] == "T"),
                 "profiles_R": len(refs), "bins": len(sizes)},
        worksheet=ws, notes=notes, criterion=res.criterion + " (PBE on the ln of the distances to the reference centre).",
        references=REFERENCES + list(res.references),
        settings={"locations": "ln of the bin size" if locations == "log" else "the bin size", "profiles": "each scaled to sum 1",
                  "reference centre": "bin-by-bin mean of all reference profiles", "PBE on": "ln of the distances",
                  **res.settings},
        procedure=["Scale each profile (product, batch, sample, replicate) so that its amounts sum to 1.",
                   "Average all reference profiles bin by bin: the reference centre.",
                   f"Compute the EMD of every profile to the centre, with {'ln sizes' if locations == 'log' else 'sizes'} as "
                   "the bin locations.",
                   "Run PBE on the distances: test distances against reference distances, batch, sample and replicate as the "
                   "levels (section 7 lists PBE's steps).", *res.procedure],
        formulas=FORMULAS + list(res.formulas), data=data, module="pillot/be_calc/emd.py")
