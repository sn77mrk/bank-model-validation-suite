"""Freddie Mac Single-Family Loan-Level Dataset (sample files) -> `Book` (loan x quarter panel).

Layout source: Freddie Mac "Single-Family Loan-Level Dataset General User Guide", July 2026 edition
(general_user_guide_july_2026.pdf, release 48, field order as listed in its glossary). The parser also accepts the
earlier 32-field origination / 32-field performance layout: the fields this project uses keep the same positions in
both, only trailing fields differ. Any other field count stops the run (layout mismatch). Re-check the positions
against the guide you downloaded and record its version in data/README.md.

Definitions (fixed before looking at any validation window; see README "Definitions"):
  * Default event in a month: delinquency status >= 3 (90+ days past due), "RA" (REO acquisition), or a
    credit-event zero-balance code 02 / 03 / 09 / 15. The first event is absorbing.
  * Grade 0..6 = min(6, FICO points + LTV points + delinquency points), using the origination credit score, the
    estimated current LTV (ELTV, falling back to the original LTV) and the delinquency status at quarter end.
  * Segment from occupancy and purpose: investor (occupancy I or S), purchase (owner-occupied, purpose P),
    refinance (owner-occupied, purpose C / N / R).
  * LGD on completed workouts only: credit-event zero balance (02 / 03 / 09 / 15) -> Actual Loss / EAD, capped to
    [0, 1] (the sign convention of Actual Loss is detected per file, see loss_sign);
    a defaulted loan that later pays off (zero balance 01) -> 0 (cure); anything still open -> censored (NaN).
  * Monthly -> quarterly: the state of a quarter is the last monthly record in it; a quarter's outcome is a default
    if any month in it has a default event.
"""
from __future__ import annotations

import glob
import os
import re
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..book import Book, Windows
from ..migrations import K

# 1-based positions from the guide (identical in the 31/32-field origination and 32/35-field performance layouts)
ORIG_FIELDS = {"credit_score": 1, "first_payment": 2, "occupancy": 8, "orig_upb": 11, "orig_ltv": 12,
               "orig_rate": 13, "loan_id": 20, "purpose": 21, "orig_term": 22}
PERF_FIELDS = {"loan_id": 1, "period": 2, "upb": 3, "dq": 4, "loan_age": 5, "zb_code": 9, "zb_date": 10,
               "rate": 11, "actual_loss": 22, "eltv": 26, "zb_upb": 27}
ORIG_FIELD_COUNTS = {31, 32}
PERF_FIELD_COUNTS = {32, 35}
CREDIT_EVENT_ZB = {2, 3, 9, 15}

FICO_BANDS = [(780, 0), (740, 1), (700, 2), (660, 3), (620, 4)]          # >= threshold -> points; below 620 -> 5
FICO_MISSING_POINTS = 4                                                  # 9999 / blank treated as weak, not best
LTV_BANDS = [(80, 0), (95, 1), (105, 2)]                                 # <= threshold -> points; above 105 -> 3
DQ_POINTS = {0: 0, 1: 2, 2: 3}                                           # 30 dpd +2, 60 dpd +3 (90+ is default)
SEGMENTS = ["purchase", "refinance", "investor"]


class LayoutError(ValueError):
    pass


def _field_count(path: str) -> int:
    with open(path, encoding="latin-1") as f:
        first = f.readline().rstrip("\r\n")
    if not first:
        raise LayoutError(f"{path} is empty")
    return first.count("|") + 1


def _read(path: str, fields: dict, counts: set, kind: str) -> pd.DataFrame:
    n = _field_count(path)
    if n not in counts:
        raise LayoutError(f"{os.path.basename(path)}: {n} fields per row, expected one of {sorted(counts)} for the "
                          f"{kind} file. The layout changed: check the user guide and update ORIG/PERF_FIELDS.")
    cols = sorted(fields, key=fields.get)
    df = pd.read_csv(path, sep="|", header=None, usecols=[fields[c] - 1 for c in cols], dtype=str,
                     keep_default_na=False, encoding="latin-1")
    df.columns = cols
    return df


