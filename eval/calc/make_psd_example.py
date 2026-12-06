"""
make_psd_example.py — simulated particle size distributions with two peaks, for the EMD method's example and checks.

No published paper gives size profiles with their EMD-PBE result (owner, 2026-11-14: build EMD as checked), so the example
is simulated and says so. The design follows Hu et al. 2018 and FDA's PSGs: 3 batches per product, 10 samples per batch,
3 replicate measurements per sample, 40 log-spaced size bins from 0.05 to 20 um, volume % per bin.

    python eval/calc/make_psd_example.py      -> eval/calc/samples/emd_simulated_bimodal.csv

Each batch and sample draws its own peak positions and weight; each replicate measurement adds a small error per bin.
`shift` moves the test's peaks by that many bins (Hu 2018's bin-shifting simulation).
"""
from __future__ import annotations

import csv
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "eval" / "calc" / "samples" / "emd_simulated_bimodal.csv"
SEED = 20261114
N_BINS, LO, HI = 40, 0.05, 20.0
STEP = (math.log(HI) - math.log(LO)) / (N_BINS - 1)
SIZES = [round(math.exp(math.log(LO) + i * STEP), 4) for i in range(N_BINS)]


def _profile(mu1, mu2, w, sd=0.35):
    dens = [w * math.exp(-0.5 * ((math.log(s) - mu1) / sd) ** 2) + (1 - w) * math.exp(-0.5 * ((math.log(s) - mu2) / sd) ** 2)
            for s in SIZES]
    tot = sum(dens)
    return [100 * d / tot for d in dens]


def simulate(seed=SEED, batches=3, samples=10, reps=3, shift_bins=0.0, weight_t=0.0, digits=4):
    """Rows (product, batch, container, stage, size, value). shift_bins moves the test's peaks; weight_t adds to its first
    peak's weight."""
    rnd = random.Random(seed)
    rows = []
    for p in ("T", "R"):
        for b in range(1, batches + 1):
            bm1, bm2, bw = rnd.gauss(0, 0.04), rnd.gauss(0, 0.04), rnd.gauss(0, 0.02)
            for s in range(1, samples + 1):
                m1 = math.log(0.25) + bm1 + rnd.gauss(0, 0.04) + (shift_bins * STEP if p == "T" else 0)
                m2 = math.log(3.0) + bm2 + rnd.gauss(0, 0.04) + (shift_bins * STEP if p == "T" else 0)
                w = min(0.95, max(0.05, 0.55 + bw + rnd.gauss(0, 0.02) + (weight_t if p == "T" else 0)))
                base = _profile(m1, m2, w)
                for k in range(1, reps + 1):
                    vals = [max(0.0, v * math.exp(rnd.gauss(0, 0.03))) for v in base]
                    for size, v in zip(SIZES, vals):
                        rows.append({"product": p, "batch": b, "container": s, "stage": k, "size": size,
                                     "value": round(v, digits) if digits is not None else v})
    return rows


def main():
    rows = simulate()
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["product", "batch", "sample", "replicate", "size_um", "volume_pct"])
        for r in rows:
            w.writerow([r["product"], r["batch"], r["container"], r["stage"], r["size"], r["value"]])
    print(f"{len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
