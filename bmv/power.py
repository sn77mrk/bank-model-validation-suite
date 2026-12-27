"""How good are the validation tests themselves? False alarms and detection power of the suite's traffic lights.

A traffic light is a decision rule, so it makes two kinds of error: red on a model that is right, green on a model that
is wrong. Real data cannot show either rate, because nobody knows whether the real model is right. A simulator can:
draw many worlds, hand the suite a model with the *true* parameters (severity 0) or with a defect of known size, and
count the lights. The lights come from the same functions that write the validation report, not from a copy.

Credit worlds have a stationary credit cycle (AR(1), mean 0, variance 1) instead of the planted recession, so that
"the model is right" is true on average over the cycle and one window can still be a good or a bad year.
"""
from __future__ import annotations

import warnings
from collections.abc import Callable
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.stats import t as student

from . import market, validation
from . import stats as st
from .book import Book
from .ifrs9 import Model
from .migrations import K, base_matrix, conditional_matrix, lifetime_pd_table
from .synth import LGD_BASE, LGD_DOWNTURN_SLOPE, ORIG_GRADE_P, PRE_QUARTERS, RHO_TRUE, simulate_book

CYCLE_PHI = 0.6                                  # quarterly persistence of the simulated cycle
RHO_ASSUMED = 0.12                               # what the validator assumes; the simulated truth is RHO_TRUE = 0.15
CYCLES = {"no cycle": 0.0, "weak cycle": 0.05, "cycle": RHO_TRUE}       # asset correlation of the simulated world
PD_FACTORS = (1.0, 1.5, 2.0, 3.0)                # true quarterly PD / model quarterly PD
GRADE_NOISE = (0.0, 0.25, 0.50, 0.75)            # share of loans whose grade is replaced by a random one
LGD_GAPS = (0.0, 0.03, 0.06, 0.10)               # true LGD - model LGD
TAIL_CUTS = (0.0, 0.10, 0.20, 0.30)              # forecast = (1 - cut) x true value
YEARS = (1, 3, 5, 10, 20)                        # years of default history
HORIZONS = (250, 500, 1000, 2500)                # backtest length in days


# ----------------------------------------------------------------------------- credit
def stationary_cycle(seed: int, n: int, phi: float = CYCLE_PHI) -> np.ndarray:
    rng = np.random.default_rng(seed)
    z = np.empty(n)
    z[0] = rng.standard_normal()
    for i in range(1, n):
        z[i] = phi * z[i - 1] + np.sqrt(1.0 - phi ** 2) * rng.standard_normal()
    return z


def simulate_world(seed: int, rho: float, n_q: int = 24, orig_per_q: int = 300) -> Book:
    return simulate_book(seed, n_q=n_q, orig_per_q=orig_per_q, rho=rho,
                         z_path=stationary_cycle(seed + 500_000, PRE_QUARTERS + n_q))


def understated_matrix(factor: float) -> np.ndarray:
    """True quarterly matrix with every default probability divided by `factor` (the rest goes to 'grade unchanged')."""
    P = base_matrix()
    for i in range(K):
        cut = P[i, K] * (1.0 - 1.0 / factor)
        P[i, K] -= cut
        P[i, i] += cut
    return P


def true_model(rho: float, pd_factor: float = 1.0, lgd_gap: float = 0.0) -> Model:
    """The model with the simulator's own parameters, apart from the requested defect."""
    m = Model(P=understated_matrix(pd_factor), rho=rho, phi=CYCLE_PHI,
              lgd_mean={k: v - lgd_gap for k, v in LGD_BASE.items()}, lgd_slope=LGD_DOWNTURN_SLOPE)
    m.lt_table = lifetime_pd_table(m.P, m.max_term)
    return m


@lru_cache(maxsize=16)
def _cycle_pd_draws(pd_factor: float, rho: float, n_paths: int = 2000) -> np.ndarray:
    """(n_paths, K) 12-month PD by grade over random one-year cycle paths, for the model with this defect."""
    P = understated_matrix(pd_factor)
    out = np.empty((n_paths, K))
    for i in range(n_paths):
        Q = np.eye(K + 1)
        for z in stationary_cycle(900_000 + i, 4):
            Q = Q @ conditional_matrix(P, float(z), rho)
        out[i] = Q[:K, K]
    return out


