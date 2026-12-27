"""Market risk: simulated daily returns (GARCH(1,1) with Student-t shocks and a stress episode) and three one-day
99% VaR models to be validated: historical simulation, normal with EWMA volatility, filtered historical simulation."""
from __future__ import annotations

import numpy as np
from scipy.stats import norm

Z99 = float(norm.ppf(0.99))
GARCH_NU, GARCH_ALPHA, GARCH_BETA, GARCH_VAR = 5.0, 0.09, 0.89, 1.0e-4     # truth of the simulated returns


def simulate_returns(seed: int = 0, n: int = 3000, stress: tuple[int, int, float] = (2100, 2160, 2.6)) -> np.ndarray:
    """Daily returns with volatility clustering and fat tails. Between stress[0] and stress[1] the shock volatility is
    multiplied by stress[2] (a volatility regime the models have not seen in their estimation windows)."""
    rng = np.random.default_rng(seed)
    nu, alpha, beta, var_long = GARCH_NU, GARCH_ALPHA, GARCH_BETA, GARCH_VAR
    omega = var_long * (1 - alpha - beta)
    shocks = rng.standard_t(nu, n) / np.sqrt(nu / (nu - 2.0))
    r = np.zeros(n)
    var = var_long
    for t in range(n):
        mult = stress[2] if stress[0] <= t < stress[1] else 1.0
        r[t] = np.sqrt(var) * mult * shocks[t]
        var = omega + alpha * (r[t] / mult) ** 2 + beta * var
    return r


def ewma_vol(r: np.ndarray, lam: float = 0.94, init: int = 60) -> np.ndarray:
    """sigma[t] = EWMA volatility forecast for day t using returns up to t-1."""
    n = len(r)
    var = np.empty(n)
    v = float(np.var(r[:init])) if n > init else float(np.var(r))
    for t in range(n):
        var[t] = v
        v = lam * v + (1 - lam) * r[t] ** 2
    return np.sqrt(var)


def var_historical(r: np.ndarray, window: int = 250, level: float = 0.99) -> np.ndarray:
    """VaR[t] (a positive number) = empirical loss quantile of the previous `window` returns; NaN before the window fills."""
    out = np.full(len(r), np.nan)
    for t in range(window, len(r)):
        out[t] = -np.quantile(r[t - window:t], 1 - level)
    return out


def var_normal_ewma(r: np.ndarray, level: float = 0.99, lam: float = 0.94) -> np.ndarray:
    return norm.ppf(level) * ewma_vol(r, lam)


def var_fhs(r: np.ndarray, window: int = 500, level: float = 0.99, lam: float = 0.94) -> np.ndarray:
    """Filtered historical simulation: quantile of EWMA-standardised returns of the last `window` days, rescaled by
    today's volatility forecast."""
    sig = ewma_vol(r, lam)
    z = r / sig
    out = np.full(len(r), np.nan)
    for t in range(window, len(r)):
        out[t] = -np.quantile(z[t - window:t], 1 - level) * sig[t]
    return out


def exceptions(r: np.ndarray, var: np.ndarray, start: int) -> np.ndarray:
    """1 when the loss on day t exceeds the VaR forecast for day t, from index `start` on."""
    return (-(r[start:]) > var[start:]).astype(int)


# ----------------------------------------------------------------------------- expected shortfall forecasts
def es_historical(r: np.ndarray, window: int = 250, level: float = 0.975) -> np.ndarray:
    """ES[t] = mean loss beyond the empirical VaR of the previous `window` returns."""
    out = np.full(len(r), np.nan)
    for t in range(window, len(r)):
        loss = -r[t - window:t]
        v = np.quantile(loss, level)
        out[t] = loss[loss >= v].mean()
    return out


def es_normal_ewma(r: np.ndarray, level: float = 0.975, lam: float = 0.94) -> np.ndarray:
    return ewma_vol(r, lam) * norm.pdf(norm.ppf(level)) / (1.0 - level)


def es_fhs(r: np.ndarray, window: int = 500, level: float = 0.975, lam: float = 0.94) -> np.ndarray:
    sig = ewma_vol(r, lam)
    z = -r / sig
    out = np.full(len(r), np.nan)
    for t in range(window, len(r)):
        zz = z[t - window:t]
        v = np.quantile(zz, level)
        out[t] = zz[zz >= v].mean() * sig[t]
    return out


MODELS = {   # name -> (VaR function, ES function); one place to add a model
    "historical simulation (250d)": (var_historical, es_historical),
    "normal + EWMA volatility": (var_normal_ewma, es_normal_ewma),
    "filtered historical simulation": (var_fhs, es_fhs),
}
