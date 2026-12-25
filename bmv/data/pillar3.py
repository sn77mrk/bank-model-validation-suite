"""Published liquidity and interest-rate risk figures (one bank's Pillar 3 disclosure, optionally a KNF sector file)
transcribed by hand into small CSV files. The PDFs are not parsed automatically: layouts differ between banks and
years, and a hand transcription with a checksum (the template's own totals) is easier to audit.

data/raw/alm/liq1.csv      EU LIQ1 (quantitative LCR template), columns: row,item,unweighted,weighted
                           rows as numbered in the template: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
                           17, 18, 19, EU-19a, EU-19b, 20, 21, 22, 23 (unweighted may be empty where the template has none)
data/raw/alm/irrbb1.csv    EU IRRBB1, columns: scenario,delta_eve,delta_nii (negative = loss), plus one row
                           scenario=tier1 with Tier 1 capital in delta_eve
data/raw/alm/knf_lcr.csv   optional, columns: date,lcr_percent (banking-sector LCR from the KNF monthly data)

Important: LIQ1 shows averages of 12 month-end values, and row 23 is the average of the 12 monthly ratios, which is
not the ratio of the averages. A recomputation can therefore differ from the published LCR by a few points even
when every figure is transcribed correctly.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

OUTFLOW_ROWS = {"2": "retail deposits", "5": "unsecured wholesale funding", "9": "secured wholesale funding",
                "10": "additional requirements", "14": "other contractual funding obligations",
                "15": "other contingent funding obligations"}
INFLOW_ROWS = {"17": "secured lending", "18": "inflows from fully performing exposures", "19": "other cash inflows"}
COMPONENTS = {"2": ["3", "4"], "5": ["6", "7", "8"], "10": ["11", "12", "13"]}    # sub-rows that add up to a row
BASEL_RUNOFF = {"3": (0.03, 0.05), "4": (0.10, 0.20), "6": (0.05, 0.25), "7": (0.20, 1.00), "8": (1.00, 1.00)}
REQUIRED = ["1", "2", "5", "9", "10", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23"]
SOT_EVE = 0.15        # EBA supervisory outlier test: decline in EVE above 15% of Tier 1
SOT_NII = 0.05        # EBA supervisory outlier test: large decline in NII, 5% of Tier 1


@dataclass
class LiquidityInput:
    liq1: pd.DataFrame
    irrbb: pd.DataFrame | None
    sector_lcr: pd.DataFrame | None
    source: str


def read_liq1(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"row": str})
    df["row"] = df["row"].str.strip()
    missing = [r for r in REQUIRED if r not in set(df.row)]
    if missing:
        raise ValueError(f"{path}: LIQ1 rows {missing} are missing")
    if df.row.duplicated().any():
        raise ValueError(f"{path}: duplicate rows")
    for c in ("unweighted", "weighted"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.set_index("row")


def check_liq1(liq1: pd.DataFrame, tol: float = 0.005) -> list[str]:
    """Problems found by the template's own arithmetic (transcription errors). Empty list = consistent."""
    w = liq1.weighted
    probs = []
    for total, parts in COMPONENTS.items():
        if all(p in w.index for p in parts) and not np.isnan(w[total]):
            s = w[parts].sum()
            if abs(s - w[total]) > tol * max(abs(w[total]), 1):
                probs.append(f"row {total} weighted {w[total]:,.0f} != sum of rows {parts} {s:,.0f}")
    out = w[list(OUTFLOW_ROWS)].sum()
    if abs(out - w["16"]) > tol * w["16"]:
        probs.append(f"total outflows (row 16) {w['16']:,.0f} != sum of outflow rows {out:,.0f}")
    adj = sum(w.get(r, 0.0) if not np.isnan(w.get(r, np.nan)) else 0.0 for r in ("EU-19a", "EU-19b"))
    inn = w[list(INFLOW_ROWS)].sum() - adj
    if abs(inn - w["20"]) > tol * max(w["20"], 1):
        probs.append(f"total inflows (row 20) {w['20']:,.0f} != rows 17+18+19 minus EU-19a/b {inn:,.0f}")
    return probs


def recompute_lcr(liq1: pd.DataFrame, retail_mult: float = 1.0, wholesale_mult: float = 1.0,
                  hqla_haircut: float = 0.0, inflow_cap: float = 0.75) -> dict:
    """LCR from the template's weighted rows with the 75% inflow cap; multipliers apply a stress to the run-off rates."""
    w = liq1.weighted
    out = (w["2"] * retail_mult + w["5"] * wholesale_mult + w["9"] + w["10"] + w["14"] + w["15"])
    inflows = w["20"]
    net = out - min(inflows, inflow_cap * out)
    hqla = w["21"] * (1.0 - hqla_haircut)
    return {"hqla": hqla, "outflows": out, "inflows": inflows, "net_outflows": net, "lcr": hqla / net}


def implied_runoff(liq1: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r, (lo, hi) in BASEL_RUNOFF.items():
        if r in liq1.index and liq1.unweighted.get(r, 0) > 0:
            rate = liq1.weighted[r] / liq1.unweighted[r]
            rows.append({"row": r, "item": liq1.item[r], "implied_runoff": rate, "basel_min": lo, "basel_max": hi,
                         "within_basel_range": bool(lo - 1e-3 <= rate <= hi + 1e-3)})
    return pd.DataFrame(rows)


def read_irrbb(path: str) -> tuple[pd.DataFrame, float]:
    df = pd.read_csv(path)
    df["scenario"] = df.scenario.str.strip()
    t1 = df.loc[df.scenario.str.lower() == "tier1", "delta_eve"]
    if t1.empty:
        raise ValueError(f"{path}: add a row scenario=tier1 with Tier 1 capital in delta_eve")
    return df[df.scenario.str.lower() != "tier1"].reset_index(drop=True), float(t1.iloc[0])


def outlier_tests(irrbb: pd.DataFrame, tier1: float) -> dict:
    worst_eve = float(irrbb.delta_eve.min())
    worst_nii = float(irrbb.delta_nii.dropna().min()) if irrbb.delta_nii.notna().any() else float("nan")
    return {"worst_delta_eve": worst_eve, "eve_scenario": irrbb.scenario[irrbb.delta_eve.idxmin()],
            "eve_share_tier1": -worst_eve / tier1, "worst_delta_nii": worst_nii, "nii_share_tier1": -worst_nii / tier1,
            "tier1": tier1}
