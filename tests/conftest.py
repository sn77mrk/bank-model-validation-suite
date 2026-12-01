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
