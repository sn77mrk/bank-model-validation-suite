import numpy as np
import pandas as pd

from bmv.ifrs9 import SCENARIOS, WORKOUT_QUARTERS, Model
from bmv.migrations import K, conditional_matrix
from bmv.synth import DEV_END


def _snap(book, q):
    return book.obs[book.obs.q == q].merge(book.loans[["loan_id", "orig_grade"]], on="loan_id")


def test_fit_estimates_a_stochastic_matrix_and_uses_only_finished_workouts(book, model):
    assert np.allclose(model.P.sum(axis=1), 1.0)
    d = book.defaults
    done = d[d.q + WORKOUT_QUARTERS <= DEV_END]
    assert model.lgd_mean == done.groupby("seg").lgd.mean().to_dict()
    assert set(model.lgd_mean) == {"car", "truck", "equipment"}


def test_nowcast_recovers_the_cycle_from_a_large_cross_section(model):
    rng = np.random.default_rng(1)
    grades = rng.choice(K, 400_000, p=[0.1, 0.2, 0.25, 0.22, 0.13, 0.07, 0.03])
    est = []
    for true_z in (-1.5, 0.0, 0.8):
        pd_g = conditional_matrix(model.P, true_z, model.rho)[:K, K]
        d = rng.random(len(grades)) < pd_g[grades]
        est.append(model.nowcast_z(grades, d))
        assert abs(est[-1] - true_z) < 0.2           # sampling noise of a few hundred defaults
    assert est[0] < est[1] < est[2]


def test_pit_pd_is_higher_in_a_recession_and_increases_with_grade(model):
    g = np.arange(K)
    assert (model.pd_12m(g, -2.0, "pit") > model.pd_12m(g, 0.5, "pit")).all()
    assert (np.diff(model.pd_12m(g, 0.0, "ttc")) > 0).all()


def test_dpd30_backstop_forces_stage_two_and_huge_threshold_keeps_stage_one(book, model):
    s = _snap(book, 14).head(3000).copy()
    s["dpd30"] = False
    strict = Model(**{**model.__dict__, "sicr_ratio": 1e9})
    assert (strict.stage(s, 0.0) == 1).all()
    s.loc[s.index[:50], "dpd30"] = True
    st = strict.stage(s, 0.0)
    assert (st[:50] == 2).all() and (st[50:] == 1).all()


def test_ecl_is_non_negative_and_lifetime_ecl_is_at_least_twelve_month_ecl(book, model):
    s = _snap(book, 14).head(4000)
    ones, twos = np.ones(len(s), int), np.full(len(s), 2)
    e1, e2 = model.ecl(s, ones, 0.0), model.ecl(s, twos, 0.0)
    assert (e1 >= 0).all() and (e2 >= e1 - 1e-9).all()
    assert e2.sum() > e1.sum()


def test_ecl_scales_with_lgd(book, model):
    s = _snap(book, 14).head(2000)
    stg = np.ones(len(s), int)
    base = model.ecl(s, stg, 0.0).sum()
    scaled = Model(**{**model.__dict__, "lgd_mean": {k: 1.5 * v for k, v in model.lgd_mean.items()}})
    assert abs(scaled.ecl(s, stg, 0.0).sum() / base - 1.5) < 1e-9


def test_scenario_weights_matter_and_a_single_scenario_equals_its_own_run(book, model):
    s = _snap(book, 14).head(2000)
    stg = np.ones(len(s), int)
    only_base = model.ecl(s, stg, 0.0, {"base": (0.0, 1.0)}).sum()
    only_down = model.ecl(s, stg, 0.0, {"down": (-1.0, 1.0)}).sum()
    weighted = model.ecl(s, stg, 0.0).sum()
    assert only_down > weighted > 0.0
    assert only_base < weighted
    mix = sum(w * model.ecl(s, stg, 0.0, {n: (sh, 1.0)}).sum() for n, (sh, w) in SCENARIOS.items())
    assert abs(mix - weighted) / weighted < 1e-9


def test_ecl_of_a_loan_with_no_balance_is_zero(book, model):
    s = _snap(book, 14).head(10).copy()
    s["balance"] = 0.0
    assert np.allclose(model.ecl(s, np.ones(10, int), 0.0), 0.0)
