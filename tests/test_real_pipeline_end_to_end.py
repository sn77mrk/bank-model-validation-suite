"""The whole real-data pipeline (scripts/run_real.py) on FAKE files in the real layouts. Runs offline in CI."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from fake_public_data import write_all  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def fake(tmp_path_factory):
    root = tmp_path_factory.mktemp("fake")
    return write_all(root), root


def _run(cfg, out):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "run_real.py"), "--config", str(cfg), "--out", str(out)],
                          capture_output=True, text=True, timeout=600)


def test_first_run_stops_and_suggests_windows(fake):
    cfg, root = fake
    p = _run(cfg, root / "out1")
    assert p.returncode == 2, p.stderr
    assert "Suggested windows" in p.stdout
    assert (root / "out1" / "default_rate_series.csv").exists()


def test_full_run_writes_aggregate_results_only(fake):
    cfg, root = fake
    text = cfg.read_text().replace("dev_end: TBD", "dev_end: 2007Q1").replace("recession: TBD", "recession: 2007Q2") \
        .replace("recovery: TBD", "recovery: 2010Q4")
    cfg2 = root / "config_set.yml"
    cfg2.write_text(text)
    out = root / "out2"
    p = _run(cfg2, out)
    assert p.returncode == 0, p.stderr[-3000:]
    for f in ("REPORT.md", "validation_report.xlsx", "metrics.json", "run_info.json", "var.png", "pd_calibration.png"):
        assert (out / f).stat().st_size > 0
    m = json.loads((out / "metrics.json").read_text())
    tests = {r["test"] for r in m["summary"]}
    assert "12-month PD calibration (TTC) out-of-time recession (2007Q2-2008Q1)" in tests
    assert any(t.startswith("97.5% ES backtest Fake index B") for t in tests)
    assert "Recomputed LCR vs published (fake bank (test))" in tests
    # nothing loan-level leaves the run: no loan identifiers in any text output
    for f in out.iterdir():
        if f.suffix in (".md", ".json", ".csv"):
            assert "F2000" not in f.read_text(), f.name
    # deterministic for a fixed sample
    p2 = _run(cfg2, root / "out3")
    assert p2.returncode == 0
    assert (root / "out3" / "metrics.json").read_text() == (out / "metrics.json").read_text()
