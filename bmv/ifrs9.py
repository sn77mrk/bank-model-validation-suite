"""IFRS 9 expected credit loss on the synthetic lease book: PD term structure, staging, LGD, EAD, scenarios.

Components (each is validated separately in validation.py):
  * PD: quarterly TTC migration matrix estimated by counting transitions in the development window, made
    point-in-time with a credit-cycle value nowcast from the latest observed default rate (Vasicek one-factor link).
    Two PD variants are kept: `ttc` (matrix as estimated) and `pit` (nowcast, decaying to 0 with phi per quarter).
  * Staging: stage 3 = default; stage 2 = significant increase in credit risk (lifetime PD at least `sicr_ratio` times
    the lifetime PD at origination AND at least `sicr_abs` higher) or a 30-days-past-due backstop; stage 1 otherwise.
  * LGD: segment mean of realised LGD (completed workouts only) and a downturn-aware challenger.
  * EAD: scheduled principal of an annuity.
  * ECL: sum over quarters of marginal PD x LGD x EAD x discount factor; 12 months for stage 1, lifetime for stage 2,
    probability-weighted over base / downside / upside credit-cycle paths.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .migrations import K, conditional_matrix, estimate_matrix, lifetime_pd_table, path_products
from .synth import DEV_END, WORKOUT_QUARTERS, balance  # noqa: F401

MAX_TERM = 20                        # default lifetime horizon in quarters (synthetic leases: 3-5 years)
SCENARIOS = {"base": (0.0, 0.60), "downside": (-1.0, 0.25), "upside": (0.5, 0.15)}   # (shift in z, weight)


@dataclass
class Model:
    P: np.ndarray
    rho: float = 0.12                    # assumed (not estimated) asset correlation of the model
    phi: float = 0.7                     # persistence of the credit cycle after the nowcast
    sicr_ratio: float = 2.0
    sicr_abs: float = 0.01
    lgd_mean: dict = field(default_factory=dict)
    lgd_slope: float = 0.0               # challenger: extra LGD per unit of negative z
    lgd_downturn: bool = False
    lt_table: np.ndarray | None = None
    max_term: int = MAX_TERM             # lifetime horizon in quarters (longer for mortgages)

    # ------------------------------------------------------------------ fitting
    @classmethod
    def fit(cls, obs: pd.DataFrame, defaults: pd.DataFrame, dev_end: int = DEV_END, **kw) -> "Model":
        dev = obs[obs.q <= dev_end]
        _, P = estimate_matrix(dev.grade.to_numpy(), dev.next_grade.to_numpy())
        m = cls(P=P, **kw)
        m.lt_table = lifetime_pd_table(P, m.max_term)
        done = defaults[defaults.resolved_q <= dev_end]                   # only workouts that have finished
        m.lgd_mean = done.groupby("seg").lgd.mean().to_dict()
        x = np.maximum(0.0, -done.z.to_numpy())                          # NOTE: the model uses the true z of the quarter
        seg_mean = done.seg.map(m.lgd_mean).to_numpy()                   # of default only as a regressor, as a macro proxy
        denom = float(np.sum(x * x))
        m.lgd_slope = float(np.sum(x * (done.lgd.to_numpy() - seg_mean)) / denom) if denom > 0 else 0.0
        return m

    # ------------------------------------------------------------------ PD
    def nowcast_z(self, grades: np.ndarray, defaulted: np.ndarray) -> float:
        """Credit-cycle value that reproduces the latest observed quarterly default rate (Vasicek link)."""
        obs_rate = float(np.mean(defaulted))
        g = np.asarray(grades, dtype=int)
        w = np.bincount(g, minlength=K)[:K] / len(g)

        def model_rate(z):
            return float(w @ conditional_matrix(self.P, z, self.rho)[:K, K]) - obs_rate

        lo, hi = -5.0, 5.0
        if model_rate(lo) < 0:
            return lo
        if model_rate(hi) > 0:
            return hi
        return float(brentq(model_rate, lo, hi))

    def z_path(self, z_now: float, horizon: int, shift: float = 0.0) -> np.ndarray:
        """Forecast of the cycle for the next `horizon` quarters: decays to 0 from the nowcast (plus a scenario shift)."""
        h = np.arange(1, horizon + 1)
        return z_now * self.phi ** h + shift

    def pd_12m(self, grades: np.ndarray, z_now: float | None, variant: str) -> np.ndarray:
        """12-month PD by grade for each loan. `ttc`: Q = P^4 with the estimated matrix, `pit`: forward-looking path."""
        if variant == "ttc":
            Q = np.linalg.matrix_power(self.P, 4)
        else:
            Q = path_products(self.P, self.z_path(z_now, 4), self.rho)[4]
        return Q[np.asarray(grades, dtype=int), K]

    # ------------------------------------------------------------------ staging
    def lifetime_pd_now(self, grades, remaining, z_now):
        Q = path_products(self.P, self.z_path(z_now, self.max_term), self.rho)
        return Q[np.clip(np.asarray(remaining, dtype=int), 0, self.max_term), np.asarray(grades, dtype=int), K]

    def stage(self, snap: pd.DataFrame, z_now: float) -> np.ndarray:
        rem = (snap.term - (snap.q - snap.orig_q)).to_numpy()
        pd_now = self.lifetime_pd_now(snap.grade.to_numpy(), rem, z_now)
        pd_orig = self.lt_table[np.minimum(snap.term.to_numpy(), self.max_term), snap.orig_grade.to_numpy()]
        sicr = (pd_now >= self.sicr_ratio * pd_orig) & (pd_now - pd_orig >= self.sicr_abs)
        st = np.where(sicr | snap.dpd30.to_numpy(), 2, 1)
        return st

    # ------------------------------------------------------------------ LGD
    def lgd(self, seg: pd.Series, z_scn: float) -> np.ndarray:
        base = seg.map(self.lgd_mean).to_numpy()
        if self.lgd_downturn:
            base = base + self.lgd_slope * max(0.0, -z_scn)
        return np.clip(base, 0.0, 1.0)

    # ------------------------------------------------------------------ ECL
    def ecl(self, snap: pd.DataFrame, stages: np.ndarray, z_now: float, scenarios=SCENARIOS) -> np.ndarray:
        """Probability-weighted ECL per loan (performing loans only; stage 3 is outside this function)."""
        chunk = 20000                                               # bounds memory for long-dated books
        if len(snap) > chunk:
            return np.concatenate([self.ecl(snap.iloc[i:i + chunk], stages[i:i + chunk], z_now, scenarios)
                                   for i in range(0, len(snap), chunk)])
        n = len(snap)
        k_age = (snap.q - snap.orig_q).to_numpy()
        rem = (snap.term.to_numpy() - k_age).astype(int)
        horizon = np.where(stages == 1, np.minimum(4, rem), rem)
        grade = snap.grade.to_numpy().astype(int)
        rate_q = snap.rate.to_numpy() / 4.0
        steps = np.arange(1, self.max_term + 1)[None, :]
        # the rest of an annuity is an annuity on the current balance over the remaining term
        ead = balance(snap.balance.to_numpy()[:, None], rate_q[:, None], np.maximum(rem, 1)[:, None], steps - 1)
        df = (1.0 + rate_q[:, None]) ** (-steps)
        mask = steps <= horizon[:, None]
        total = np.zeros(n)
        for name, (shift, weight) in scenarios.items():
            Q = path_products(self.P, self.z_path(z_now, self.max_term, shift), self.rho)
            marg = np.diff(Q[:, :, K], axis=0)                      # (max_term, K+1): marginal default in step h by start grade
            m = marg[:, grade].T                                     # (n, max_term)
            lgd = self.lgd(snap.seg, z_now * self.phi + shift)
            total += weight * np.sum(m * ead * df * mask, axis=1) * lgd
        return total
