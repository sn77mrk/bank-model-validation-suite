"""Parser and panel tests on tiny hand-made files that mimic the Freddie Mac sample layout. No real loan rows."""
import numpy as np
import pandas as pd
import pytest

from bmv.book import Windows
from bmv.data import freddie as fm
from bmv.migrations import K


def _row(fields: dict, n: int) -> str:
    cells = [""] * n
    for pos, val in fields.items():
        cells[pos - 1] = str(val)
    return "|".join(cells)


def _orig(loan, fico, ltv, occ, purpose, fpd=200002, upb=100000, rate=7.5, term=360, n=32):
    f = fm.ORIG_FIELDS
    return _row({f["credit_score"]: fico, f["first_payment"]: fpd, f["occupancy"]: occ, f["orig_upb"]: upb,
                 f["orig_ltv"]: ltv, f["orig_rate"]: rate, f["loan_id"]: loan, f["purpose"]: purpose,
                 f["orig_term"]: term}, n)


def _perf(loan, period, upb, dq="0", zb="", zb_date="", loss="", eltv="", n=32):
    f = fm.PERF_FIELDS
    return _row({f["loan_id"]: loan, f["period"]: period, f["upb"]: upb, f["dq"]: dq, f["loan_age"]: 1,
                 f["zb_code"]: zb, f["zb_date"]: zb_date, f["rate"]: 7.5, f["actual_loss"]: loss, f["eltv"]: eltv,
                 f["zb_upb"]: ""}, n)


def _months(start, n):
    y, m = divmod(start, 100)
    out = []
    for _ in range(n):
        out.append(y * 100 + m)
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


@pytest.fixture()
def files(tmp_path):
    orig = [_orig("A", 800, 70, "P", "P"),           # prime purchase, prepays in 2002-03
            _orig("B", 650, 90, "I", "C"),           # investor: 90 dpd in 2000-08, short sale 2001-05, loss 40%
            _orig("C", 9999, 95, "P", "N"),          # missing FICO: 90 dpd 2000-11, cures and pays off 2001-06
            _orig("D", 700, 85, "P", "P")]           # 90 dpd 2001-02, still open at the end of the data
    perf = []
    for p in _months(200002, 25):
        perf.append(_perf("A", p, 99000, eltv=65))
    perf.append(_perf("A", 200203, 0, zb="01", zb_date=200203))
    for p, dq in zip(_months(200002, 7), ["0", "0", "0", "0", "1", "2", "3"]):
        perf.append(_perf("B", p, 100000, dq=dq))
    for p in _months(200009, 8):
        perf.append(_perf("B", p, 100000, dq="RA"))
    perf.append(_perf("B", 200105, 0, zb="03", zb_date=200105, loss=-40000))
    for p, dq in zip(_months(200002, 10), ["0"] * 7 + ["1", "2", "3"]):
        perf.append(_perf("C", p, 90000, dq=dq))
    for p in _months(200012, 6):
        perf.append(_perf("C", p, 90000, dq="0"))
    perf.append(_perf("C", 200106, 0, zb="01", zb_date=200106))
    for p, dq in zip(_months(200002, 16), ["0"] * 10 + ["1", "2", "3", "4", "5", "6"]):
        perf.append(_perf("D", p, 80000, dq=dq))
    (tmp_path / "sample_orig_2000.txt").write_text("\n".join(orig) + "\n")
    (tmp_path / "sample_perf_2000.txt").write_text("\n".join(perf) + "\n")
    return tmp_path


def test_parser_reads_the_layout(files):
    o = fm.read_origination(str(files / "sample_orig_2000.txt"))
    p = fm.read_performance(str(files / "sample_perf_2000.txt"))
    assert list(o.loan_id) == ["A", "B", "C", "D"]
    assert np.isnan(o.credit_score[2])                       # 9999 = not available
    assert p.reo.sum() == 8 and p.dq.isna().sum() == 8        # "RA" months have no numeric status
    assert set(fm.find_files(str(files))[0]) == {str(files / "sample_orig_2000.txt"), str(files / "sample_perf_2000.txt")}


def test_layout_mismatch_fails_loudly(tmp_path):
    (tmp_path / "sample_orig_2000.txt").write_text(_orig("A", 800, 70, "P", "P", n=27) + "\n")
    with pytest.raises(fm.LayoutError, match="27 fields"):
        fm.read_origination(str(tmp_path / "sample_orig_2000.txt"))
    shifted = "|".join(["X"] * 32)                          # right count, wrong content
    (tmp_path / "bad.txt").write_text(shifted + "\n")
    with pytest.raises(fm.LayoutError):
        fm.read_origination(str(tmp_path / "bad.txt"))


