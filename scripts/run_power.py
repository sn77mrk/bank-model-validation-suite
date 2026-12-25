#!/usr/bin/env python
"""Simulation study of the validation tests themselves: how often a light is red on a correct model (false alarm) and
how often it catches a defect of known size. Writes results/power/ (POWER.md, two CSV files, one figure)."""
import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):      # one thread per worker process
    os.environ.setdefault(_v, "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from bmv import power  # noqa: E402
from bmv.power_report import write_power  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--credit-reps", type=int, default=400)
    ap.add_argument("--market-reps", type=int, default=1000)
    ap.add_argument("--history-reps", type=int, default=1000)
    ap.add_argument("--quick", action="store_true", help="a few repetitions, smoke test (numbers are not meaningful)")
    ap.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    ap.add_argument("--out", default="results/power")
    a = ap.parse_args()
    if a.quick:
        a.credit_reps, a.market_reps, a.history_reps = 4, 8, 20
    t0 = time.time()
    with ProcessPoolExecutor(a.workers) as ex:              # map keeps the order, so the output does not depend on workers
        history = list(ex.map(power.pd_history, power.PD_FACTORS, [a.history_reps] * len(power.PD_FACTORS)))
        credit = list(ex.map(power.credit_rep, range(a.credit_reps), chunksize=4))
        market = list(ex.map(power.market_rep, range(a.market_reps), chunksize=8))
    raw = pd.DataFrame([r for part in credit + market for r in part])
    write_power(power.summarise(raw), pd.DataFrame([r for part in history for r in part]), raw, Path(a.out))
    print(f"Done in {time.time() - t0:.0f}s -> {a.out}/POWER.md")


if __name__ == "__main__":
    main()
