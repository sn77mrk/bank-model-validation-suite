"""Rating migration matrices with a systematic credit-cycle factor.

States 0..K-1 are performing grades (0 = best), state K is default (absorbing). A quarterly through-the-cycle (TTC)
matrix P is turned into a point-in-time (PiT) matrix for a credit-cycle value z (negative z = recession) with the
Belkin-Suchower-Forest / Vasicek construction: a borrower ends in a state >= j when its asset return
X = sqrt(rho) z + sqrt(1 - rho) eps falls below the threshold that reproduces the TTC cumulative probability.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import norm

K = 7
ANNUAL_PD = np.array([0.0010, 0.0030, 0.0080, 0.0200, 0.0500, 0.1200, 0.2800])


def base_matrix(k: int = K, annual_pd: np.ndarray = ANNUAL_PD, up: float = 0.045, down: float = 0.055) -> np.ndarray:
    """Quarterly TTC matrix used to generate the synthetic book (rows sum to 1, default absorbing)."""
    pdq = 1.0 - (1.0 - np.asarray(annual_pd)) ** 0.25
    P = np.zeros((k + 1, k + 1))
    for i in range(k):
        u = up if i > 0 else 0.0
        d = down + 0.01 * i if i < k - 1 else 0.0
        P[i, i] = 1.0 - u - d - pdq[i]
        if i > 0:
            P[i, i - 1] = u
        if i < k - 1:
            P[i, i + 1] = d
        P[i, k] = pdq[i]
    P[k, k] = 1.0
    return P


def conditional_matrix(P: np.ndarray, z: float, rho: float) -> np.ndarray:
    """PiT matrix for credit-cycle value z (z < 0 worse than average)."""
    c = np.cumsum(P[:, ::-1], axis=1)[:, ::-1]               # c[i, j] = P(next state >= j)
    c = np.clip(c, 1e-12, 1.0 - 1e-12)
    cond = norm.cdf((norm.ppf(c) - np.sqrt(rho) * z) / np.sqrt(1.0 - rho))
    cond[:, 0] = 1.0
    out = np.empty_like(P)
    out[:, :-1] = cond[:, :-1] - cond[:, 1:]
    out[:, -1] = cond[:, -1]
    out = np.maximum(out, 0.0)
    out /= out.sum(axis=1, keepdims=True)
    out[-1, :] = 0.0
    out[-1, -1] = 1.0
    return out


def estimate_matrix(from_state: np.ndarray, to_state: np.ndarray, k: int = K, pseudo: float = 0.5):
    """Cohort estimate of the quarterly TTC matrix by counting transitions. Returns (counts, P).
    A pseudo-count on the default column and the adjacent states keeps sparse rows usable."""
    counts = np.zeros((k + 1, k + 1))
    np.add.at(counts, (np.asarray(from_state), np.asarray(to_state)), 1.0)
    adj = counts.copy()
    for i in range(k):
        adj[i, k] += pseudo
        adj[i, i] += pseudo
        if i > 0:
            adj[i, i - 1] += pseudo
        if i < k - 1:
            adj[i, i + 1] += pseudo
    adj[k, :] = 0.0
    adj[k, k] = 1.0
    return counts, adj / adj.sum(axis=1, keepdims=True)


def path_products(P: np.ndarray, z_path: np.ndarray, rho: float) -> np.ndarray:
    """Q[h] = M_1 @ ... @ M_h for the matrices M_h = conditional_matrix(P, z_path[h-1]); Q[0] = I."""
    k1 = P.shape[0]
    Q = np.empty((len(z_path) + 1, k1, k1))
    Q[0] = np.eye(k1)
    for h, z in enumerate(z_path, start=1):
        Q[h] = Q[h - 1] @ conditional_matrix(P, float(z), rho)
    return Q


def lifetime_pd_table(P: np.ndarray, max_term: int) -> np.ndarray:
    """table[T, g] = probability that a loan in grade g defaults within T quarters under the TTC matrix."""
    k1 = P.shape[0]
    out = np.zeros((max_term + 1, k1 - 1))
    M = np.eye(k1)
    for t in range(1, max_term + 1):
        M = M @ P
        out[t] = M[:-1, -1]
    return out
