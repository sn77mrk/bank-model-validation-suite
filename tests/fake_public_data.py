"""Writes FAKE files in the layouts of the real sources (Freddie Mac sample files, index CSVs, LIQ1, IRRBB1, FRED
UNRATE) so the whole real-data pipeline can be exercised offline in CI. Every number is random; none is real."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from bmv.data import freddie as fm
from bmv.market import simulate_returns

LIQ1 = """row,item,unweighted,weighted
1,Total HQLA,,1000
2,Retail deposits,5000,400
3,Stable deposits,3000,150
4,Less stable deposits,2000,250
5,Unsecured wholesale funding,1500,500
6,Operational deposits,400,100
7,Non-operational deposits,900,300
8,Unsecured debt,100,100
9,Secured wholesale funding,,0
10,Additional requirements,800,80
11,Derivatives,,30
12,Debt products,,0
13,Credit and liquidity facilities,500,50
14,Other contractual funding obligations,50,20
15,Other contingent funding obligations,1000,0
16,Total cash outflows,,1000
17,Secured lending,0,0
18,Inflows from fully performing exposures,400,200
19,Other cash inflows,100,100
EU-19a,Third-country difference,,0
EU-19b,Excess inflows from a related credit institution,,0
20,Total cash inflows,500,300
21,Liquidity buffer,,1000
22,Total net cash outflows,,700
23,Liquidity coverage ratio (%),,143
"""


def _stress(year: float) -> float:
    return 1.0 + 4.0 * np.exp(-((year - 2009.0) / 1.2) ** 2)          # fake crisis hump around 2009


def write_freddie(folder: Path, vintages=range(2000, 2009), loans_per_vintage: int = 700, seed: int = 0,
                  last_period: int = 201512) -> None:
    rng = np.random.default_rng(seed)
    folder.mkdir(parents=True, exist_ok=True)
    norig, nperf = 32, 32
    for v in vintages:
        n = loans_per_vintage
        ids = np.array([f"F{v}{i:05d}" for i in range(n)])
        fico = rng.normal(730, 50, n).clip(500, 840).round()
        fico[rng.random(n) < 0.01] = 9999
        ltv = rng.choice([60, 75, 80, 85, 90, 95], n)
        occ = rng.choice(["P", "P", "P", "I", "S"], n)
        purpose = rng.choice(["P", "C", "N"], n)
        fpd = v * 100 + rng.integers(2, 13, n)
        upb0 = rng.normal(180000, 40000, n).clip(50000).round(-3)
        rows = []
        for i in range(n):
            c = [""] * norig
            for k, val in (("credit_score", int(fico[i])), ("first_payment", fpd[i]), ("occupancy", occ[i]),
                           ("orig_upb", int(upb0[i])), ("orig_ltv", ltv[i]), ("orig_rate", 6.5), ("loan_id", ids[i]),
                           ("purpose", purpose[i]), ("orig_term", 360)):
                c[fm.ORIG_FIELDS[k] - 1] = str(val)
            rows.append("|".join(c))
        (folder / f"sample_orig_{v}.txt").write_text("\n".join(rows) + "\n")

        risk = np.exp(-(np.where(fico == 9999, 650, fico) - 730) / 60) * (1 + (ltv - 75) / 50) * (1 + 0.5 * (occ != "P"))
        dq = np.zeros(n, dtype=int)
        upb = upb0.copy()
        alive = np.ones(n, dtype=bool)
        default_month = np.full(n, -1)
        out = []
        months = pd.period_range(f"{v}-01", pd.Period(f"{last_period // 100}-{last_period % 100:02d}", "M"), freq="M")
        for t, per in enumerate(months):
            p = per.year * 100 + per.month
            started = (fpd <= p) & alive
            if not started.any():
                continue
            year = per.year + per.month / 12
            idx = np.flatnonzero(started)
            cur = dq[idx] == 0
            go = rng.random(len(idx)) < 0.0015 * risk[idx] * _stress(year)
            roll = rng.random(len(idx)) < 0.55
            new = np.where(cur, go.astype(int), np.where((dq[idx] > 0) & (default_month[idx] < 0) & ~roll, 0, dq[idx] + 1))
            dq[idx] = new
            first_def = (dq[idx] >= 3) & (default_month[idx] < 0)
            default_month[idx[first_def]] = t
            upb[idx] = np.where(dq[idx] == 0, upb[idx] * 0.998, upb[idx])
            liquidate = (default_month[idx] >= 0) & (t - default_month[idx] >= 15) & (rng.random(len(idx)) < 0.15)
            prepay = (default_month[idx] < 0) & (dq[idx] == 0) & (rng.random(len(idx)) < 0.012)
            for j, li in enumerate(idx):
                c = [""] * nperf
                c[fm.PERF_FIELDS["loan_id"] - 1] = ids[li]
                c[fm.PERF_FIELDS["period"] - 1] = str(p)
                c[fm.PERF_FIELDS["rate"] - 1] = "6.5"
                c[fm.PERF_FIELDS["eltv"] - 1] = str(int(ltv[li] * (1 + 0.15 * (_stress(year) - 1) / 4)))
                if liquidate[j]:
                    loss = -(0.25 + 0.06 * (_stress(year) - 1) + rng.normal(0, 0.05)) * upb[li]
                    c[fm.PERF_FIELDS["upb"] - 1], c[fm.PERF_FIELDS["dq"] - 1] = "0", "RA"
                    c[fm.PERF_FIELDS["zb_code"] - 1], c[fm.PERF_FIELDS["zb_date"] - 1] = "09", str(p)
                    c[fm.PERF_FIELDS["actual_loss"] - 1] = f"{loss:.2f}"
                    alive[li] = False
                elif prepay[j]:
                    c[fm.PERF_FIELDS["upb"] - 1], c[fm.PERF_FIELDS["dq"] - 1] = "0", "0"
                    c[fm.PERF_FIELDS["zb_code"] - 1], c[fm.PERF_FIELDS["zb_date"] - 1] = "01", str(p)
                    alive[li] = False
                else:
                    c[fm.PERF_FIELDS["upb"] - 1] = f"{upb[li]:.2f}"
                    c[fm.PERF_FIELDS["dq"] - 1] = str(min(dq[li], 99))
                out.append("|".join(c))
        (folder / f"sample_perf_{v}.txt").write_text("\n".join(out) + "\n")


def write_all(root: Path) -> Path:
    """Fake raw/ tree plus a config pointing at it; returns the config path."""
    raw = root / "raw"
    write_freddie(raw / "freddie")
    (raw / "market").mkdir(parents=True)
    dates = pd.bdate_range("2005-01-03", periods=4800)
    for name, seed in (("sp500.csv", 1), ("wig20.csv", 2)):
        r = simulate_returns(seed, n=len(dates) - 1, stress=(900, 1100, 2.6))
        close = 1000 * np.exp(np.concatenate([[0], np.cumsum(r)]))
        pd.DataFrame({"Date": dates.strftime("%Y-%m-%d"), "Close": close.round(4)}).to_csv(raw / "market" / name, index=False)
    (raw / "macro").mkdir()
    m = pd.date_range("1999-01-01", "2016-12-01", freq="MS")
    pd.DataFrame({"observation_date": m.strftime("%Y-%m-%d"),
                  "UNRATE": [4.5 + 0.8 * (_stress(d.year + d.month / 12) - 1) for d in m]}).to_csv(raw / "macro" / "UNRATE.csv", index=False)
    (raw / "alm").mkdir()
    (raw / "alm" / "liq1.csv").write_text(LIQ1)
    (raw / "alm" / "irrbb1.csv").write_text("scenario,delta_eve,delta_nii\nparallel up,-120,30\nparallel down,40,-20\ntier1,1000,\n")
    cfg = f"""freddie:
  folder: {raw / 'freddie'}
  first_quarter: 2000Q1
  last_quarter: 2014Q4
  max_term_quarters: 120
macro:
  unemployment: {raw / 'macro' / 'UNRATE.csv'}
windows:
  dev_end: TBD
  recession: TBD
  recovery: TBD
market:
  folder: {raw / 'market'}
  series:
    - {{name: "Fake index A", file: sp500.csv}}
    - {{name: "Fake index B", file: wig20.csv}}
  regimes:
    "fake stress": ["2008-06-16", "2009-03-20"]
alm:
  source: "fake bank (test)"
  liq1: {raw / 'alm' / 'liq1.csv'}
  irrbb1: {raw / 'alm' / 'irrbb1.csv'}
"""
    path = root / "config.yml"
    path.write_text(cfg)
    return path
