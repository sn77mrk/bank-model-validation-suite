import numpy as np
import pytest

from bmv import stats as st


def test_jeffreys_interval_contains_the_estimate_and_is_valid_at_the_edges():
    lo, hi = st.jeffreys_interval(5, 100)
    assert lo < 0.05 < hi
    lo0, hi0 = st.jeffreys_interval(0, 100)
    assert lo0 == 0.0 and 0 < hi0 < 0.05


def test_binomial_pvalue_is_one_at_the_expectation_and_small_far_away():
    assert st.binomial_pvalue(50, 1000, 0.05) > 0.9
    assert st.binomial_pvalue(100, 1000, 0.05) < 1e-6


def test_vasicek_quantile_grows_with_correlation_and_confidence():
    a, b = st.vasicek_quantile(0.03, 0.05, 0.99), st.vasicek_quantile(0.03, 0.20, 0.99)
    assert b > a > 0.03
    assert st.vasicek_quantile(0.03, 0.12, 0.999) > st.vasicek_quantile(0.03, 0.12, 0.95)


def test_calibration_rag_levels():
    assert st.calibration_rag(0.03, 0.03) == "green"
    assert st.calibration_rag(0.03 * 1.6, 0.03) == "amber"     # inside the Vasicek band but a material miss
    assert st.calibration_rag(0.03 * 4, 0.03) == "red"
    assert st.calibration_rag(0.03 * 0.4, 0.03) == "red"


def test_auc_gini_known_cases():
    y = np.array([0, 0, 0, 1, 1, 1])
    assert st.auc_gini(y, np.array([1, 2, 3, 4, 5, 6])) == pytest.approx((1.0, 1.0))
    assert st.auc_gini(y, np.array([6, 5, 4, 3, 2, 1]))[1] == pytest.approx(-1.0)
    assert st.auc_gini(y, np.ones(6))[0] == pytest.approx(0.5)             # all ties
    rng = np.random.default_rng(0)
    yy, ss = rng.integers(0, 2, 20000), rng.random(20000)
    assert abs(st.auc_gini(yy, ss)[1]) < 0.03


def test_psi_zero_for_equal_and_positive_for_shifted():
    a = np.array([10, 20, 30, 40])
    assert st.psi(a, a) == pytest.approx(0.0, abs=1e-12)
    assert st.psi(a, np.array([40, 30, 20, 10])) > 0.25


def test_row_homogeneity_identical_vs_different():
    a = np.zeros((3, 3))
    a[0] = [900, 80, 20]
    b = a.copy()
    assert st.row_homogeneity(a, b)[0][3] > 0.99
    c = np.zeros((3, 3))
    c[0] = [700, 200, 100]
    assert st.row_homogeneity(a, c)[0][3] < 1e-6


def test_kupiec_matches_the_formula():
    n, x, p = 250, 5, 0.01
    ph = x / n
    lr = -2 * ((n - x) * np.log(1 - p) + x * np.log(p)) + 2 * ((n - x) * np.log(1 - ph) + x * np.log(ph))
    assert st.kupiec_pof(x, n, p)[0] == pytest.approx(lr)
    assert st.kupiec_pof(0, 250, 0.01)[0] == pytest.approx(-2 * 250 * np.log(0.99))
    assert st.kupiec_pof(10, 1000, 0.01)[1] == pytest.approx(1.0)


def test_christoffersen_detects_clustering_but_not_spread_out_hits():
    spread = np.zeros(1000, int)
    spread[::100] = 1
    clustered = np.zeros(1000, int)
    clustered[500:510] = 1
    assert st.christoffersen_independence(spread)[1] > 0.5
    assert st.christoffersen_independence(clustered)[1] < 1e-6
    assert st.christoffersen_independence(np.zeros(100, int)) == (0.0, 1.0)


def test_conditional_coverage_is_at_least_unconditional():
    h = np.zeros(1000, int)
    h[500:512] = 1
    assert st.christoffersen_cc(h, 0.01)[0] >= st.kupiec_pof(12, 1000, 0.01)[0]


def test_basel_traffic_light_table_for_250_days():
    assert [st.basel_zone(x) for x in (0, 4)] == ["green", "green"]
    assert [st.basel_zone(x) for x in (5, 9)] == ["yellow", "yellow"]
    assert [st.basel_zone(x) for x in (10, 15)] == ["red", "red"]
