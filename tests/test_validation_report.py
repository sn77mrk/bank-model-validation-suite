import json

import openpyxl
import pytest

from bmv.report import write_all
from bmv.validation import run


@pytest.fixture(scope="module")
def result():
    return run(0, quick=True)


def test_rows_have_valid_lights_and_findings_come_from_red_or_amber(result):
    _, _, res = result
    assert {r["rag"] for r in res.rows} <= {"green", "amber", "red", "info"}
    bad = [r for r in res.rows if r["rag"] in ("red", "amber")]
    assert len(res.findings) == len(bad)
    assert {f["severity"] for f in res.findings} <= {"High", "Medium"}


def test_the_planted_flaws_are_found(result):
    _, _, res = result
    by = {r["test"]: r["rag"] for r in res.rows}
    assert by["12-month PD calibration (TTC) out-of-time recession (q16-19)"] == "red"
    assert by["Segment-mean LGD vs realised LGD on completed out-of-time workouts"] == "red"
    var = {r["test"]: r["rag"] for r in res.rows if r["area"] == "Market risk"}
    assert var["99% 1-day VaR backtest: historical simulation (250d)"] == "red"
    assert var["99% 1-day VaR backtest: filtered historical simulation"] == "green"


def test_no_false_alarm_in_sample(result):
    _, _, res = result
    by = {r["test"]: r["rag"] for r in res.rows}
    assert by["In-sample check on development workouts"] == "green"
    assert by["12-month PD calibration (PIT) in-sample (q12-15)"] in ("green", "amber")


def test_validation_is_deterministic():
    a = run(0, quick=True)[2]
    b = run(0, quick=True)[2]
    assert [(r["test"], r["value"], r["rag"]) for r in a.rows] == [(r["test"], r["value"], r["rag"]) for r in b.rows]


def test_report_files_are_written(result, tmp_path):
    book, model, res = result
    write_all(book, model, res, tmp_path, 0)
    for f in ("validation_report.xlsx", "REPORT.md", "metrics.json", "pd_calibration.png", "var.png", "lgd.png",
              "cycle_and_staging.png"):
        assert (tmp_path / f).stat().st_size > 0
    wb = openpyxl.load_workbook(tmp_path / "validation_report.xlsx")
    assert {"Summary", "Findings", "PD calibration", "LGD", "VaR", "ES", "LCR"} <= set(wb.sheetnames)
    ws = wb["Summary"]
    header = {c.value: c.column for c in ws[1]}
    colours = {ws.cell(r, header["rag"]).fill.fgColor.rgb[-6:] for r in range(2, ws.max_row + 1)}
    assert colours & {"FFC7CE", "C6EFCE"}
    assert "Findings log" in (tmp_path / "REPORT.md").read_text()
    assert len(json.loads((tmp_path / "metrics.json").read_text())["summary"]) == len(res.rows)
