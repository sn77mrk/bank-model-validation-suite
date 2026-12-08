"""The data contract between a data source (synthetic simulator or a real-data loader) and the model / validation.

Every source builds a `Book`: a loan x quarter panel with integer quarter indices 0..n_q-1, one row per default and
a set of `Windows` that say which quarters are development, in-sample control and out-of-time validation.
The validation code never looks at calendar dates; labels are only used to name tests and figures.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

OBS_COLUMNS = ["loan_id", "q", "grade", "next_grade", "balance", "orig_q", "term", "rate", "seg", "dpd30"]
LOAN_COLUMNS = ["loan_id", "orig_q", "term", "b0", "rate", "seg", "orig_grade"]
DEFAULT_COLUMNS = ["loan_id", "q", "ead", "seg", "z", "lgd", "grade", "resolved_q"]


@dataclass(frozen=True)
class Windows:
    """Quarter indices of the validation design. Each PD window starts at its quarter and covers 4 quarters
    (a 12-month outcome), so every window must end at least 3 quarters before the last observed quarter."""
    dev_end: int = 15                    # last quarter of the development window (model fitted on q <= dev_end)
    in_sample: int = 12                  # in-sample control window start (inside the development window)
    recession: int = 16                  # first out-of-time window (stress)
    recovery: int = 20                   # second out-of-time window
    stress_matrix: tuple = (17, 20)      # quarters whose transitions are compared with the development matrix
    psi_compare: int = 19                # rating distribution compared with the one at dev_end
    staging_from: int = 12               # stage 2 share is tracked from this quarter to the end
    ecl_dates: tuple = (15, 19)          # reference dates for the ECL table (before / during stress)

    @classmethod
    def from_key_quarters(cls, dev_end: int, recession: int, recovery: int) -> "Windows":
        """The full design from three quarters, with the same relative layout as the synthetic default
        (in-sample control = last 4 development quarters, stress matrix and PSI inside the first stress year)."""
        return cls(dev_end=dev_end, in_sample=dev_end - 3, recession=recession, recovery=recovery,
                   stress_matrix=(recession + 1, recession + 4), psi_compare=recession + 3, staging_from=dev_end - 3,
                   ecl_dates=(dev_end, recession + 3))

    def check(self, n_q: int) -> None:
        if not (0 <= self.in_sample <= self.dev_end - 3):
            raise ValueError("in-sample window must lie inside the development window")
        if not (self.dev_end < self.recession <= self.recovery <= n_q - 4):
            raise ValueError("out-of-time windows must start after dev_end and leave 4 quarters of outcome")


@dataclass
class Book:
    obs: pd.DataFrame        # one row per performing loan-quarter (OBS_COLUMNS)
    loans: pd.DataFrame      # one row per loan (LOAN_COLUMNS)
    defaults: pd.DataFrame   # one row per default (DEFAULT_COLUMNS); lgd is NaN and resolved_q is inf until the
                             # workout is complete
    z: np.ndarray            # credit-cycle series for quarters 0..n_q-1: the hidden truth (synthetic) or a macro proxy
    n_q: int
    windows: Windows = field(default_factory=Windows)
    labels: list | None = None           # calendar label per quarter index (real data), None for synthetic
    source: str = "synthetic"
    cycle_name: str = "true credit cycle (hidden from the model)"

    def label(self, q: int) -> str:
        return f"q{q}" if self.labels is None else str(self.labels[q])

    def span(self, a: int, b: int) -> str:
        return f"q{a}-{b}" if self.labels is None else f"{self.labels[a]}-{self.labels[b]}"

    def validate(self) -> None:
        """Fail loudly when a source breaks the contract."""
        for name, df, cols in (("obs", self.obs, OBS_COLUMNS), ("loans", self.loans, LOAN_COLUMNS),
                               ("defaults", self.defaults, DEFAULT_COLUMNS)):
            missing = set(cols) - set(df.columns)
            if missing:
                raise ValueError(f"Book.{name} is missing columns {sorted(missing)}")
        if len(self.z) != self.n_q:
            raise ValueError("z must have one value per quarter")
        if self.labels is not None and len(self.labels) != self.n_q:
            raise ValueError("labels must have one value per quarter")
        if self.obs.q.min() < 0 or self.obs.q.max() >= self.n_q:
            raise ValueError("quarter indices must lie in 0..n_q-1")
        self.windows.check(self.n_q)
