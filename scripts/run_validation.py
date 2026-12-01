#!/usr/bin/env python
"""Simulate the book, fit the models, run every validation test, write results/ (Excel workbook, REPORT.md, figures)."""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bmv.report import write_all  # noqa: E402
from bmv.validation import run  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--quick", action="store_true", help="small book, smoke test")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    t0 = time.time()
    book, model, res = run(a.seed, a.quick)
    write_all(book, model, res, Path(a.out), a.seed)
    counts = {}
    for r in res.rows:
        counts[r["rag"]] = counts.get(r["rag"], 0) + 1
    print(f"Done in {time.time() - t0:.0f}s: {len(res.rows)} tests {counts}; {len(res.findings)} findings -> {a.out}/REPORT.md, {a.out}/validation_report.xlsx")


if __name__ == "__main__":
    main()
