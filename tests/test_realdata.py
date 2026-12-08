"""Checks on YOUR downloaded files under data/raw/ (skipped when it is empty, so never in CI)."""
from pathlib import Path

import pytest
import yaml

from bmv.data import freddie as fm
from bmv.data import market_data as md

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "data" / "config.yml").read_text())
pytestmark = pytest.mark.realdata


def test_freddie_files_parse_with_the_expected_layout():
    pairs = fm.find_files(str(ROOT / CFG["freddie"]["folder"]))
    o, p = pairs[0]
    orig = fm.read_origination(o)
    assert len(orig) > 1000 and orig.credit_score.notna().mean() > 0.95
    perf = fm.read_performance(p)
    assert perf.period.min() >= 199901 and perf.loan_id.isin(orig.loan_id).mean() > 0.99


def test_index_files_cover_the_crises():
    for item in CFG["market"]["series"]:
        s = md.load_index_csv(str(ROOT / CFG["market"]["folder"] / item["file"]), item["name"])
        assert s.report["first"] <= "2008-01-01" and s.report["last"] >= "2022-12-31", item["name"]
        assert s.report["gaps_over_5_days"] < 5, item["name"]
