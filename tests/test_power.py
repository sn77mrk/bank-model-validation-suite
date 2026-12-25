"""The study of the tests themselves: the 'correct model' really is correct, and the known answers come out."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import binom

from bmv import market, power, validation
from bmv.migrations import K, base_matrix
from bmv.power_report import write_power
from bmv.synth import cycle_path, simulate_book


def test_stationary_cycle_has_mean_zero_and_unit_variance():
    z = np.concatenate([power.stationary_cycle(s, 40) for s in range(500)])
    assert abs(z.mean()) < 0.05 and abs(z.std() - 1.0) < 0.05
    assert abs(np.corrcoef(z[:-1], z[1:])[0, 1] - power.CYCLE_PHI) < 0.05


def test_simulator_default_is_unchanged_and_a_wrong_path_length_fails():
    a, b = simulate_book(3, orig_per_q=50), simulate_book(3, orig_per_q=50, z_path=cycle_path(3))
    pd.testing.assert_frame_equal(a.obs, b.obs)
    with pytest.raises(ValueError, match="z_path"):
        simulate_book(0, orig_per_q=50, z_path=np.zeros(5))


def test_understated_matrix():
    P, U = base_matrix(), power.understated_matrix(2.0)
    np.testing.assert_allclose(U.sum(axis=1), 1.0)
    np.testing.assert_allclose(U[:K, K], P[:K, K] / 2)
    np.testing.assert_allclose(power.understated_matrix(1.0), P)


def test_correct_model_predicts_the_average_default_rate():
    """Over many years of the cycle the realised rate averages to the PD of the matrix, so severity 0 is a fair null."""
    rates = power._yearly_rates(base_matrix(), 0.05, 400, 4, seed=1).mean()
    ttc = power.ORIG_GRADE_P @ np.linalg.matrix_power(base_matrix(), 4)[:K, K]
    assert rates == pytest.approx(ttc, rel=0.10)


def test_garch_sigma_and_t_forecasts_are_the_truth():
    r = market.simulate_returns(5, n=60_000, stress=(0, 0, 1.0))
    x = r / power.garch_sigma(r)
    assert abs(x.std() - 1.0) < 0.05
    loss = -x
    assert np.mean(loss > power.t_quantile(0.99)) == pytest.approx(0.01, abs=0.0015)
    assert loss[loss > power.t_quantile(0.975)].mean() == pytest.approx(power.t_es(0.975), rel=0.05)


def test_basel_false_alarm_rate_matches_the_binomial_probability():
    flagged, n = 0, 400
    for seed in range(n):
        r = market.simulate_returns(seed, n=310, stress=(0, 0, 1.0))
        hits = market.exceptions(r, power.t_quantile(0.99) * power.garch_sigma(r), 60)
        flagged += validation.st.basel_zone(int(hits.sum())) != "green"
    p = binom.sf(4, 250, 0.01)
    assert abs(flagged / n - p) < 3.5 * np.sqrt(p * (1 - p) / n)


def test_es_light_sees_a_tail_defect_that_the_var_light_cannot():
    rows = pd.DataFrame([r for s in range(12) for r in power.market_rep(s)])
    d = rows[(rows.defect == "only ES too low") & (rows.days == 2500)]
    var, es = d[d.test.str.startswith("VaR")], d[d.test.str.startswith("ES")]
    assert (var.pivot(index="seed", columns="severity", values="rag").nunique(axis=1) == 1).all()      # VaR light never moves
    assert (es[es.severity == 0.30].rag == "red").all()


@pytest.fixture(scope="module")
def credit_rows():
    return power.credit_rep(0)


def test_credit_rep_covers_every_design_cell_and_is_deterministic(credit_rows):
    df = pd.DataFrame(credit_rows)
    assert not df.duplicated(["world", "test", "defect", "severity"]).any()
    assert set(df.rag) <= {"green", "amber", "red"}
    assert set(df.world) == set(power.CYCLES)
    pd.testing.assert_frame_equal(df, pd.DataFrame(power.credit_rep(0)))


def test_without_a_cycle_a_correct_pd_is_green_and_a_threefold_miss_is_red(credit_rows):
    df = pd.DataFrame(credit_rows)
    d = df[(df.world == "no cycle") & (df.test == "PD calibration TTC")].set_index("severity").rag
    assert d[1.0] == "green" and d[3.0] == "red"


def test_history_test_gains_power_with_years():
    h = pd.DataFrame(power.pd_history(3.0, n_series=60)).set_index("years").rejected
    assert h[20] > 0.8 > h[1]


def test_report_is_written(credit_rows, tmp_path):
    raw = pd.DataFrame(credit_rows + power.market_rep(0))
    hist = pd.DataFrame([r for f in power.PD_FACTORS for r in power.pd_history(f, n_series=5)])
    write_power(power.summarise(raw), hist, raw, tmp_path)
    text = (tmp_path / "POWER.md").read_text()
    assert "False alarms" in text and "nan" not in text
    for f in ("lights.csv", "pd_history.csv", "power.png"):
        assert (tmp_path / f).stat().st_size > 0
