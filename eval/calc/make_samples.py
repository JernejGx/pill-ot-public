"""
make_samples.py — write one sample report per tested method to `eval/calc/samples/`, from
the reference data, so the report format can be read and reviewed without running the app.

    python eval/calc/make_samples.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "pillot"), str(ROOT / "eval"), str(ROOT / "eval" / "calc")]

import eval_be_calc_v1_0 as E  # noqa: E402
from be_calc.abe import abe  # noqa: E402
from be_calc.clinical import diff_rates  # noqa: E402
from be_calc.f2 import f2  # noqa: E402
from be_calc.mixed import mixed_abe  # noqa: E402
from be_calc.rsabe import nti, rsabe  # noqa: E402
from be_calc.pbe import pbe  # noqa: E402
from be_calc.report import data_csv, to_markdown  # noqa: E402
from read_rda import read_rda  # noqa: E402

OUT = ROOT / "eval" / "calc" / "samples"


def main():
    OUT.mkdir(exist_ok=True)
    shah = read_rda(E.DATA / "f2_shah1998" / "shah1998.rda")["shah1998"]
    units = lambda d: {k: v for k, v in d.items() if k != "time"}  # noqa: E731
    samples = {
        "abe_2x2_dataset_A": (abe(E._abe_2014(1)), "Schütz, Labes & Fuglsang 2014, dataset A (ESM1.txt)"),
        "abe_replicate_DS02_ema": (abe(E._rep_2020(2)), "EMA dataset II (DS02.csv, 2020 reference set)"),
        "mixed_fda_ema_set_I": (mixed_abe(E._mixed_rows("DF4"), log=False),
                                "EMA dataset I as natural logs (DF4 of the ReplicateBE.jl validation set)"),
        "rsabe_ema_set_I": (rsabe(E._rep_2020(1)), "EMA dataset I (DS01.csv, 2020 reference set)"),
        "nti_DS05": (nti(E._rep_2020(5)), "DS05.csv of the 2020 reference set (TRRT/RTTR)"),
        "f2_shah1998_test1": (f2(shah["ref"]["time"], units(shah["test1"]), units(shah["ref"])),
                              "Shah et al. 1998, test batch 1 against the reference"),
        "pbe_020929_example": (pbe(E._rows(), log=False), "FDA budesonide PSG (RLD 020929), appendix example"),
        "clinical_endpoint_example": (diff_rates(60, 100, 55, 100), "illustration: 60/100 vs 55/100 successes"),
    }
    for name, (res, source) in samples.items():
        (OUT / f"{name}.md").write_text(to_markdown(res, source=source), encoding="utf-8")
        (OUT / f"{name}.csv").write_text(data_csv(res), encoding="utf-8")
    print(f"{len(samples)} reports in {OUT}")


if __name__ == "__main__":
    main()
