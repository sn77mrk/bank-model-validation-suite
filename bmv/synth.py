"""Synthetic lease / loan book with a planted credit cycle. Everything is simulated; nothing here is a bank's data.

Truth that the validation has to discover: the development window (quarters 0-15) is benign, the out-of-time
window (16-23) contains a recession (z falls to about -2), and recoveries are lower in a downturn.
Each loan is an amortising lease: annuity schedule, segment (car / truck / equipment), rating grade that migrates
every quarter with the Belkin-Suchower-Forest matrix, default absorbing, loss given default drawn from a Beta
distribution whose mean depends on the segment and on the credit cycle at default.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .book import Book, Windows  # noqa: F401  (re-exported for backward compatibility)
from .migrations import K, base_matrix, conditional_matrix

SEGMENTS = ["car", "truck", "equipment"]
LGD_BASE = {"car": 0.35, "truck": 0.45, "equipment": 0.55}
LGD_DOWNTURN_SLOPE = 0.10          # extra mean LGD per unit of negative z at default
LGD_KAPPA = 6.0                    # Beta concentration
DPD30_BY_GRADE = np.array([0.002, 0.004, 0.010, 0.025, 0.060, 0.140, 0.300])
ORIG_GRADE_P = np.array([0.10, 0.20, 0.25, 0.22, 0.13, 0.07, 0.03])
RHO_TRUE = 0.15
WORKOUT_QUARTERS = 4               # a workout finishes 4 quarters after default
PRE_QUARTERS = 12
DEV_END = 15                       # last development quarter
RECESSION_Z = [-0.2, -1.8, -2.2, -1.6, -0.8, 0.0, 0.3, 0.4]   # quarters 16..23


def balance(b0, rate_q, term, k):
    """Outstanding principal at the start of payment k (k = 0 is the first quarter) of an annuity."""
    b0, rate_q, term, k = (np.asarray(x, dtype=float) for x in (b0, rate_q, term, k))
    pmt = b0 * rate_q / (1.0 - (1.0 + rate_q) ** (-term))
    kk = np.minimum(k, term)
    bal = b0 * (1.0 + rate_q) ** kk - pmt * ((1.0 + rate_q) ** kk - 1.0) / rate_q
    return np.where(k >= term, 0.0, np.maximum(bal, 0.0))


def cycle_path(seed: int, n_q: int = 24) -> np.ndarray:
    """z for tau = -PRE_QUARTERS .. n_q - 1."""
    rng = np.random.default_rng(seed + 1000)
    n = PRE_QUARTERS + n_q
    z = np.zeros(n)
    prev = 0.3
    for i in range(n):
        tau = i - PRE_QUARTERS
        if tau <= DEV_END:
            prev = 0.3 + 0.6 * (prev - 0.3) + 0.4 * rng.standard_normal()
            z[i] = float(np.clip(prev, -0.8, 1.2))
        else:
            j = tau - DEV_END - 1
            z[i] = RECESSION_Z[j] if j < len(RECESSION_Z) else 0.3
    return z


def simulate_book(seed: int = 0, n_q: int = 24, orig_per_q: int = 1200, rho: float = RHO_TRUE,
                  z_path: np.ndarray | None = None) -> Book:
    """`z_path` (PRE_QUARTERS + n_q values) replaces the planted cycle, e.g. with a stationary one (bmv/power.py)."""
    rng = np.random.default_rng(seed)
    P = base_matrix()
    z_all = cycle_path(seed, n_q) if z_path is None else np.asarray(z_path, dtype=float)
    if len(z_all) != PRE_QUARTERS + n_q:
        raise ValueError("z_path must have PRE_QUARTERS + n_q values")
    mats: dict[float, np.ndarray] = {}
    ids = np.zeros(0, dtype=np.int64)
    arr = {k: np.zeros(0) for k in ("orig", "term", "grade", "b0", "rate", "seg")}
    next_id = 0
    obs_rows, loan_rows, def_rows = [], [], []
    for i, tau in enumerate(range(-PRE_QUARTERS, n_q)):
        z = z_all[i]
        n_new = int(orig_per_q * (1.0 + 0.1 * np.clip(z, -2, 1)))
        new_ids = np.arange(next_id, next_id + n_new)
        next_id += n_new
        g0 = rng.choice(K, size=n_new, p=ORIG_GRADE_P)
        seg = rng.integers(0, 3, size=n_new)
        term = rng.integers(12, 21, size=n_new)
        b0 = np.exp(rng.normal(np.log(40000.0), 0.6, size=n_new))
        rate = 0.04 + 0.012 * g0 + rng.normal(0, 0.004, size=n_new)
        ids = np.concatenate([ids, new_ids])
        for key, val in (("orig", np.full(n_new, tau)), ("term", term), ("grade", g0), ("b0", b0),
                         ("rate", rate), ("seg", seg)):
            arr[key] = np.concatenate([arr[key], val])
        loan_rows.append(pd.DataFrame({"loan_id": new_ids, "orig_q": tau, "term": term, "b0": b0, "rate": rate,
                                       "seg": [SEGMENTS[s] for s in seg], "orig_grade": g0}))
        key = round(float(z), 6)
        if key not in mats:
            mats[key] = conditional_matrix(P, z, rho)
        cum = np.cumsum(mats[key][arr["grade"].astype(int)], axis=1)
        nxt = np.minimum((rng.random(len(ids))[:, None] > cum).sum(axis=1), K)
        k_age = tau - arr["orig"]
        bal = balance(arr["b0"], arr["rate"] / 4.0, arr["term"], k_age)
        if tau >= 0:
            dpd = rng.random(len(ids)) < DPD30_BY_GRADE[arr["grade"].astype(int)]
            obs_rows.append(pd.DataFrame({"loan_id": ids, "q": tau, "grade": arr["grade"].astype(int), "next_grade": nxt,
                                          "balance": bal, "orig_q": arr["orig"].astype(int), "term": arr["term"].astype(int),
                                          "rate": arr["rate"], "seg": [SEGMENTS[s] for s in arr["seg"].astype(int)],
                                          "dpd30": dpd}))
        dflt = nxt == K
        if dflt.any() and tau >= 0:
            segs = [SEGMENTS[s] for s in arr["seg"][dflt].astype(int)]
            mean = np.array([LGD_BASE[s] for s in segs]) + LGD_DOWNTURN_SLOPE * max(0.0, -z)
            mean = np.clip(mean, 0.05, 0.95)
            lgd = rng.beta(mean * LGD_KAPPA, (1.0 - mean) * LGD_KAPPA)
            def_rows.append(pd.DataFrame({"loan_id": ids[dflt], "q": tau, "ead": bal[dflt], "seg": segs,
                                          "z": z, "lgd": lgd, "grade": arr["grade"][dflt].astype(int),
                                          "resolved_q": tau + WORKOUT_QUARTERS}))
        alive = (~dflt) & (k_age + 1 < arr["term"])
        ids = ids[alive]
        new_grade = nxt[alive].astype(float)
        for key2 in arr:
            arr[key2] = arr[key2][alive]
        arr["grade"] = new_grade
    return Book(obs=pd.concat(obs_rows, ignore_index=True), loans=pd.concat(loan_rows, ignore_index=True),
                defaults=pd.concat(def_rows, ignore_index=True), z=z_all[PRE_QUARTERS:], n_q=n_q)
