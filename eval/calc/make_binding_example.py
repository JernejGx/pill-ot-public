"""
make_binding_example.py — simulated equilibrium binding data for the Langmuir method's example and checks.

No published paper gives raw binding data with its result (owner, 2026-11-14: build Langmuir as checked), so
the example is simulated and says so. The constants are near Swearingen et al. 2002, Table 1, pH 7.0
(sevelamer: k1 about 1.2 per mM, k2 about 6.1 mmol/g); the design follows FDA's binding PSGs: eight phosphate
concentrations and 12 replicate sets per product, at one condition.

    python eval/calc/make_binding_example.py      -> eval/calc/samples/langmuir_simulated_sevelamer.csv

Each set draws its own k1 and k2 (set-to-set variation), solves the mass balance for the unbound
concentration, and adds a 2% assay error to it; the amount bound is then computed from the measured
unbound concentration, as a laboratory does.
"""
from __future__ import annotations

import csv
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "eval" / "calc" / "samples" / "langmuir_simulated_sevelamer.csv"
SEED = 20261114
CONC = [1.0, 2.5, 5.0, 7.5, 10.0, 15.0, 25.0, 40.0]      # initial phosphate, mM
VOLUME_L, MASS_G = 0.15, 0.40                              # medium and binder, as in Swearingen 2002


def _unbound(c0, k1, k2):
    """Ceq solving k1 k2 C / (1 + k1 C) = (c0 - C) V / m, the root in (0, c0)."""
    f = VOLUME_L / MASS_G
    # (c0 - C) f (1 + k1 C) = k1 k2 C  ->  -k1 f C^2 + (f k1 c0 - f - k1 k2) C + f c0 = 0
    a, b, c = -k1 * f, f * k1 * c0 - f - k1 * k2, f * c0
    disc = b * b - 4 * a * c
    roots = [(-b + s * math.sqrt(disc)) / (2 * a) for s in (1, -1)]
    return next(r for r in roots if 0 < r < c0)


def simulate(seed=SEED, k=None, sets=12, cv_k1=0.08, cv_k2=0.03, cv_assay=0.02, conc=CONC, digits=4):
    """Rows (product, replicate, conc, ceq, value) for T and R; k = {"T": (k1, k2), "R": (k1, k2)}; digits=None keeps
    full precision."""
    rnd_ = (lambda x: round(x, digits)) if digits is not None else (lambda x: x)
    k = k or {"T": (1.15, 5.95), "R": (1.20, 6.10)}
    rnd = random.Random(seed)
    rows = []
    for p in ("T", "R"):
        for s in range(1, sets + 1):
            k1 = k[p][0] * math.exp(rnd.gauss(0, cv_k1))
            k2 = k[p][1] * math.exp(rnd.gauss(0, cv_k2))
            for c0 in conc:
                ceq = _unbound(c0, k1, k2) * math.exp(rnd.gauss(0, cv_assay)) if cv_assay else _unbound(c0, k1, k2)
                ceq = rnd_(ceq)
                rows.append({"product": p, "replicate": s, "conc": c0, "ceq": ceq, "value": rnd_((c0 - ceq) * VOLUME_L / MASS_G)})
    return rows


def main():
    rows = simulate()
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["product", "set", "initial_mM", "unbound_mM", "bound_mmol_per_g"])
        for r in rows:
            w.writerow([r["product"], r["replicate"], r["conc"], r["ceq"], r["value"]])
    print(f"{len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