def _num(s: pd.Series, missing=()) -> pd.Series:
    out = pd.to_numeric(s.str.strip().replace("", np.nan), errors="coerce")
    if missing:
        out = out.mask(out.isin(missing))
    return out


def read_origination(path: str) -> pd.DataFrame:
    raw = _read(path, ORIG_FIELDS, ORIG_FIELD_COUNTS, "origination")
    df = pd.DataFrame({
        "loan_id": raw.loan_id.str.strip(),
        "credit_score": _num(raw.credit_score, missing=(9999,)),
        "first_payment": _num(raw.first_payment).astype("Int64"),
        "occupancy": raw.occupancy.str.strip(),
        "orig_upb": _num(raw.orig_upb),
        "orig_ltv": _num(raw.orig_ltv, missing=(999,)),
        "orig_rate": _num(raw.orig_rate),
        "purpose": raw.purpose.str.strip(),
        "orig_term": _num(raw.orig_term).astype("Int64"),
    })
    _check_period(df.first_payment, path, "first payment date")
    bad = ~df.occupancy.isin(["P", "I", "S", "9"]) | ~df.purpose.isin(["P", "C", "N", "R", "9"])
    if bad.mean() > 0.01:
        raise LayoutError(f"{path}: {bad.mean():.1%} of rows have unknown occupancy / purpose codes; layout mismatch?")
    if df.loan_id.duplicated().any():
        raise LayoutError(f"{path}: duplicate loan identifiers")
    return df


def read_performance(path: str) -> pd.DataFrame:
    raw = _read(path, PERF_FIELDS, PERF_FIELD_COUNTS, "performance")
    dq = raw.dq.str.strip()
    dq_num = pd.to_numeric(dq, errors="coerce")
    unknown = dq_num.isna() & ~dq.isin(["RA", "XX", ""])
    if unknown.mean() > 0.001:
        raise LayoutError(f"{path}: unexpected delinquency status values {sorted(dq[unknown].unique())[:5]}")
    df = pd.DataFrame({
        "loan_id": raw.loan_id.str.strip(),
        "period": _num(raw.period).astype("Int64"),
        "upb": _num(raw.upb),
        "dq": dq_num.astype("Int64"),                    # NaN for RA / XX / blank
        "reo": dq.eq("RA"),
        "zb_code": _num(raw.zb_code).astype("Int64"),
        "zb_date": _num(raw.zb_date).astype("Int64"),
        "rate": _num(raw.rate),
        "actual_loss": _num(raw.actual_loss),
        "eltv": _num(raw.eltv, missing=(999,)),
        "zb_upb": _num(raw.zb_upb),
    })
    _check_period(df.period, path, "monthly reporting period")
    return df


def _check_period(s: pd.Series, path: str, what: str) -> None:
    v = s.dropna().astype(int)
    ok = v.between(199001, 210012) & (v % 100).between(1, 12)
    if len(v) == 0 or ok.mean() < 0.999:
        raise LayoutError(f"{path}: {what} is not YYYYMM; layout mismatch?")


# ----------------------------------------------------------------------------- definitions
def fico_points(score: pd.Series) -> np.ndarray:
    s = score.to_numpy(dtype=float)
    pts = np.full(len(s), 5)
    for thr, p in reversed(FICO_BANDS):
        pts = np.where(s >= thr, p, pts)
    return np.where(np.isnan(s), FICO_MISSING_POINTS, pts)


def ltv_points(ltv: np.ndarray) -> np.ndarray:
    x = np.asarray(ltv, dtype=float)
    pts = np.full(len(x), 3)
    for thr, p in reversed(LTV_BANDS):
        pts = np.where(x <= thr, p, pts)
    return np.where(np.isnan(x), 1, pts)                 # unknown LTV: middle band


def grade(fico_pts: np.ndarray, ltv: np.ndarray, dq: np.ndarray) -> np.ndarray:
    dq = np.nan_to_num(np.asarray(dq, dtype=float), nan=0.0)
    dq_pts = np.select([dq >= 2, dq >= 1], [DQ_POINTS[2], DQ_POINTS[1]], DQ_POINTS[0])
    return np.minimum(K - 1, fico_pts + ltv_points(ltv) + dq_pts).astype(int)


