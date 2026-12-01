import numpy as np

from bmv.migrations import K, base_matrix, conditional_matrix, estimate_matrix, lifetime_pd_table, path_products


def test_base_matrix_is_stochastic_with_absorbing_default():
    P = base_matrix()
    assert np.allclose(P.sum(axis=1), 1.0) and (P >= 0).all()
    assert P[K, K] == 1.0 and P[K, :K].sum() == 0.0


def test_conditional_matrix_rows_sum_to_one_and_default_absorbs():
    for z in (-3, -1, 0, 2):
        C = conditional_matrix(base_matrix(), z, 0.15)
        assert np.allclose(C.sum(axis=1), 1.0)
        assert C[K, K] == 1.0


def test_worse_cycle_means_more_defaults_in_every_grade():
    P = base_matrix()
    d = [conditional_matrix(P, z, 0.15)[:K, K] for z in (1.0, 0.0, -1.0, -2.0)]
    for a, b in zip(d[:-1], d[1:]):
        assert (b > a).all()


def test_averaging_over_the_cycle_recovers_the_through_the_cycle_matrix():
    P = base_matrix()
    nodes, w = np.polynomial.hermite_e.hermegauss(80)
    w = w / w.sum()
    avg = sum(wi * conditional_matrix(P, zi, 0.15) for zi, wi in zip(nodes, w))
    assert np.abs(avg - P).max() < 2e-3


def test_zero_correlation_ignores_the_cycle():
    P = base_matrix()
    assert np.allclose(conditional_matrix(P, -3.0, 1e-9), P, atol=1e-4)


def test_estimate_matrix_recovers_probabilities():
    P = base_matrix()
    rng = np.random.default_rng(0)
    frm = rng.integers(0, K, 400_000)
    cum = np.cumsum(P[frm], axis=1)
    to = (rng.random(len(frm))[:, None] > cum).sum(axis=1)
    counts, Ph = estimate_matrix(frm, to)
    assert counts.sum() == len(frm)
    assert np.abs(Ph - P).max() < 0.01 and np.allclose(Ph.sum(axis=1), 1.0)


def test_path_products_matches_matrix_power_for_a_constant_cycle():
    P = base_matrix()
    Q = path_products(P, np.full(4, -1.0), 0.12)
    C = conditional_matrix(P, -1.0, 0.12)
    assert np.allclose(Q[0], np.eye(K + 1)) and np.allclose(Q[4], np.linalg.matrix_power(C, 4))


def test_lifetime_pd_grows_with_term_and_with_worse_grade():
    t = lifetime_pd_table(base_matrix(), 20)
    assert (np.diff(t[1:], axis=0) > 0).all()
    assert (np.diff(t[12]) > 0).all()
