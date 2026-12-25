import numpy as np
import pytest

from bmv import alm, market
from bmv import stats as st


def test_returns_are_deterministic_fat_tailed_and_stress_raises_volatility():
    a, b = market.simulate_returns(4), market.simulate_returns(4)
    assert np.array_equal(a, b)
    assert a[2100:2160].std() > 1.8 * a[:2000].std()
    z = (a - a.mean()) / a.std()
    assert np.mean(z ** 4) > 3.5          # excess kurtosis from t shocks and clustering


def test_ewma_vol_uses_only_the_past():
    r = np.zeros(200)
    r[100] = 0.1
    s = market.ewma_vol(r)
    assert s[100] == pytest.approx(s[99]) and s[101] > s[100]


def test_var_forecasts_do_not_look_ahead():
    r = market.simulate_returns(1, n=1200)
    r2 = r.copy()
    r2[900:] = 0.0
    for f in (market.var_historical, market.var_normal_ewma, market.var_fhs):
        a, b = f(r), f(r2)
        assert np.allclose(a[:900], b[:900], equal_nan=True)


def test_a_correct_model_passes_kupiec_on_iid_normal_returns():
    rng = np.random.default_rng(0)
    r = rng.normal(0, 0.01, 4000)
    v = np.full(len(r), market.Z99 * 0.01)
    h = market.exceptions(r, v, 0)
    assert st.kupiec_pof(int(h.sum()), len(h), 0.01)[1] > 0.05


def test_hqla_caps_and_haircuts():
    assert alm.hqla_after_caps(100, 0, 0) == 100
    assert alm.hqla_after_caps(100, 50, 0) == pytest.approx(100 + 50 * 0.85)
    h = alm.hqla_after_caps(100, 500, 500)                      # huge level 2 holdings are capped
    assert (h - 100) / h <= 0.40 + 1e-9
    l2b_only = alm.hqla_after_caps(100, 0, 1000)
    assert (l2b_only - 100) / l2b_only <= 0.15 + 1e-9


def test_inflow_cap_and_ratio():
    a = {"L1": 100.0}
    out = {"retail_stable": 1000.0}                                # outflow 50
    inn = {"performing_loans": 1000.0}                             # inflow 500, capped at 75% of outflows
    r = alm.lcr(a, out, inn)
    assert r.outflows == pytest.approx(50.0) and r.net_outflows == pytest.approx(12.5) and r.ratio == pytest.approx(8.0)


def test_toy_balance_sheet_is_above_the_minimum_and_delta_nii_is_linear():
    assert alm.lcr(*alm.toy_balance_sheet(0)).ratio > 1.0
    assert alm.delta_nii(0.02) == pytest.approx(-alm.delta_nii(-0.02))
    assert alm.delta_nii(0.04) == pytest.approx(2 * alm.delta_nii(0.02))


def test_es_backtests_accept_a_correct_model_and_reject_an_understated_one():
    rng = np.random.default_rng(3)
    r = rng.normal(0, 0.01, 5000)
    loss = -r
    from scipy.stats import norm
    var = np.full(len(r), norm.ppf(0.975) * 0.01)
    es = np.full(len(r), 0.01 * norm.pdf(norm.ppf(0.975)) / 0.025)
    sig = np.full(len(r), 0.01)
    assert abs(st.acerbi_szekely_z2(loss, var, es)) < 0.25
    assert st.mcneil_frey(loss, var, es, sig)[1] > 0.05
    assert st.acerbi_szekely_z2(loss, var * 0.7, es * 0.7) < st.AS_Z2_RED      # risk understated by 30%
    assert st.mcneil_frey(loss, var * 0.7, es * 0.7, sig)[1] < 0.01
    assert st.as_zone(0.0) == "green" and st.as_zone(-1.0) == "yellow" and st.as_zone(-2.0) == "red"


def test_es_forecasts_exceed_var_and_do_not_look_ahead():
    r = market.simulate_returns(2, n=1500)
    r2 = r.copy()
    r2[1000:] = 0.0
    for name, (fvar, fes) in market.MODELS.items():
        v, e = fvar(r, level=0.975), fes(r)
        ok = ~np.isnan(v) & ~np.isnan(e)
        assert np.all(e[ok] >= v[ok] - 1e-12), name
        assert np.allclose(e[:1000], fes(r2)[:1000], equal_nan=True), name