def segment(occupancy: pd.Series, purpose: pd.Series) -> pd.Series:
    return pd.Series(np.where(occupancy.isin(["I", "S"]), "investor",
                              np.where(purpose.eq("P"), "purchase", "refinance")), index=occupancy.index)


def default_event(perf: pd.DataFrame) -> pd.Series:
    return (perf.dq.fillna(0) >= 3) | perf.reo | perf.zb_code.isin(CREDIT_EVENT_ZB).fillna(False).astype(bool)


def quarter_index(yyyymm, first: str) -> np.ndarray:
    """Quarter index relative to `first` ('2000Q1')."""
    y0, q0 = int(first[:4]), int(first[-1])
    v = np.asarray(yyyymm, dtype=float)
    return ((v // 100 - y0) * 4 + ((v % 100) - 1) // 3 - (q0 - 1)).astype(int)


def quarter_labels(first: str, n_q: int) -> list[str]:
    y0, q0 = int(first[:4]), int(first[-1]) - 1
    return [f"{y0 + (q0 + i) // 4}Q{(q0 + i) % 4 + 1}" for i in range(n_q)]


# ----------------------------------------------------------------------------- panel
@dataclass
class Panel:
    obs: pd.DataFrame
    loans: pd.DataFrame
    defaults: pd.DataFrame


def build_panel(orig: pd.DataFrame, perf: pd.DataFrame, first: str, n_q: int) -> Panel:
    """One vintage (or several) of origination + performance records -> loan x quarter panel."""
    o = orig.set_index("loan_id")
    perf = perf[perf.loan_id.isin(o.index)].copy()
    perf["qi"] = quarter_index(perf.period, first)
    perf["event"] = default_event(perf)
    perf = perf.sort_values(["loan_id", "period"])
    fpts = pd.Series(fico_points(o.credit_score), index=o.index)

    # first default event per loan (absorbing)
    ev = perf[perf.event].groupby("loan_id").agg(def_q=("qi", "min"))
    perf = perf.merge(ev, left_on="loan_id", right_index=True, how="left")
    # quarter-end state = last monthly record of each quarter before the default quarter; a zero-balance month is an
    # exit, not a state, so it is dropped first
    pre = perf[(perf.def_q.isna() | (perf.qi < perf.def_q)) & perf.zb_code.isna()]
    state = pre.groupby(["loan_id", "qi"]).tail(1)[["loan_id", "qi", "upb", "dq", "eltv", "rate"]].copy()
    state["grade"] = grade(fpts.reindex(state.loan_id).to_numpy(),
                           state.eltv.fillna(o.orig_ltv.reindex(state.loan_id).set_axis(state.index)).to_numpy(),
                           state.dq.to_numpy())

    # transitions q -> q+1: start state at end of q, outcome in q+1 (default, or the state at end of q+1)
    nxt = state[["loan_id", "qi", "grade"]].rename(columns={"grade": "next_grade"})
    nxt["qi"] -= 1
    tr = state.merge(nxt, on=["loan_id", "qi"], how="left")
    tr["q"] = tr.qi + 1
    defq = ev.def_q.reindex(tr.loan_id).to_numpy()
    tr.loc[defq == tr.q.to_numpy(), "next_grade"] = K
    tr = tr[tr.next_grade.notna() & tr.q.between(0, n_q - 1)]   # censored (prepaid, end of data) quarters dropped

    seg = segment(o.occupancy, o.purpose)
    orig_q = pd.Series(quarter_index(o.first_payment.astype(float), first) - 1, index=o.index)
    term_q = np.ceil(o.orig_term.astype(float) / 3).astype(int)
    loans = pd.DataFrame({"loan_id": o.index, "orig_q": orig_q.to_numpy(), "term": term_q.to_numpy(),
                          "b0": o.orig_upb.to_numpy(), "rate": o.orig_rate.to_numpy() / 100, "seg": seg.to_numpy(),
                          "orig_grade": grade(fpts.to_numpy(), o.orig_ltv.to_numpy(), np.zeros(len(o)))})
    lk = loans.set_index("loan_id")
    obs = pd.DataFrame({"loan_id": tr.loan_id.to_numpy(), "q": tr.q.to_numpy().astype(int),
                        "grade": tr.grade.to_numpy().astype(int), "next_grade": tr.next_grade.to_numpy().astype(int),
                        "balance": tr.upb.to_numpy(), "orig_q": lk.orig_q.reindex(tr.loan_id).to_numpy(),
                        "term": lk.term.reindex(tr.loan_id).to_numpy(), "rate": tr.rate.to_numpy() / 100,
                        "seg": lk.seg.reindex(tr.loan_id).to_numpy(), "dpd30": (tr.dq.fillna(0) >= 1).to_numpy()})

    # defaults with EAD = balance at the start of the default quarter and LGD from completed workouts
    d = obs[obs.next_grade == K][["loan_id", "q", "balance", "seg", "grade"]].rename(columns={"balance": "ead"})
    zb = perf[perf.zb_code.notna()].groupby("loan_id").tail(1).set_index("loan_id")
    code = zb.zb_code.reindex(d.loan_id).to_numpy(dtype=float)
    loss = zb.actual_loss.reindex(d.loan_id).to_numpy(dtype=float)
    zb_q = zb.qi.reindex(d.loan_id).to_numpy(dtype=float)
    ead = d.ead.to_numpy(dtype=float)
    credit = np.isin(code, list(CREDIT_EVENT_ZB)) & ~np.isnan(loss) & (ead > 0)
    cure = code == 1
    lgd = np.full(len(d), np.nan)
    lgd[credit] = np.clip(loss_sign(perf) * loss[credit] / ead[credit], 0.0, 1.0)
    lgd[cure] = 0.0
    d["lgd"] = lgd
    d["resolved_q"] = np.where(credit | cure, zb_q, np.inf)
    d["z"] = np.nan
    return Panel(obs=obs.reset_index(drop=True), loans=loans, defaults=d.reset_index(drop=True))


def loss_sign(perf: pd.DataFrame) -> float:
    """Sign that turns the Actual Loss field into a positive loss amount. Recent releases report a loss as a positive
    number (Actual Loss = removal UPB + delinquent interest + expenses + recoveries, recoveries negative); older ones
    reported it as negative. Decided per file from the median over credit-event liquidations, where losses dominate."""
    v = perf.loc[perf.zb_code.isin(CREDIT_EVENT_ZB).fillna(False).astype(bool), "actual_loss"].dropna()
    v = v[v != 0]
    return 1.0 if len(v) == 0 or float(v.median()) > 0 else -1.0


def find_files(folder: str) -> list[tuple[str, str]]:
    """Pairs of (origination, performance) sample files, by vintage. Accepts sample_perf_ and sample_svcg_ names."""
    out = []
    for orig in sorted(glob.glob(os.path.join(folder, "sample_orig_*.txt"))):
        year = re.search(r"sample_orig_(\d{4})", orig).group(1)
        perf = [p for p in (os.path.join(folder, f"sample_perf_{year}.txt"), os.path.join(folder, f"sample_svcg_{year}.txt"))
                if os.path.exists(p)]
        if not perf:
            raise FileNotFoundError(f"no performance file for vintage {year} in {folder}")
        out.append((orig, perf[0]))
    if not out:
        raise FileNotFoundError(f"no sample_orig_YYYY.txt files in {folder}; see data/README.md")
    return out


def macro_z(path: str | None, first: str, n_q: int, dev_end: int) -> tuple[np.ndarray, str]:
    """Credit-cycle proxy from FRED UNRATE (monthly CSV with DATE/observation_date and UNRATE columns): quarterly mean,
    standardised with the development-window mean and sd only (no look-ahead), sign flipped so that negative z is a
    recession, as in the synthetic book."""
    if not path or not os.path.exists(path):
        warnings.warn("No macro series found: the LGD challenger has no downturn regressor (z = 0).", stacklevel=2)
        return np.zeros(n_q), "no macro series (z = 0)"
    m = pd.read_csv(path)
    date_col = [c for c in m.columns if c.lower() in ("date", "observation_date")][0]
    val_col = [c for c in m.columns if c != date_col][0]
    d = pd.to_datetime(m[date_col])
    qi = quarter_index(d.dt.year * 100 + d.dt.month, first)
    s = pd.Series(pd.to_numeric(m[val_col], errors="coerce").to_numpy()).groupby(qi).mean().reindex(range(n_q))
    if s.isna().any():
        raise ValueError(f"{path} does not cover every quarter of the panel")
    dev = s.iloc[:dev_end + 1]
    z = -(s - dev.mean()) / dev.std(ddof=1)
    return z.to_numpy(), f"{val_col} (FRED), quarterly mean, standardised on the development window, sign flipped"


def load_book(folder: str, first: str, last: str, windows: Windows, macro_path: str | None = None,
              vintages: list[int] | None = None, validate: bool = True) -> Book:
    y0, q0, y1, q1 = int(first[:4]), int(first[-1]), int(last[:4]), int(last[-1])
    n_q = (y1 - y0) * 4 + (q1 - q0) + 1
    parts = []
    for orig_path, perf_path in find_files(folder):
        year = int(re.search(r"(\d{4})", os.path.basename(orig_path)).group(1))
        if vintages and year not in vintages:
            continue
        parts.append(build_panel(read_origination(orig_path), read_performance(perf_path), first, n_q))
    obs = pd.concat([p.obs for p in parts], ignore_index=True)
    loans = pd.concat([p.loans for p in parts], ignore_index=True)
    defaults = pd.concat([p.defaults for p in parts], ignore_index=True)
    z, name = macro_z(macro_path, first, n_q, windows.dev_end)
    defaults["z"] = z[defaults.q.to_numpy()]
    book = Book(obs=obs, loans=loans, defaults=defaults, z=z, n_q=n_q, windows=windows,
                labels=quarter_labels(first, n_q), source="Freddie Mac Single-Family Loan-Level Dataset (sample)",
                cycle_name=f"macro proxy: {name}")
    if validate:
        book.validate()
    return book


def default_rate_series(book: Book) -> pd.DataFrame:
    """Quarterly default rate of the panel: the series used to choose the development / stress / recovery windows."""
    t = book.obs.groupby("q").agg(loans=("loan_id", "size"), defaults=("next_grade", lambda x: int((x == K).sum())))
    t["rate_%"] = 100 * t.defaults / t.loans
    t.insert(0, "quarter", [book.label(q) for q in t.index])
    return t.reset_index()


def suggest_windows(rates: pd.DataFrame, n_q: int, min_share: float = 0.2) -> dict:
    """A starting point for the window choice from the observed default-rate series (to be confirmed by eye and
    written into data/config.yml). The rate is smoothed over 4 quarters and quarters with fewer than `min_share` of the
    largest loan count are ignored (noisy). Stress starts the quarter the smoothed rate enters the contiguous run above
    a quarter of the way from the baseline to the peak; recovery starts when it falls back below half way."""
    t = rates.set_index("q").reindex(range(n_q))
    ok = t.loans >= min_share * t.loans.max()
    r = (t.defaults.rolling(4, min_periods=4).sum() / t.loans.rolling(4, min_periods=4).sum() * 100).where(ok)
    peak_q = int(r.idxmax())
    pre = r.loc[:peak_q].dropna()
    base = float(pre.iloc[: max(4, len(pre) // 3)].median())
    peak = float(r.max())
    hi = r >= base + 0.25 * (peak - base)
    recession = peak_q
    while recession - 1 in hi.index and bool(hi.get(recession - 1, False)):
        recession -= 1
    recession = max(recession - 3, 0)          # smoothed series lags: the 4-quarter sum ending at q covers q-3..q
    down = r[(r.index > peak_q) & (r <= base + 0.5 * (peak - base))].index
    recovery = int(down.min()) if len(down) else min(peak_q + 4, n_q - 4)
    return {"dev_end": recession - 1, "recession": recession, "recovery": min(recovery, n_q - 4),
            "baseline_rate_%": base, "peak_rate_%": peak, "peak_q": peak_q}
