"""Market and Pillar 3 loaders on tiny hand-made files (no real figures)."""
import numpy as np
import pandas as pd
import pytest

from bmv.data import market_data as md
from bmv.data import pillar3 as p3


def test_fred_holidays_are_dropped_not_filled(tmp_path):
    f = tmp_path / "SP500.csv"
    f.write_text("observation_date,SP500\n2020-01-02,100\n2020-01-03,.\n2020-01-06,110\n2020-01-07,99\n")
    s = md.load_index_csv(str(f), "S&P 500")
    assert s.report["rows_without_close_dropped"] == 1 and s.report["returns"] == 2
    assert s.r[0] == pytest.approx(np.log(1.1))           # Jan 2 -> Jan 6 directly


def test_stooq_and_yahoo_layouts(tmp_path):
    (tmp_path / "w.csv").write_text("Data,Otwarcie,Najwyzszy,Najnizszy,Zamkniecie,Wolumen\n2020-01-03,1,1,1,2000,5\n2020-01-02,1,1,1,1900,5\n")
    (tmp_path / "y.csv").write_text("Date,Open,High,Low,Close,Adj Close,Volume\n2020-01-02,1,1,1,10,10,1\n2020-01-03,1,1,1,null,null,1\n2020-01-06,1,1,1,11,11,1\n")
    w = md.load_index_csv(str(tmp_path / "w.csv"), "WIG20")
    assert w.report["was_unsorted"] and w.r[0] == pytest.approx(np.log(2000 / 1900))
    y = md.load_index_csv(str(tmp_path / "y.csv"), "S&P 500")
    assert y.report["rows_without_close_dropped"] == 1


def test_bad_market_files_fail(tmp_path):
    (tmp_path / "d.csv").write_text("Date,Close\n2020-01-02,10\n2020-01-02,11\n")
    with pytest.raises(ValueError, match="duplicate"):
        md.load_index_csv(str(tmp_path / "d.csv"), "x")
    (tmp_path / "s.csv").write_text("Date,Close\n2020-01-02,10\n2020-01-03,20\n")
    with pytest.raises(ValueError, match="25%"):
        md.load_index_csv(str(tmp_path / "s.csv"), "x")


def test_regime_masks_are_inclusive():
    d = pd.date_range("2008-09-01", periods=5).to_numpy()
    m = md.regime_masks(d, {"crisis": ["2008-09-02", "2008-09-04"]})["crisis"]
    assert list(m) == [False, True, True, True, False]


LIQ1 = """row,item,unweighted,weighted
1,Total HQLA,,1000
2,Retail deposits,5000,400
3,Stable deposits,3000,150
4,Less stable deposits,2000,250
5,Unsecured wholesale funding,1500,500
6,Operational deposits,400,100
7,Non-operational deposits,900,300
8,Unsecured debt,100,100
9,Secured wholesale funding,,0
10,Additional requirements,800,80
11,Derivatives,,30
12,Debt products,,0
13,Credit and liquidity facilities,500,50
14,Other contractual funding obligations,50,20
15,Other contingent funding obligations,1000,0
16,Total cash outflows,,1000
17,Secured lending,0,0
18,Inflows from fully performing exposures,400,200
19,Other cash inflows,100,100
EU-19a,Third-country difference,,0
EU-19b,Excess inflows from a related credit institution,,0
20,Total cash inflows,500,300
21,Liquidity buffer,,1000
22,Total net cash outflows,,700
23,Liquidity coverage ratio (%),,143
"""


def test_liq1_recomputation_checks_and_stress(tmp_path):
    f = tmp_path / "liq1.csv"
    f.write_text(LIQ1)
    t = p3.read_liq1(str(f))
    assert p3.check_liq1(t) == []
    r = p3.recompute_lcr(t)
    assert r["net_outflows"] == pytest.approx(700) and r["lcr"] == pytest.approx(1000 / 700)
    assert p3.recompute_lcr(t, retail_mult=1.5)["lcr"] < r["lcr"]
    run = p3.implied_runoff(t).set_index("row")
    assert run.loc["3", "implied_runoff"] == pytest.approx(0.05) and run.within_basel_range.all()
    f.write_text(LIQ1.replace("16,Total cash outflows,,1000", "16,Total cash outflows,,1100"))
    assert any("row 16" in p for p in p3.check_liq1(p3.read_liq1(str(f))))


def test_irrbb_outlier_test(tmp_path):
    f = tmp_path / "irrbb1.csv"
    f.write_text("scenario,delta_eve,delta_nii\nparallel up,-120,30\nparallel down,40,-60\nsteepener,-20,\ntier1,1000,\n")
    irr, t1 = p3.read_irrbb(str(f))
    o = p3.outlier_tests(irr, t1)
    assert o["eve_share_tier1"] == pytest.approx(0.12) and o["eve_scenario"] == "parallel up"
    assert o["nii_share_tier1"] == pytest.approx(0.06)


def test_published_liquidity_runs_through_the_validation(tmp_path, book):
    from bmv.validation import run_book
    f = tmp_path / "liq1.csv"
    f.write_text(LIQ1)
    g = tmp_path / "irrbb1.csv"
    g.write_text("scenario,delta_eve,delta_nii\nparallel up,-120,30\nparallel down,40,-60\ntier1,1000,\n")
    liq = p3.LiquidityInput(p3.read_liq1(str(f)), p3.read_irrbb(str(g)), None, "test bank")
    _, _, res = run_book(book, liquidity=liq)
    by = {r["test"]: r["rag"] for r in res.rows}
    assert by["Transcription check: LIQ1 rows add up to the template totals"] == "green"
    assert by["Recomputed LCR vs published (test bank)"] == "green"
    assert by["Supervisory outlier test on published delta NII"] == "red"
