#!/usr/bin/env python
"""Real-data run: Freddie Mac sample loans, index returns, published Pillar 3 figures -> results_real/.

Reads data/config.yml. Only aggregate tables, figures and the findings log are written; no loan-level rows.
If the windows in the config are still TBD, it writes the observed default-rate series and a suggestion, then stops.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bmv.book import Windows  # noqa: E402
from bmv.data import freddie as fm  # noqa: E402
from bmv.data import market_data as md  # noqa: E402
from bmv.data import pillar3 as p3  # noqa: E402
from bmv.report import write_all  # noqa: E402
from bmv.validation import MarketSeries, run_book  # noqa: E402


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:16]


def quarter_to_index(label: str, first: str) -> int:
    return int(fm.quarter_index([int(label[:4]) * 100 + (int(label[-1]) - 1) * 3 + 1], first)[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "data" / "config.yml"))
    ap.add_argument("--out", default=str(ROOT / "results_real"))
    ap.add_argument("--vintages", type=int, nargs="*", help="subset of vintages (quick check)")
    a = ap.parse_args()
    cfg = yaml.safe_load(Path(a.config).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    sources = []

    fc = cfg["freddie"]
    folder = ROOT / fc["folder"]
    for o, p in fm.find_files(str(folder)):
        sources += [{"dataset": "Freddie Mac sample", "file": Path(f).name, "sha256_16": sha256(Path(f))} for f in (o, p)]
    first, last = fc["first_quarter"], fc["last_quarter"]
    macro = cfg.get("macro", {}).get("unemployment")
    macro = str(ROOT / macro) if macro else None
    vintages = a.vintages or fc.get("vintages")
    w = cfg["windows"]
    if "TBD" in (str(w["dev_end"]), str(w["recession"]), str(w["recovery"])):
        book = fm.load_book(str(folder), first, last, Windows(), macro, vintages, validate=False)
        rates = fm.default_rate_series(book)
        rates.to_csv(out / "default_rate_series.csv", index=False)
        s = fm.suggest_windows(rates, book.n_q)
        print(rates.to_string(index=False))
        print(f"\nSuggested windows (check against the series above, then write them into {a.config}):")
        print(f"  dev_end: {book.label(s['dev_end'])}\n  recession: {book.label(s['recession'])}\n  recovery: {book.label(s['recovery'])}")
        print(f"  (baseline {s['baseline_rate_%']:.2f}% per quarter, peak {s['peak_rate_%']:.2f}% in {book.label(s['peak_q'])})")
        sys.exit(2)
    windows = Windows.from_key_quarters(*(quarter_to_index(str(w[k]), first) for k in ("dev_end", "recession", "recovery")))
    book = fm.load_book(str(folder), first, last, windows, macro, vintages)

    mc = cfg["market"]
    series = []
    for item in mc["series"]:
        f = ROOT / mc["folder"] / item["file"]
        s = md.load_index_csv(str(f), item["name"])
        sources.append({"dataset": f"index: {item['name']}", "file": f.name, "sha256_16": sha256(f), **s.report})
        dates = s.dates[1:]
        series.append(MarketSeries(item["name"], s.r, md.regime_masks(dates, mc.get("regimes", {})), dates,
                                   start=int(mc.get("backtest_start_day", 500))))

    ac = cfg.get("alm", {})
    liq = None
    if ac.get("liq1") and (ROOT / ac["liq1"]).exists():
        irr = p3.read_irrbb(str(ROOT / ac["irrbb1"])) if ac.get("irrbb1") and (ROOT / ac["irrbb1"]).exists() else None
        knf = pd.read_csv(ROOT / ac["knf_lcr"]) if ac.get("knf_lcr") and (ROOT / ac["knf_lcr"]).exists() else None
        liq = p3.LiquidityInput(p3.read_liq1(str(ROOT / ac["liq1"])), irr, knf, str(ac.get("source", "published figures")))
        for k in ("liq1", "irrbb1", "knf_lcr"):
            if ac.get(k) and (ROOT / ac[k]).exists():
                sources.append({"dataset": f"published: {k}", "file": Path(ac[k]).name, "sha256_16": sha256(ROOT / ac[k])})

    book, model, res = run_book(book, model_kw={"max_term": int(fc.get("max_term_quarters", 120))},
                                market_series=series, liquidity=liq)
    res.tables["default_rates"] = fm.default_rate_series(book)
    res.tables["data_sources"] = pd.DataFrame(sources)
    header = (f"Public data: {book.source} ({book.span(0, book.n_q - 1)}, {book.loans.shape[0]:,} loans), "
              f"index returns ({', '.join(s.name for s in series)}), "
              f"{'published Pillar 3 liquidity figures (' + liq.source + ')' if liq else 'toy balance sheet (no Pillar 3 file)'}. "
              f"Credit-cycle proxy: {book.cycle_name}.")
    write_all(book, model, res, out, seed=0, header=header)
    (out / "run_info.json").write_text(json.dumps({"config": cfg, "n_loans": int(book.loans.shape[0]),
                                                   "n_loan_quarters": int(book.obs.shape[0]),
                                                   "n_defaults": int(book.defaults.shape[0]),
                                                   "completed_workouts": int(book.defaults.lgd.notna().sum()),
                                                   "seconds": round(time.time() - t0)}, indent=1, default=str))
    counts = pd.DataFrame(res.rows).rag.value_counts().to_dict()
    print(f"Done in {time.time() - t0:.0f}s: {len(res.rows)} tests {counts}; {len(res.findings)} findings -> {out}/REPORT.md")


if __name__ == "__main__":
    main()
