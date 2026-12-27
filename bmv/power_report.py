"""Writes the study of the tests themselves: POWER.md, two CSV files and one figure."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .power import RHO_ASSUMED, YEARS
from .synth import RHO_TRUE

INK, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e4e4e4"
SERIES = ("#257de0", "#f47230", "#00b894")          # blue, orange, aqua


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _pick(s: pd.DataFrame, **where) -> pd.DataFrame:
    for k, v in where.items():
        s = s[s[k] == v]
    return s


def _table(head: list, rows: list) -> list:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in rows] + [""]


def _axes(ax, title, xlabel, ylabel=None):
    ax.set_title(title, fontsize=10, color=INK, loc="left")
    ax.set_xlabel(xlabel, fontsize=9, color=MUTED)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9, color=MUTED)
    ax.set_ylim(0, 105)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def figure(s: pd.DataFrame, hist: pd.DataFrame, path: Path):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.1), sharey=True)
    ax = axes[0]
    for (world, label), c in zip((("no cycle", "no credit cycle"), ("cycle", "credit cycle, rho = 0.15")), SERIES):
        d = _pick(s, world=world, test="PD calibration TTC")
        ax.plot(d.severity, 100 * d.red, "o-", color=c, lw=2, ms=7, clip_on=False, label=label)
    d = _pick(s, world="cycle", test="PD calibration TTC", severity=1.0).iloc[0]
    ax.annotate(f"false alarms: {100 * d.red:.0f}%", (1.0, 100 * d.red), xytext=(1.0, 100 * d.red + 9), fontsize=8, color=INK)
    _axes(ax, "One-year PD calibration light", "true PD / model PD (1 = correct model)", "red lights, % of simulated worlds")
    ax.legend(fontsize=8, frameon=False, loc="upper left", labelcolor=INK)
    ax = axes[1]
    for f, c in zip((1.0, 2.0, 3.0), SERIES):
        d = _pick(hist, factor=f)
        ax.plot(range(len(d)), 100 * d.rejected, "o-", color=c, lw=2, ms=7, clip_on=False,
                label="correct model" if f == 1 else f"PD understated x{f:g}")
    ax.set_xticks(range(len(YEARS)), [str(y) for y in YEARS])
    _axes(ax, "Cycle-aware test on the average default rate", "years of default history")
    ax.legend(fontsize=8, frameon=False, loc="upper left", labelcolor=INK)
    ax = axes[2]
    for (test, label), c in zip((("VaR 99% conditional coverage", "VaR backtest"),
                                 ("ES 97.5% (Z2 + McNeil-Frey)", "ES backtest")), SERIES):
        d = _pick(s, area="market", test=test, defect="only ES too low", severity=0.20)
        ax.plot(range(len(d)), 100 * d.flag, "o-", color=c, lw=2, ms=7, clip_on=False, label=label)
    ax.set_xticks(range(len(d)), [str(x) for x in d.days])
    _axes(ax, "Tail losses 20% too low, VaR correct (red or amber)", "days in the backtest")
    ax.legend(fontsize=8, frameon=False, loc="center right", labelcolor=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def write_power(s: pd.DataFrame, hist: pd.DataFrame, raw: pd.DataFrame, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    s.round(4).to_csv(out / "lights.csv", index=False)
    hist.round(4).to_csv(out / "pd_history.csv", index=False)
    figure(s, hist, out / "power.png")

    def cell(d):
        return f"{_pct(d.red)} / {_pct(d.flag)}"

    n_c, n_m = int(s[s.area == "credit"].n.max()), int(s[s.area == "market"].n.max())
    null = raw[(raw.world == "cycle") & (raw.test == "PD calibration TTC") & (raw.severity == 1.0) & (raw.rag == "red")]
    over = f"{100 * (null.ratio < 1).mean():.0f}%" if len(null) else "n/a"
    lines = ["# How reliable are the validation tests?", "",
             "Written by `scripts/run_power.py`. All worlds are simulated. Every cell is **red / red or amber**, the share of",
             f"simulated worlds in which the light came up: {n_c} credit worlds and {n_m} return series per cell",
             "(95% intervals in `lights.csv`). In the rows and columns marked *correct model* the suite is given the simulator's own",
             "parameters, so every red light there is a false alarm.", "", "![power](power.png)", "",
             "## False alarms: lights on a correct model", ""]
    rows = []
    for test in s[s.area == "credit"].test.unique():
        cells = []
        for world in ("no cycle", "weak cycle", "cycle"):
            d = _pick(s, world=world, test=test)
            cells.append(cell(d[d.severity == d.severity.min()].iloc[0]) if len(d) else "not run")
        rows.append([test, *cells])
    lines += _table(["credit test", "no cycle (rho 0)", "weak cycle (rho 0.05)", f"cycle (rho {RHO_TRUE})"], rows)
    lines += [f"Of the red TTC lights on the correct model in the `cycle` world, {over} come from a *good* year: the default rate is",
              "below half of the PD, which the two-sided factor-2 materiality rule also calls red.", "",
              "## Power: PD understated, one 12-month window", ""]
    rows = []
    for world in ("no cycle", "cycle"):
        for test in ("PD calibration TTC", "PD calibration PIT", "PD calibration, cycle-aware (challenger)"):
            rows.append([world, test, *[cell(r) for r in _pick(s, world=world, test=test).itertuples()]])
    lines += _table(["world", "test", "correct model", "x1.5", "x2", "x3"], rows)
    lines += ["## Power: PD understated, by years of history", "",
              "Cycle-aware test on the average default rate of consecutive years (two-sided 95%; large portfolio with a constant grade",
              f"mix; the validator assumes rho = {RHO_ASSUMED}, the truth is {RHO_TRUE}, so the first row is slightly above 5%).", ""]
    piv = hist.pivot(index="factor", columns="years", values="rejected")
    lines += _table(["true PD / model PD", *[f"{y} y" for y in piv.columns]],
                    [["1 (correct model)" if f == 1 else f"{f:g}", *[_pct(v) for v in r]] for f, r in zip(piv.index, piv.to_numpy())])
    lines += ["## Power: ranking and LGD (`cycle` world)", ""]
    g, d = _pick(s, test="Discrimination (Gini)"), _pick(s, test="LGD gap (downturn model)")
    lines += _table(["grades replaced by random ones", *[f"{100 * x:.0f}%" for x in g.severity]], [["Gini light", *[cell(r) for r in g.itertuples()]]])
    lines += _table(["LGD understated by", *[f"{100 * x:.0f} pp" for x in d.severity]], [["LGD gap light", *[cell(r) for r in d.itertuples()]]])
    lines += ["## Market risk: false alarms and power by backtest length", "",
              "Forecasts use the true volatility and the true Student-t tail, multiplied by (1 - cut).", ""]
    for defect in ("VaR and ES too low", "only ES too low"):
        m = _pick(s, area="market", defect=defect)
        rows = [[test, str(days), *[cell(r) for r in q.itertuples()]] for (test, days), q in m.groupby(["test", "days"], sort=False)]
        lines += [f"**{defect}**", ""] + _table(["test", "days", "correct model", "cut 10%", "cut 20%", "cut 30%"], rows)
    lines += ["The Basel light has a known false-alarm rate that checks the harness: P(5 or more exceptions in 250 days at 1%) = 10.8%.", "",
              "## Limits of this study", "",
              "- The rates hold for these simulated worlds: about 3,800 loans per window, an AR(1) cycle with quarterly persistence 0.6, one",
              "  asset correlation for all grades. With a different cycle the numbers move.",
              "- 'Correct model' means correct parameters. Real models are never exactly right, so on real data a red light is not",
              "  automatically one of these false alarms.",
              "- PSI and the transition-matrix test are studied for false alarms only. Staging, ECL sensitivity and liquidity are not covered.",
              "- The cycle-aware test is a challenger. It does not drive any light in the validation report.", ""]
    (out / "POWER.md").write_text("\n".join(lines), encoding="utf-8")