def cycle_aware_rag(observed: float, grades: np.ndarray, pd_factor: float, rho: float = RHO_ASSUMED) -> str:
    """Challenger to the calibration light: where does the observed default rate fall in the distribution that the
    model itself implies for a random year of the cycle? Two-sided: green inside the central 95%, amber inside 99.8%.
    It uses the validator's assumed correlation, not the simulated truth."""
    w = np.bincount(np.asarray(grades, dtype=int), minlength=K)[:K] / len(grades)
    dist = np.sort(_cycle_pd_draws(pd_factor, rho) @ w)
    n = len(grades)
    dist = np.sort(np.random.default_rng(0).binomial(n, dist) / n)              # finite portfolio
    lo2, lo1, hi1, hi2 = np.quantile(dist, [0.001, 0.025, 0.975, 0.999])
    return "green" if lo1 <= observed <= hi1 else "amber" if lo2 <= observed <= hi2 else "red"


def _yearly_rates(P: np.ndarray, rho: float, n_series: int, years: int, seed: int) -> np.ndarray:
    """(n_series, years) default rates of consecutive years on one continuous cycle path; large portfolio with the
    grade mix of new loans every year."""
    out = np.empty((n_series, years))
    for i in range(n_series):
        z = stationary_cycle(seed + i, 4 * years)
        for y in range(years):
            Q = np.eye(K + 1)
            for v in z[4 * y:4 * y + 4]:
                Q = Q @ conditional_matrix(P, float(v), rho)
            out[i, y] = ORIG_GRADE_P @ Q[:K, K]
    return out


def pd_history(factor: float, n_series: int = 1000) -> list[dict]:
    """How many years of default history does it take to see a PD understated by `factor`? The average default rate over
    the first Y years is compared with the distribution of the same average under the model (central 95%, two-sided,
    with the validator's assumed correlation)."""
    years = max(YEARS)
    world = _yearly_rates(base_matrix(), RHO_TRUE, n_series, years, seed=2_000_000)
    model = _yearly_rates(understated_matrix(factor), RHO_ASSUMED, n_series, years, seed=3_000_000)
    rows = []
    for y in YEARS:
        lo, hi = np.quantile(model[:, :y].mean(axis=1), [0.025, 0.975])
        avg = world[:, :y].mean(axis=1)
        k = int(np.sum((avg < lo) | (avg > hi)))
        a, b = st.jeffreys_interval(k, n_series)
        rows.append({"factor": factor, "years": y, "n": n_series, "rejected": k / n_series, "lo": a, "hi": b})
    return rows


def _light(res: validation.Result, start: str, contains: str = "") -> str:
    hits = [r["rag"] for r in res.rows if r["test"].startswith(start) and contains in r["test"]]
    if len(hits) != 1:
        raise ValueError(f"expected one light for {start!r} / {contains!r}, found {len(hits)}")
    return hits[0]


def credit_rep(seed: int) -> list[dict]:
    """One simulated world per cycle strength. Severity 0 is the true model."""
    rows = []

    def add(world, test, defect, severity, rag, ratio=np.nan):
        rows.append({"area": "credit", "world": world, "test": test, "defect": defect, "severity": severity,
                     "days": 0, "seed": seed, "rag": rag, "ratio": ratio})

    for world, rho in CYCLES.items():
        book = simulate_world(seed, rho)
        q = book.windows.recovery
        window = "out-of-time recovery"           # one window per world: windows of the same world are not independent
        for f in PD_FACTORS:
            res = validation.Result()
            validation._pd_validation(book, true_model(rho, pd_factor=f), res, n_boot=2)       # the light ignores the CI
            overall = res.tables["pd_overall"]
            overall = overall[overall.window.str.startswith(window)].set_index("variant")
            for v in ("TTC", "PIT"):
                add(world, f"PD calibration {v}", "PD understated", f,
                    _light(res, f"12-month PD calibration ({v})", window), float(overall.ratio[v.lower()]))
            snap = validation._snapshot(book, q)
            _, ok = validation._window_outcome(book, snap, q)
            observed = float(overall.observed["ttc"])
            add(world, "PD calibration, cycle-aware (challenger)", "PD understated", f,
                cycle_aware_rag(observed, snap.grade.to_numpy()[ok], f))
        res = validation.Result()
        validation._stability(book, true_model(rho), res)
        add(world, "Rating distribution PSI", "none", 0.0, _light(res, "Population stability"))
        add(world, "Transition matrix chi-square", "none", 0.0, _light(res, "Transition matrix stability"))
        if world != "cycle":
            continue
        for share in GRADE_NOISE:
            rng = np.random.default_rng(seed)
            obs = book.obs.copy()
            idx = np.flatnonzero(((obs.q == q) & (rng.random(len(obs)) < share)).to_numpy())
            grade = obs.grade.to_numpy().copy()
            grade[idx] = rng.permutation(grade[idx])
            obs["grade"] = grade
            noisy = Book(obs=obs, loans=book.loans, defaults=book.defaults, z=book.z, n_q=book.n_q)
            res = validation.Result()
            validation._pd_validation(noisy, true_model(rho), res, n_boot=2)
            add(world, "Discrimination (Gini)", "grades scrambled", share, _light(res, "Discrimination", window))
        for gap in LGD_GAPS:
            res = validation.Result()
            with warnings.catch_warnings():       # a segment with a single development default has no standard error
                warnings.simplefilter("ignore", RuntimeWarning)
                validation._lgd(book, true_model(rho, lgd_gap=gap), res)
            add(world, "LGD gap (downturn model)", "LGD understated", gap, _light(res, "Downturn-aware challenger"))
    return rows


