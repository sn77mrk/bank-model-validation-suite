"""Statistical building blocks used by the validation: exact and correlation-aware calibration tests, intervals,
rank and stability measures, VaR backtests."""
from __future__ import annotations

import numpy as np
from scipy.stats import beta, binom, binomtest, chi2, norm


# ----------------------------------------------------------------------------- PD calibration
def jeffreys_interval(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Jeffreys (Beta(0.5, 0.5) prior) interval for a default rate."""
    a = (1.0 - level) / 2.0
    lo = 0.0 if k == 0 else float(beta.ppf(a, k + 0.5, n - k + 0.5))
    hi = 1.0 if k == n else float(beta.ppf(1.0 - a, k + 0.5, n - k + 0.5))
    return lo, hi


def binomial_pvalue(k: int, n: int, p: float) -> float:
    """Exact two-sided binomial test that the true default probability equals p (assumes independent defaults)."""
    return float(binomtest(int(k), int(n), float(min(max(p, 1e-12), 1 - 1e-12))).pvalue)


def vasicek_quantile(pd_: float, rho: float, q: float) -> float:
    """q-quantile of the portfolio default rate of a large homogeneous portfolio (one-factor Vasicek model):
    the default rate that a given PD is expected to stay below with probability q when defaults are correlated."""
    pd_ = float(np.clip(pd_, 1e-12, 1 - 1e-12))
    return float(norm.cdf((norm.ppf(pd_) + np.sqrt(rho) * norm.ppf(q)) / np.sqrt(1.0 - rho)))


_ORDER = {"green": 0, "amber": 1, "red": 2}


def materiality_rag(obs_rate: float, pd_: float) -> str:
    """Materiality: observed / predicted within 0.75-1.33 is green, within 0.5-2.0 amber, outside red."""
    ratio = obs_rate / max(pd_, 1e-12)
    if 0.75 <= ratio <= 1.0 / 0.75:
        return "green"
    if 0.5 <= ratio <= 2.0:
        return "amber"
    return "red"


def calibration_rag(obs_rate: float, pd_: float, rho: float = 0.12) -> str:
    """Worst of two lights. Statistical: correlation-aware, green below the 95% Vasicek quantile of the default rate,
    amber up to 99.9%, red above (a systematic shock can legitimately move the whole portfolio, so an exact binomial
    test would reject far too often). Materiality: observed / predicted must stay within a factor of 2."""
    if obs_rate <= vasicek_quantile(pd_, rho, 0.95):
        stat = "green"
    elif obs_rate <= vasicek_quantile(pd_, rho, 0.999):
        stat = "amber"
    else:
        stat = "red"
    mat = materiality_rag(obs_rate, pd_)
    return stat if _ORDER[stat] >= _ORDER[mat] else mat


# ----------------------------------------------------------------------------- discrimination and stability
def auc_gini(y: np.ndarray, score: np.ndarray) -> tuple[float, float]:
    """AUC (Mann-Whitney, ties handled) and Gini = 2 AUC - 1."""
    y = np.asarray(y).astype(bool)
    s = np.asarray(score, dtype=float)
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        return float("nan"), float("nan")
    ranks = _rank(s)
    auc = (ranks[y].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0)
    return float(auc), float(2 * auc - 1)


def _rank(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x))
    xs = x[order]
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and xs[j + 1] == xs[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return ranks


def bootstrap_ci(y: np.ndarray, score: np.ndarray, stat, n_boot: int = 300, seed: int = 0, level: float = 0.95):
    rng = np.random.default_rng(seed)
    n = len(y)
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        v = stat(y[idx], score[idx])
        if not np.isnan(v):
            vals.append(v)
    a = (1 - level) / 2
    return float(np.quantile(vals, a)), float(np.quantile(vals, 1 - a))


def psi(expected: np.ndarray, actual: np.ndarray, eps: float = 1e-4) -> float:
    """Population stability index between two distributions over the same bins (counts or shares)."""
    e = np.asarray(expected, dtype=float)
    a = np.asarray(actual, dtype=float)
    e = np.clip(e / e.sum(), eps, None)
    a = np.clip(a / a.sum(), eps, None)
    return float(np.sum((a - e) * np.log(a / e)))


def row_homogeneity(counts_a: np.ndarray, counts_b: np.ndarray, min_expected: float = 5.0):
    """Chi-square test per rating row that two periods have the same transition probabilities. Columns with small
    expected counts are merged into the neighbour. Returns a list of (row, statistic, dof, p-value)."""
    out = []
    for i in range(counts_a.shape[0] - 1):
        a, b = counts_a[i].astype(float), counts_b[i].astype(float)
        if a.sum() < 20 or b.sum() < 20:
            continue
        cols = [(x, y) for x, y in zip(a, b) if x + y > 0]
        merged: list[list[float]] = []
        for x, y in cols:
            if merged and (x + y) < 2 * min_expected:
                merged[-1][0] += x
                merged[-1][1] += y
            else:
                merged.append([x, y])
        # merge a trailing small column backwards
        while len(merged) > 1 and sum(merged[-1]) < 2 * min_expected:
            last = merged.pop()
            merged[-1][0] += last[0]
            merged[-1][1] += last[1]
        t = np.array(merged).T                                    # 2 x m
        if t.shape[1] < 2:
            continue
        exp = np.outer(t.sum(axis=1), t.sum(axis=0)) / t.sum()
        stat = float(np.sum((t - exp) ** 2 / exp))
        dof = t.shape[1] - 1
        out.append((i, stat, dof, float(chi2.sf(stat, dof))))
    return out


# ----------------------------------------------------------------------------- VaR backtests
def kupiec_pof(exceptions: int, n: int, p: float) -> tuple[float, float]:
    """Kupiec proportion-of-failures likelihood-ratio test (unconditional coverage). Returns (LR, p-value)."""
    x = int(exceptions)
    if x == 0:
        lr = -2.0 * n * np.log(1.0 - p)
    elif x == n:
        lr = -2.0 * n * np.log(p)
    else:
        ph = x / n
        lr = -2.0 * ((n - x) * np.log(1 - p) + x * np.log(p)) + 2.0 * ((n - x) * np.log(1 - ph) + x * np.log(ph))
    return float(lr), float(chi2.sf(lr, 1))


def christoffersen_independence(hits: np.ndarray) -> tuple[float, float]:
    """Christoffersen test that exceptions are not clustered (first-order Markov chain). Returns (LR, p-value)."""
    h = np.asarray(hits).astype(int)
    a, b = h[:-1], h[1:]
    n00 = int(np.sum((a == 0) & (b == 0)))
    n01 = int(np.sum((a == 0) & (b == 1)))
    n10 = int(np.sum((a == 1) & (b == 0)))
    n11 = int(np.sum((a == 1) & (b == 1)))
    if n01 + n11 == 0:
        return 0.0, 1.0

    def ll(p, n_zero, n_one):
        out = 0.0
        if n_zero:
            out += n_zero * np.log(max(1 - p, 1e-300))
        if n_one:
            out += n_one * np.log(max(p, 1e-300))
        return out

    pi01 = n01 / max(n00 + n01, 1)
    pi11 = n11 / max(n10 + n11, 1)
    pi = (n01 + n11) / (n00 + n01 + n10 + n11)
    lr = -2.0 * ll(pi, n00 + n10, n01 + n11) + 2.0 * (ll(pi01, n00, n01) + ll(pi11, n10, n11))
    lr = max(float(lr), 0.0)
    return lr, float(chi2.sf(lr, 1))


def christoffersen_cc(hits: np.ndarray, p: float) -> tuple[float, float]:
    """Conditional coverage = Kupiec + independence, chi-square with 2 degrees of freedom."""
    lr_pof, _ = kupiec_pof(int(np.sum(hits)), len(hits), p)
    lr_ind, _ = christoffersen_independence(hits)
    lr = lr_pof + lr_ind
    return float(lr), float(chi2.sf(lr, 2))


def basel_zone(exceptions: int, n: int = 250, p: float = 0.01) -> str:
    """Basel traffic-light zone from the cumulative binomial probability P(X <= x): green below 95%, yellow below
    99.99%, red above. For 250 days at 99% this gives green 0-4, yellow 5-9, red 10 or more (the Basel table)."""
    cdf = float(binom.cdf(int(exceptions), n, p))
    if cdf < 0.95:
        return "green"
    if cdf < 0.9999:
        return "yellow"
    return "red"


# ----------------------------------------------------------------------------- expected shortfall backtests
AS_Z2_YELLOW, AS_Z2_RED = -0.70, -1.80     # Acerbi & Szekely (2014): 5% and 0.01% critical values, ES 97.5%, T = 250


def acerbi_szekely_z2(loss: np.ndarray, var: np.ndarray, es: np.ndarray, alpha: float = 0.025) -> float:
    """Acerbi-Szekely Z2 = 1 - sum(L_t 1{L_t > VaR_t} / ES_t) / (T alpha). Expected value 0 when the ES forecast is
    right; negative when tail losses are under-forecast (in size or in number). Losses are positive numbers."""
    loss, var, es = (np.asarray(x, dtype=float) for x in (loss, var, es))
    hit = loss > var
    return float(1.0 - np.sum(loss[hit] / es[hit]) / (len(loss) * alpha))


def as_zone(z2: float) -> str:
    return "green" if z2 > AS_Z2_YELLOW else "yellow" if z2 > AS_Z2_RED else "red"


def mcneil_frey(loss: np.ndarray, var: np.ndarray, es: np.ndarray, sigma: np.ndarray, n_boot: int = 2000,
                seed: int = 0) -> tuple[float, float, int]:
    """McNeil-Frey exceedance-residual test: on days when the loss exceeds VaR, r_t = (L_t - ES_t) / sigma_t should have
    mean zero. One-sided bootstrap p-value for mean > 0 (ES too low). Returns (mean residual, p-value, n exceedances)."""
    loss, var, es, sigma = (np.asarray(x, dtype=float) for x in (loss, var, es, sigma))
    hit = loss > var
    res = (loss[hit] - es[hit]) / sigma[hit]
    n = len(res)
    if n < 2:
        return float("nan"), float("nan"), n
    m = float(res.mean())
    centred = res - m
    rng = np.random.default_rng(seed)
    boot = centred[rng.integers(0, n, size=(n_boot, n))].mean(axis=1)
    return m, float(np.mean(boot >= m)), n
