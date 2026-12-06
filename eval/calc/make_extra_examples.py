"""
make_extra_examples.py — simulated example tables that show the layouts the published examples do not (owner, 2026-11-15:
"people might look at it and prepare their own data"). Each is labelled as simulated on the page.

    python eval/calc/make_extra_examples.py

    ratio_arithmetic_change.csv     a change from baseline per patient (negative values), arithmetic means, as for a clinical
                                    endpoint ratio or a PD endpoint where FDA states arithmetic means
    pbe_distance_simulated.csv      droplet size D50 by container and life stage (B, E) at two distances, one PBE per distance
    langmuir_two_conditions.csv     binding data at pH 4.0 and pH 7.0 in one table, one analysis per condition
    ivrt_release_two_stages.csv     cumulative amount released per area at 7 times, 6 cells per product at stage 1 (which does
                                    not meet 75-133.33%) and 12 more at stage 2
"""
from __future__ import annotations

import csv
import math
import random
from pathlib import Path

from make_binding_example import simulate as binding

OUT = Path(__file__).resolve().parents[2] / "eval" / "calc" / "samples"
SEED = 20261115


def _write(name, header, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"{len(rows)} rows -> {name}")


def ratio_change():
    rnd = random.Random(SEED)
    rows = []
    for p, mean in (("T", -3.05), ("R", -3.15)):
        for i in range(1, 61):
            rows.append([p, f"{p}{i:03d}", round(rnd.gauss(mean, 1.4), 2)])
    return rows


def pbe_distance():
    rnd = random.Random(SEED + 1)
    rows = []
    for p, shift in (("T", 0.02), ("R", 0.0)):
        for d, base in (("3 cm", math.log(38.0)), ("6 cm", math.log(46.0))):
            for b in (1, 2, 3):
                bm = rnd.gauss(0, 0.04)
                for c in range(1, 11):
                    cm = rnd.gauss(0, 0.05)
                    for st in ("B", "E"):
                        rows.append([p, b, c, st, d, round(math.exp(base + shift + bm + cm + rnd.gauss(0, 0.03)), 2)])
    return rows


def langmuir_conditions():
    rows = []
    for cond, k, seed in (("pH 4.0", {"T": (0.92, 7.05), "R": (0.95, 7.20)}, SEED + 2), ("pH 7.0", {"T": (1.15, 5.95), "R": (1.20, 6.10)}, SEED + 3)):
        for r in binding(seed=seed, k=k):
            rows.append([r["product"], r["replicate"], cond, r["conc"], r["ceq"], r["value"]])
    return rows


def ivrt_release():
    """Release = rate x sqrt(t) with a cell-to-cell spread; stage 1 drawn wider so it fails, stage 2 brings it in."""
    rnd = random.Random(20261119)           # a seed where stage 1 fails and all 18 pass, so the example shows both stages
    times = [0.5, 1, 2, 3, 4, 5, 6]
    rows = []
    for p, rate in (("T", 112.0), ("R", 100.0)):
        cell = 0
        for stage, n, cv in (("1", 6, 0.25), ("2", 12, 0.06)):
            for _ in range(n):
                cell += 1
                k = rate * math.exp(rnd.gauss(0, cv))
                for t in times:
                    rows.append([p, cell, stage, t, round(k * math.sqrt(t) * math.exp(rnd.gauss(0, 0.02)) - 3.0, 2)])
    return rows


def main():
    _write("ratio_arithmetic_change.csv", ["product", "patient", "change_from_baseline"], ratio_change())
    _write("pbe_distance_simulated.csv", ["product", "batch", "container", "stage", "distance", "D50_um"], pbe_distance())
    _write("langmuir_two_conditions.csv", ["product", "set", "pH", "initial_mM", "unbound_mM", "bound_mmol_per_g"],
           langmuir_conditions())
    _write("ivrt_release_two_stages.csv", ["product", "cell", "stage", "time_h", "released_ug_per_cm2"], ivrt_release())


if __name__ == "__main__":
    main()
