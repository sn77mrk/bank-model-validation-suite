import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bmv.ifrs9 import Model  # noqa: E402
from bmv.synth import simulate_book  # noqa: E402


@pytest.fixture(scope="session")
def book():
    return simulate_book(0, orig_per_q=250)


@pytest.fixture(scope="session")
def model(book):
    return Model.fit(book.obs, book.defaults)


RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def pytest_collection_modifyitems(config, items):
    """Skip real-data tests when data/raw/ is missing or empty (always the case in CI)."""
    if RAW.exists() and any(p.is_file() for p in RAW.rglob("*")):
        return
    skip = pytest.mark.skip(reason="no files under data/raw/")
    for item in items:
        if "realdata" in item.keywords:
            item.add_marker(skip)
