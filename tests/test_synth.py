import numpy as np

from bmv.synth import DEV_END, RECESSION_Z, balance, cycle_path, simulate_book


def test_balance_schedule_starts_at_principal_and_amortises_to_zero():
    k = np.arange(0, 16)
    b = balance(10_000.0, 0.01, 12, k)
    assert b[0] == 10_000.0
    assert (np.diff(b[:12]) < 0).all()
    assert b[12] == 0.0 and (b[12:] == 0.0).all()


def test_the_rest_of_an_annuity_is_an_annuity_on_the_current_balance():
    full = balance(10_000.0, 0.01, 12, np.arange(12))
    rest = balance(full[5], 0.01, 7, np.arange(7))
    assert np.allclose(full[5:], rest)


def test_cycle_path_is_benign_in_development_and_planted_after():
    z = cycle_path(3)
    pre = 12
    dev = z[pre:pre + DEV_END + 1]
    assert dev.min() >= -0.8 and dev.max() <= 1.2
    assert np.allclose(z[pre + DEV_END + 1:pre + DEV_END + 1 + len(RECESSION_Z)], RECESSION_Z)


def test_simulation_is_deterministic():
    a, b = simulate_book(5, orig_per_q=80), simulate_book(5, orig_per_q=80)
    assert a.obs.equals(b.obs) and a.defaults.equals(b.defaults)


def test_defaulted_loans_leave_the_book_and_each_default_is_recorded_once(book):
    d = book.defaults
    assert d.loan_id.is_unique
    last_seen = book.obs.groupby("loan_id").q.max()
    merged = d.set_index("loan_id").q.to_frame("dq").join(last_seen.rename("last_q"))
    assert (merged.last_q <= merged.dq).all()
    assert int((book.obs.next_grade == 7).sum()) == len(d)


def test_lgd_is_a_probability_and_lower_recovery_in_a_downturn(book):
    d = book.defaults
    assert d.lgd.between(0, 1).all()
    assert d[d.z < -1.0].lgd.mean() > d[d.z > 0.0].lgd.mean() + 0.05


def test_default_rate_jumps_in_the_recession(book):
    r = book.obs.groupby("q").next_grade.apply(lambda s: (s == 7).mean())
    assert r.loc[17:19].min() > 2 * r.loc[:DEV_END].max()


def test_balances_never_negative_and_grades_valid(book):
    assert (book.obs.balance >= 0).all()
    assert book.obs.grade.between(0, 6).all() and book.obs.next_grade.between(0, 7).all()
