"""Daily index closes (Stooq, Yahoo Finance or FRED CSV exports) -> log returns with explicit holiday handling.

Accepted layouts (detected from the header):
  * Stooq:  Date,Open,High,Low,Close,Volume        (Polish headers Data,...,Zamkniecie,... also accepted)
  * Yahoo:  Date,Open,High,Low,Close,Adj Close,Volume
  * FRED:   observation_date,SP500                 (holidays are rows with an empty value or ".")
Non-trading days are never filled: a return is always between two consecutive published closes, and every dropped
row is counted in the load report.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

DATE_COLS = ("date", "data", "observation_date")
CLOSE_COLS = ("close", "zamkniecie", "adj close")


@dataclass
class IndexSeries:
    name: str
    dates: np.ndarray
    close: np.ndarray
    r: np.ndarray                 # log returns, r[i] from close[i] to close[i+1]; dated by dates[i+1]
    report: dict


def load_index_csv(path: str, name: str) -> IndexSeries:
    df = pd.read_csv(path, dtype=str)
    cols = {c.strip().lower(): c for c in df.columns}
    date_col = next((cols[c] for c in DATE_COLS if c in cols), None)
    close_col = next((cols[c] for c in CLOSE_COLS if c in cols), None)
    if close_col is None and date_col is not None and len(df.columns) == 2:   # FRED: second column is the series
        close_col = [c for c in df.columns if c != date_col][0]
    if date_col is None or close_col is None:
        raise ValueError(f"{path}: cannot find date and close columns in {list(df.columns)}")
    dates = pd.to_datetime(df[date_col].str.strip(), errors="coerce")
    close = pd.to_numeric(df[close_col].str.strip().replace({".": None, "": None, "null": None}), errors="coerce")
    bad_date = int(dates.isna().sum())
    missing = int((dates.notna() & close.isna()).sum())        # FRED holiday rows / Yahoo "null" rows
    s = pd.Series(close.to_numpy(), index=dates).loc[lambda x: x.index.notna()].dropna()
    if s.index.duplicated().any():
        raise ValueError(f"{path}: duplicate dates {list(s.index[s.index.duplicated()][:3])}")
    if (s <= 0).any():
        raise ValueError(f"{path}: non-positive closes")
    unsorted = not s.index.is_monotonic_increasing
    s = s.sort_index()
    gaps = s.index.to_series().diff().dt.days.iloc[1:]
    r = np.diff(np.log(s.to_numpy()))
    report = {"file": path, "first": str(s.index[0].date()), "last": str(s.index[-1].date()), "closes": len(s),
              "returns": len(r), "rows_without_close_dropped": missing, "rows_with_bad_date_dropped": bad_date,
              "was_unsorted": unsorted, "max_gap_days": int(gaps.max()) if len(gaps) else 0,
              "gaps_over_5_days": int((gaps > 5).sum()), "largest_abs_return": float(np.max(np.abs(r))) if len(r) else 0.0}
    if report["largest_abs_return"] > 0.25:
        raise ValueError(f"{path}: a daily move above 25% ({report['largest_abs_return']:.1%}); check for a split or a bad row")
    return IndexSeries(name, s.index.to_numpy(), s.to_numpy(), r, report)


def regime_masks(dates: np.ndarray, regimes: dict) -> dict:
    """{name: [start, end]} with ISO dates -> {name: boolean mask over `dates`} (inclusive)."""
    d = pd.to_datetime(dates)
    return {k: np.asarray((d >= pd.Timestamp(a)) & (d <= pd.Timestamp(b))) for k, (a, b) in regimes.items()}