# ----------------------------------------------------------------------------- market risk
def garch_sigma(r: np.ndarray) -> np.ndarray:
    """True conditional volatility of `market.simulate_returns` without a stress episode."""
    a, b, v0 = market.GARCH_ALPHA, market.GARCH_BETA, market.GARCH_VAR
    var = np.empty(len(r))
    v = v0
    for i, x in enumerate(r):
        var[i] = v
        v = v0 * (1 - a - b) + a * x * x + b * v
    return np.sqrt(var)


def t_quantile(level: float, nu: float = market.GARCH_NU) -> float:
    return float(student.ppf(level, nu) * np.sqrt((nu - 2.0) / nu))


def t_es(level: float, nu: float = market.GARCH_NU) -> float:
    """Expected shortfall of a unit-variance Student-t variable."""
    x = student.ppf(level, nu)
    return float(student.pdf(x, nu) * (nu + x * x) / ((nu - 1.0) * (1.0 - level)) * np.sqrt((nu - 2.0) / nu))


def true_forecasts(sigma: np.ndarray, var_cut: float = 0.0, es_cut: float = 0.0) -> tuple[Callable, Callable]:
    """(VaR function, ES function) in the form of market.MODELS that know the true volatility and tail."""
    return (lambda r, level=0.99: (1.0 - var_cut) * t_quantile(level) * sigma,
            lambda r, level=0.975: (1.0 - es_cut) * t_es(level) * sigma)


def market_rep(seed: int, burn: int = 60) -> list[dict]:
    rows = []
    full = market.simulate_returns(700_000 + seed, n=burn + max(HORIZONS), stress=(0, 0, 1.0))
    sigma_full = garch_sigma(full)
    for days in HORIZONS:
        r, sigma = full[:burn + days], sigma_full[:burn + days]
        series = validation.MarketSeries("", r, {}, start=burn)
        for defect, both in (("VaR and ES too low", True), ("only ES too low", False)):
            for cut in TAIL_CUTS:
                res = validation.Result()
                validation._market([series], res, models={"m": true_forecasts(sigma, cut if both else 0.0, cut)})
                lights = {"VaR 99% conditional coverage": _light(res, "99% 1-day VaR"),
                          "ES 97.5% (Z2 + McNeil-Frey)": _light(res, "97.5% ES")}
                if days == 250:                   # the Basel table is defined for one 250-day year
                    zone = res.tables["var"].basel_zone_worst_250d.iloc[0]
                    lights["Basel traffic light"] = "amber" if zone == "yellow" else zone
                rows += [{"area": "market", "world": "GARCH-t", "test": k, "defect": defect, "severity": cut,
                          "days": days, "seed": seed, "rag": v} for k, v in lights.items()]
    return rows


# ----------------------------------------------------------------------------- summary
def summarise(rows: list[dict] | pd.DataFrame) -> pd.DataFrame:
    """Share of red and of red-or-amber lights with 95% Jeffreys intervals (Monte Carlo error only)."""
    out = []
    keys = ["area", "world", "test", "defect", "severity", "days"]
    for key, g in pd.DataFrame(rows).groupby(keys, sort=False):
        n, red, flag = len(g), int((g.rag == "red").sum()), int(g.rag.isin(["red", "amber"]).sum())
        rl, rh = st.jeffreys_interval(red, n)
        fl, fh = st.jeffreys_interval(flag, n)
        out.append({**dict(zip(keys, key)), "n": n, "red": red / n, "red_lo": rl, "red_hi": rh,
                    "flag": flag / n, "flag_lo": fl, "flag_hi": fh})
    return pd.DataFrame(out)