def test_definitions_grade_segment_default():
    g = fm.grade(fm.fico_points(pd.Series([800.0, 650.0, np.nan, 600.0])), np.array([70, 90, 95, 110]),
                 np.array([0, 1, 0, 2]))
    assert list(g) == [0, 6, 5, 6]          # 0+0+0; 4+1+2 = 7 capped at 6; missing FICO 4+1+0; 5+3+3 capped
    seg = fm.segment(pd.Series(["P", "I", "P", "S"]), pd.Series(["P", "P", "C", "N"]))
    assert list(seg) == ["purchase", "investor", "refinance", "investor"]
    perf = pd.DataFrame({"dq": pd.array([0, 2, 3, pd.NA, 0], dtype="Int64"), "reo": [False, False, False, True, False],
                         "zb_code": pd.array([pd.NA, pd.NA, pd.NA, pd.NA, 9], dtype="Int64")})
    assert list(fm.default_event(perf)) == [False, False, True, True, True]


def test_panel_defaults_lgd_and_censoring(files):
    w = Windows(dev_end=3, in_sample=0, recession=4, recovery=4, stress_matrix=(4, 5), psi_compare=5,
                staging_from=1, ecl_dates=(3, 5))
    with pytest.warns(UserWarning, match="No macro series"):
        book = fm.load_book(str(files), "2000Q1", "2002Q2", w, macro_path=None)
    d = book.defaults.set_index("loan_id")
    assert set(d.index) == {"B", "C", "D"}
    assert book.label(int(d.loc["B", "q"])) == "2000Q3"      # 90 dpd in August 2000
    assert d.loc["B", "lgd"] == pytest.approx(0.4)          # 40,000 loss on 100,000 EAD
    assert book.label(int(d.loc["B", "resolved_q"])) == "2001Q2"
    assert d.loc["C", "lgd"] == 0.0                          # cured and paid off
    assert np.isnan(d.loc["D", "lgd"]) and np.isinf(d.loc["D", "resolved_q"])   # open workout: censored
    a = book.obs[book.obs.loan_id == "A"]
    assert (a.next_grade < K).all() and a.q.max() <= 8      # prepaid loan never defaults and leaves the panel
    assert (book.obs.groupby("loan_id").q.apply(lambda q: q.is_unique)).all()
    after = book.obs.merge(book.defaults[["loan_id", "q"]], on="loan_id", suffixes=("", "_def"))
    assert (after.q <= after.q_def).all()                    # default is absorbing: no rows after it
    seg = book.loans.set_index("loan_id").seg
    assert seg["B"] == "investor" and seg["C"] == "refinance"
    assert set(book.loans.term) == {120}


def test_default_rate_series_and_macro(files, tmp_path):
    w = Windows(dev_end=3, in_sample=0, recession=4, recovery=4, stress_matrix=(4, 5), psi_compare=5,
                staging_from=1, ecl_dates=(3, 5))
    macro = tmp_path / "UNRATE.csv"
    dates = pd.date_range("2000-01-01", "2002-06-01", freq="MS")
    pd.DataFrame({"observation_date": dates.strftime("%Y-%m-%d"), "UNRATE": np.linspace(4, 6, len(dates))}).to_csv(macro, index=False)
    book = fm.load_book(str(files), "2000Q1", "2002Q2", w, macro_path=str(macro))
    assert book.z[-1] < book.z[0]                            # rising unemployment = negative z (downturn)
    t = fm.default_rate_series(book)
    assert t.defaults.sum() == 3 and t.quarter.iloc[0].startswith("2000")


def test_both_actual_loss_sign_conventions_give_the_same_lgd(files, tmp_path):
    w = Windows(dev_end=3, in_sample=0, recession=4, recovery=4, stress_matrix=(4, 5), psi_compare=5,
                staging_from=1, ecl_dates=(3, 5))
    text = (files / "sample_perf_2000.txt").read_text().replace("|-40000|", "|40000|")   # current release: loss > 0
    assert "|40000|" in text
    (tmp_path / "sample_orig_2000.txt").write_text((files / "sample_orig_2000.txt").read_text())
    (tmp_path / "sample_perf_2000.txt").write_text(text)
    with pytest.warns(UserWarning):
        book = fm.load_book(str(tmp_path), "2000Q1", "2002Q2", w)
    assert book.defaults.set_index("loan_id").loc["B", "lgd"] == pytest.approx(0.4)
