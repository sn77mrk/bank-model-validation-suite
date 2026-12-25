"""Writes the validation workbook (Excel with traffic-light colours), REPORT.md, figures and metrics.json."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .validation import Result, pd_windows

FILL = {"green": "C6EFCE", "amber": "FFEB9C", "yellow": "FFEB9C", "red": "FFC7CE", "info": "DDEBF7"}


def _md(df: pd.DataFrame, floatfmt: str = "{:.3f}") -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            cells.append(floatfmt.format(v) if isinstance(v, (float, np.floating)) and not np.isnan(v) else str(v))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def _style_sheet(ws, rag_cols=()):
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for col in ws.columns:
        width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(10, width + 2), 70)
    ws.freeze_panes = "A2"
    header = {c.value: c.column for c in ws[1]}
    for name in rag_cols:
        if name in header:
            for row in ws.iter_rows(min_row=2, min_col=header[name], max_col=header[name]):
                for cell in row:
                    colour = FILL.get(str(cell.value).lower())
                    if colour:
                        cell.fill = PatternFill("solid", fgColor=colour)


def write_excel(res: Result, path: Path):
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        summary = pd.DataFrame(res.rows)[["area", "test", "metric", "value", "criterion", "rag", "note"]]
        summary.to_excel(xw, sheet_name="Summary", index=False)
        pd.DataFrame(res.findings).to_excel(xw, sheet_name="Findings", index=False)
        res.tables["pd_overall"].to_excel(xw, sheet_name="PD calibration", index=False)
        res.tables["pd_by_grade"].to_excel(xw, sheet_name="PD by grade", index=False)
        res.tables["matrix_homogeneity"].to_excel(xw, sheet_name="Transition tests", index=False)
        res.tables["stage_share"].to_excel(xw, sheet_name="Staging", index=False)
        ecl = res.tables["ecl"]
        ecl.T.reset_index().rename(columns={"index": "item", **dict(enumerate(ecl["date"]))}) \
            .to_excel(xw, sheet_name="ECL", index=False)
        res.tables["lgd_segments"].to_excel(xw, sheet_name="LGD", index=False)
        res.tables["lgd_by_quarter"].to_excel(xw, sheet_name="LGD by quarter", index=False)
        res.tables["var"].to_excel(xw, sheet_name="VaR", index=False)
        res.tables["es"].to_excel(xw, sheet_name="ES", index=False)
        for name in ("runoff", "default_rates", "data_sources"):
            if name in res.tables:
                res.tables[name].to_excel(xw, sheet_name=name.replace("_", " ").capitalize(), index=False)
        res.tables["lcr"].to_excel(xw, sheet_name="LCR", index=False)
        res.tables["nii"].to_excel(xw, sheet_name="NII", index=False)
        for ws in xw.sheets.values():
            _style_sheet(ws, rag_cols=("rag", "basel_zone_worst_250d", "severity"))


def _quarter_ticks(ax, book, qs):
    """Calendar labels on a quarter-index axis (real data); synthetic books keep q numbers."""
    if book.labels is None:
        return
    qs = [int(q) for q in qs]
    step = max(1, len(qs) // 8)
    ticks = qs[::step]
    ax.set_xticks(ticks)
    ax.set_xticklabels([book.label(q) for q in ticks], rotation=45, ha="right", fontsize=8)


def figures(book, model, res: Result, out: Path):
    # 1. PD calibration by grade
    t = res.tables["pd_by_grade"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=False)
    for ax, wname in zip(axes, list(pd_windows(book))[1:]):
        a = t[(t.window == wname) & (t.variant == "ttc")].set_index("grade")
        b = t[(t.window == wname) & (t.variant == "pit")].set_index("grade")
        x = np.arange(len(a))
        ax.bar(x - 0.27, a.predicted * 100, 0.27, label="predicted TTC", color="#9ecae1")
        ax.bar(x, b.predicted * 100, 0.27, label="predicted PiT (nowcast)", color="#3182bd")
        ax.bar(x + 0.27, a.observed * 100, 0.27, label="observed", color="#e6550d")
        ax.set_title(wname, fontsize=10)
        ax.set_xlabel("rating grade (0 = best)")
        ax.set_ylabel("12-month default rate, %")
        ax.set_yscale("log")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "pd_calibration.png", dpi=130)
    plt.close(fig)
    # 2. credit cycle nowcast and stage 2 share
    s = res.tables["stage_share"]
    fig, ax = plt.subplots(figsize=(7.5, 4))
    ax.plot(s.q, s.z_true_prev, "k--", label=book.cycle_name)
    ax.plot(s.q, s.z_nowcast, "o-", color="#3182bd", label="model nowcast")
    ax.axvline(book.windows.dev_end + 0.5, color="grey", lw=0.8)
    ax.set_xlabel("quarter")
    _quarter_ticks(ax, book, s.q)
    ax.set_ylabel("credit-cycle value z")
    ax2 = ax.twinx()
    ax2.bar(s.q, s.stage2_share * 100, alpha=0.25, color="#e6550d", label="stage 2 share")
    ax2.set_ylabel("stage 2 share of loans, %")
    ax.legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "cycle_and_staging.png", dpi=130)
    plt.close(fig)
    # 3. LGD by default quarter
    q = res.tables["lgd_by_quarter"]
    fig, ax = plt.subplots(figsize=(7.5, 4))
    ax.plot(q.q, q.realised, "o-", color="#e6550d", label="realised")
    ax.plot(q.q, q.pred, "s--", color="#3182bd", label="segment mean (model)")
    ax.plot(q.q, q.challenger, "^--", color="#31a354", label="downturn-aware challenger")
    ax.set_xlabel("quarter of default (completed workouts only)")
    _quarter_ticks(ax, book, q.q)
    ax.set_ylabel("mean LGD")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "lgd.png", dpi=130)
    plt.close(fig)
    # 4. VaR around the first stress regime of each series
    mk = res.extras["market"]
    fig, axes = plt.subplots(len(mk), 1, figsize=(9, 4 * len(mk)), squeeze=False)
    for ax, (s, fitted) in zip(axes[:, 0], mk):
        r = s.r
        first = next(iter(s.regimes.values()), None)
        if first is not None and np.any(first):
            idx = np.flatnonzero(first)
            lo, hi = max(s.start, idx[0] - 80), min(len(r), idx[-1] + 101)
            rname = next(iter(s.regimes))
        else:
            lo, hi, rname = len(r) - 250, len(r), "last 250 days"
        days = np.arange(lo, hi) if s.dates is None else np.asarray(s.dates)[lo:hi]
        if first is not None and np.any(first[lo:hi]):
            span = np.flatnonzero(first[lo:hi])
            ax.axvspan(days[span[0]], days[span[-1]], color="#fdd0a2", alpha=0.35, lw=0, label=rname)
        ax.plot(days, -r[lo:hi] * 100, color="grey", lw=0.8, label="daily loss")
        for (name, v), c in zip(fitted.items(), ["#e6550d", "#3182bd", "#31a354"]):
            ax.plot(days, v[lo:hi] * 100, color=c, lw=1.1, label=f"VaR 99%: {name}")
            hit = (-r[lo:hi]) > v[lo:hi]
            ax.plot(days[hit], -r[lo:hi][hit] * 100, "x", color=c, ms=7)
        ax.set_title(s.name or "synthetic returns", fontsize=10)
        ax.set_xlabel(f"{'day' if s.dates is None else 'date'} (regime shown: {rname}); crosses mark exceptions")
        ax.set_ylabel("%")
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "var.png", dpi=130)
    plt.close(fig)


def write_markdown(res: Result, path: Path, seed: int, header: str | None = None):
    s = pd.DataFrame(res.rows)
    counts = s.rag.value_counts().to_dict()
    title, intro = ("Validation report (synthetic data)", f"Seed {seed}. Everything is simulated. ") if header is None \
        else ("Validation report (public data)", header.rstrip() + " ")
    lines = [f"# {title}", "",
             f"{intro}Thresholds are the author's assumptions. "
             f"Traffic lights: {counts}.", "", "## Summary of tests", "",
             _md(s[["area", "test", "value", "rag"]]), "", "## Findings log", "",
             _md(pd.DataFrame(res.findings)[["id", "severity", "area", "test", "result", "recommendation"]]) if res.findings else "None.",
             "", "## PD calibration (portfolio level)", "", _md(res.tables["pd_overall"].drop(columns=["z_now"]), "{:.4f}"),
             "", "![PD](pd_calibration.png)", "", "## Credit cycle nowcast and staging", "",
             _md(res.tables["stage_share"], "{:.3f}"), "", "![cycle](cycle_and_staging.png)", "",
             "## ECL", "", _md(res.tables["ecl"].round(3), "{:.3f}"), "", "## LGD", "", _md(res.tables["lgd_segments"], "{:.3f}"),
             "", "![lgd](lgd.png)", "", "## VaR backtests", "", _md(res.tables["var"], "{:.4f}"), "", "![var](var.png)", "",
             "## Expected shortfall backtests (97.5%)", "", _md(res.tables["es"], "{:.3f}"), "",
             "## Liquidity", "", _md(res.tables["lcr"], "{:.2f}"), "",
             _md(res.tables["nii"], "{:.1f}") if len(res.tables["nii"]) else "No interest-rate risk figures.", ""]
    for key, head in (("default_rates", "Observed quarterly default rate (window choice)"), ("data_sources", "Data sources")):
        if key in res.tables:
            lines += [f"## {head}", "", _md(res.tables[key], "{:.3f}"), ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_all(book, model, res: Result, out: Path, seed: int, header: str | None = None):
    out.mkdir(parents=True, exist_ok=True)
    write_excel(res, out / "validation_report.xlsx")
    figures(book, model, res, out)
    write_markdown(res, out / "REPORT.md", seed, header)
    metrics = {"summary": res.rows, "findings": res.findings}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1, default=str), encoding="utf-8")
