"""Liquidity and interest-rate risk on a toy balance sheet: Basel III Liquidity Coverage Ratio and a repricing-gap
estimate of the change in net interest income (NII) for a parallel rate shock. The run-off and inflow rates are the
Basel III standard rates for a few categories; the balance sheet is invented."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

HAIRCUT = {"L1": 0.0, "L2A": 0.15, "L2B": 0.25}          # L2B shown with the RMBS haircut
OUTFLOW = {                                              # category -> run-off rate
    "retail_stable": 0.05, "retail_less_stable": 0.10,
    "wholesale_operational": 0.25, "wholesale_non_financial": 0.40,
    "wholesale_financial": 1.00, "undrawn_credit_lines": 0.10,
}
INFLOW = {"performing_loans": 0.50, "financial_deposits": 1.00}
INFLOW_CAP = 0.75


@dataclass
class LCR:
    hqla_l1: float
    hqla_l2a: float
    hqla_l2b: float
    hqla: float
    outflows: float
    inflows: float
    net_outflows: float
    ratio: float


def hqla_after_caps(l1: float, l2a: float, l2b: float) -> float:
    """Basel III LCR HQLA with haircuts and the caps: level 2 at most 40% of HQLA, level 2B at most 15%.
    HQLA = L1 + L2A + L2B - Adj15 - Adj40 (Basel III LCR, Annex 1), amounts after haircuts."""
    a, b = l2a * (1 - HAIRCUT["L2A"]), l2b * (1 - HAIRCUT["L2B"])
    adj15 = max(b - 15.0 / 85.0 * (l1 + a), b - 15.0 / 60.0 * l1, 0.0)
    adj40 = max(a + b - adj15 - 2.0 / 3.0 * l1, 0.0)
    return float(l1 + a + b - adj15 - adj40)


def lcr(assets: dict, outflow_base: dict, inflow_base: dict) -> LCR:
    hq = hqla_after_caps(assets.get("L1", 0.0), assets.get("L2A", 0.0), assets.get("L2B", 0.0))
    out = float(sum(outflow_base.get(k, 0.0) * r for k, r in OUTFLOW.items()))
    inn = float(sum(inflow_base.get(k, 0.0) * r for k, r in INFLOW.items()))
    net = out - min(inn, INFLOW_CAP * out)
    return LCR(assets.get("L1", 0.0), assets.get("L2A", 0.0), assets.get("L2B", 0.0), hq, out, inn, net,
               float(hq / net) if net > 0 else float("inf"))


def toy_balance_sheet(seed: int = 0):
    rng = np.random.default_rng(seed)
    assets = {"L1": 450 * rng.uniform(0.9, 1.1), "L2A": 250 * rng.uniform(0.9, 1.1), "L2B": 120 * rng.uniform(0.9, 1.1)}
    outflows = {"retail_stable": 3500, "retail_less_stable": 2200, "wholesale_operational": 600,
                "wholesale_non_financial": 800, "wholesale_financial": 250, "undrawn_credit_lines": 900}
    outflows = {k: v * rng.uniform(0.95, 1.05) for k, v in outflows.items()}
    inflows = {"performing_loans": 1100 * rng.uniform(0.95, 1.05), "financial_deposits": 80.0}
    return assets, outflows, inflows


# repricing gap: (bucket upper bound in years, rate-sensitive assets, rate-sensitive liabilities)
GAP_BUCKETS = [(1 / 12, 1200.0, 2600.0), (3 / 12, 900.0, 1800.0), (6 / 12, 1100.0, 1200.0),
               (1.0, 1500.0, 900.0), (5.0, 4200.0, 1400.0)]


def delta_nii(shock: float, buckets=GAP_BUCKETS) -> float:
    """Change in 12-month NII for a parallel shock: each bucket's gap earns/pays the shock for the part of the year
    left after it reprices (mid-point convention). Buckets that reprice after one year do not contribute."""
    total, lo = 0.0, 0.0
    for hi, a, liab in buckets:
        if lo >= 1.0:
            break
        mid = (lo + min(hi, 1.0)) / 2.0
        total += (a - liab) * shock * (1.0 - mid)
        lo = hi
    return float(total)
