"""The validation: independent tests of each component against the out-of-time window, with a traffic light and a
findings log. Thresholds are the author's assumptions for this exercise, not any bank's policy."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats as sps

from . import alm, market
from . import stats as st
from .book import Book
from .ifrs9 import SCENARIOS, Model
from .migrations import K, estimate_matrix
from .synth import simulate_book


def pd_windows(book: Book) -> dict:
    """Name -> start quarter of each 12-month PD window (in-sample control and the two out-of-time windows)."""
    w = book.windows
    return {f"in-sample ({book.span(w.in_sample, w.in_sample + 3)})": w.in_sample,
            f"out-of-time recession ({book.span(w.recession, w.recession + 3)})": w.recession,
            f"out-of-time recovery ({book.span(w.recovery, w.recovery + 3)})": w.recovery}

RHO_TEST = 0.12


@dataclass
class Result:
    rows: list = field(default_factory=list)          # summary traffic lights
    tables: dict = field(default_factory=dict)        # detailed DataFrames
    extras: dict = field(default_factory=dict)        # arrays for figures
    findings: list = field(default_factory=list)

    def add(self, area, test, metric, value, criterion, rag, note=""):
        self.rows.append({"area": area, "test": test, "metric": metric, "value": value, "criterion": criterion,
                          "rag": rag, "note": note})


def _snapshot(book: Book, q: int) -> pd.DataFrame:
    return book.obs[book.obs.q == q].merge(book.loans[["loan_id", "orig_grade"]], on="loan_id")


def _z_now(model: Model, book: Book, q: int) -> float:
    prev = book.obs[book.obs.q == q - 1]
    return model.nowcast_z(prev.grade.to_numpy(), (prev.next_grade == K).to_numpy())


def _window_outcome(book: Book, snap: pd.DataFrame, q: int) -> np.ndarray:
    rem = snap.term.to_numpy() - (snap.q.to_numpy() - snap.orig_q.to_numpy())
    d = book.defaults
    hit = set(d[(d.q >= q) & (d.q <= q + 3)].loan_id.tolist())
    return snap.loan_id.isin(hit).to_numpy(), rem >= 4


def _rag_rank(g: float) -> str:
    return "green" if g >= 0.45 else "amber" if g >= 0.35 else "red"


def run(seed: int = 0, quick: bool = False) -> tuple[Book, Model, Result]:
    """Synthetic run: simulated book, simulated returns, toy balance sheet."""
    book = simulate_book(seed, orig_per_q=300 if quick else 1200)
    return run_book(book, market_seed=seed, alm_seed=seed)


def run_book(book: Book, market_seed: int = 0, alm_seed: int = 0, model_kw: dict | None = None,
             market_series: list | None = None, liquidity=None) -> tuple[Book, Model, Result]:
    """Fit the model on the development window of any `Book` and run every credit test. Market tests run on
    `market_series` (real index returns) or, when None, on the synthetic series of `market_seed`; liquidity tests run
    on published figures (`liquidity`, a pillar3.LiquidityInput) or, when None, on the toy balance sheet."""
    book.validate()
    model = Model.fit(book.obs, book.defaults, dev_end=book.windows.dev_end, **(model_kw or {}))
    res = Result()
    _pd_validation(book, model, res)
    _stability(book, model, res)
    _staging_and_ecl(book, model, res)
    _lgd(book, model, res)
    _market(market_series if market_series is not None else synthetic_market(market_seed), res)
    if liquidity is not None:
        _liquidity_published(liquidity, res)
    else:
        _liquidity(alm_seed, res)
    _findings(res)
    return book, model, res


# ----------------------------------------------------------------------------- PD
def _pd_validation(book, model, res, n_boot=100):
    grade_rows, overall = [], []
    for wname, q in pd_windows(book).items():
        snap = _snapshot(book, q)
        y, ok = _window_outcome(book, snap, q)
        snap, y = snap[ok], y[ok]
        z_now = _z_now(model, book, q)
        preds = {"ttc": model.pd_12m(snap.grade.to_numpy(), None, "ttc"),
                 "pit": model.pd_12m(snap.grade.to_numpy(), z_now, "pit")}
        auc, gini = st.auc_gini(y, snap.grade.to_numpy())
        lo, hi = st.bootstrap_ci(y, snap.grade.to_numpy(), lambda a, b: st.auc_gini(a, b)[1], n_boot=n_boot, seed=q)
        res.add("PD", f"Discrimination (grade ranking) {wname}", "Gini [95% CI]", f"{gini:.3f} [{lo:.3f}, {hi:.3f}]",
                "green >= 0.45, amber >= 0.35", _rag_rank(gini))
        for variant, p in preds.items():
            k, n = int(y.sum()), len(y)
            mean_pd = float(p.mean())
            rate = k / n
            rag = st.calibration_rag(rate, mean_pd, RHO_TEST)
            jl, jh = st.jeffreys_interval(k, n)
            overall.append({"window": wname, "variant": variant, "n": n, "defaults": k, "observed": rate,
                            "predicted": mean_pd, "ratio": rate / mean_pd, "jeffreys_lo": jl, "jeffreys_hi": jh,
                            "binomial_p": st.binomial_pvalue(k, n, mean_pd), "rag": rag, "z_now": z_now})
            g = pd.DataFrame({"grade": snap.grade.to_numpy(), "y": y, "p": p}).groupby("grade").agg(
                n=("y", "size"), defaults=("y", "sum"), observed=("y", "mean"), predicted=("p", "mean")).reset_index()
            g["rag"] = [st.calibration_rag(o, pr, RHO_TEST) if n_ * pr >= 10 else "n/a"   # too few expected defaults to judge
                        for o, pr, n_ in zip(g.observed, g.predicted, g.n)]
            g.insert(0, "variant", variant)
            g.insert(0, "window", wname)
            grade_rows.append(g)
            n_red = int((g.rag == "red").sum())
            res.add("PD", f"12-month PD calibration ({variant.upper()}) {wname}", "observed vs predicted (portfolio)",
                    f"{rate*100:.2f}% vs {mean_pd*100:.2f}% (x{rate/mean_pd:.2f}); {n_red} of {int((g.rag != 'n/a').sum())} grades red",
                    f"worst of: Vasicek rho={RHO_TEST} (green <= 95th, amber <= 99.9th pct) and ratio within x2 (green within 0.75-1.33)", rag)
    res.tables["pd_overall"] = pd.DataFrame(overall)
    res.tables["pd_by_grade"] = pd.concat(grade_rows, ignore_index=True)


def _stability(book, model, res):
    o, w = book.obs, book.windows
    a = o[o.q == w.dev_end].grade.value_counts().reindex(range(K), fill_value=0).to_numpy()
    b = o[o.q == w.psi_compare].grade.value_counts().reindex(range(K), fill_value=0).to_numpy()
    v = st.psi(a, b)
    res.add("PD", f"Population stability of the rating distribution ({book.label(w.dev_end)} vs {book.label(w.psi_compare)})",
            "PSI", f"{v:.3f}",
            "green < 0.10, amber < 0.25", "green" if v < 0.10 else "amber" if v < 0.25 else "red")
    dev = o[o.q <= w.dev_end]
    s0, s1 = w.stress_matrix
    rec = o[(o.q >= s0) & (o.q <= s1)]
    ca, _ = estimate_matrix(dev.grade.to_numpy(), dev.next_grade.to_numpy())
    cb, _ = estimate_matrix(rec.grade.to_numpy(), rec.next_grade.to_numpy())
    rows = st.row_homogeneity(ca, cb)
    t = pd.DataFrame(rows, columns=["grade", "chi2", "dof", "p_value"])
    res.tables["matrix_homogeneity"] = t
    n_rej = int((t.p_value < 0.01).sum())
    res.add("PD", f"Transition matrix stability, development ({book.span(0, w.dev_end)}) vs recession ({book.span(s0, s1)})",
            "rows rejecting equality at 1%", f"{n_rej} of {len(t)}", "green 0, amber <= 2 rows, red more",
            "green" if n_rej == 0 else "amber" if n_rej <= 2 else "red")
    res.extras["P_dev"], res.extras["P_rec"] = model.P, estimate_matrix(rec.grade.to_numpy(), rec.next_grade.to_numpy())[1]


# ----------------------------------------------------------------------------- staging and ECL
def _staging_and_ecl(book, model, res):
    shares = []
    w = book.windows
    for q in range(w.staging_from, book.n_q):
        snap = _snapshot(book, q)
        z = _z_now(model, book, q)
        stg = model.stage(snap, z)
        shares.append({"q": q, "z_nowcast": z, "z_true_prev": float(book.z[q - 1]), "stage2_share": float(np.mean(stg == 2))})
    res.tables["stage_share"] = pd.DataFrame(shares)
    for q in (w.recession, w.recovery):
        snap = _snapshot(book, q)
        y, ok = _window_outcome(book, snap, q)
        stg = model.stage(snap, _z_now(model, book, q))
        s1, s2 = ok & (stg == 1), ok & (stg == 2)
        r1, r2 = y[s1].mean(), y[s2].mean() if s2.any() else float("nan")
        ratio = r2 / r1 if r1 > 0 else float("nan")
        res.add("Staging", f"Stage 2 vs stage 1 realised 12-month default rate (reference {book.label(q)})", "stage 2 / stage 1",
                f"{r2*100:.2f}% vs {r1*100:.2f}% (x{ratio:.1f})", "green >= 3, amber >= 2",
                "green" if ratio >= 3 else "amber" if ratio >= 2 else "red")
    tbl = []
    e0, e1 = w.ecl_dates
    for label, q in ((f"pre-recession ({book.label(e0)})", e0), (f"recession ({book.label(e1)})", e1)):
        snap = _snapshot(book, q)
        z = _z_now(model, book, q)
        stg = model.stage(snap, z)
        base = model.ecl(snap, stg, z)
        row = {"date": label, "z_nowcast": z, "balance": snap.balance.sum(), "stage2_share": float(np.mean(stg == 2)),
               "ECL_total": base.sum(), "coverage_%": 100 * base.sum() / snap.balance.sum(),
               "coverage_stage1_%": 100 * base[stg == 1].sum() / snap.balance[stg == 1].sum(),
               "coverage_stage2_%": 100 * base[stg == 2].sum() / snap.balance[stg == 2].sum() if (stg == 2).any() else np.nan}
        for name in SCENARIOS:
            sc = {name: (SCENARIOS[name][0], 1.0)}
            row[f"ECL_100%_{name}"] = model.ecl(snap, stg, z, sc).sum()
        for ratio in (1.5, 3.0):
            m2 = Model(**{**model.__dict__, "sicr_ratio": ratio})
            s2 = m2.stage(snap, z)
            row[f"ECL_sicr_ratio_{ratio}"] = m2.ecl(snap, s2, z).sum()
            row[f"stage2_share_sicr_ratio_{ratio}"] = float(np.mean(s2 == 2))
        tbl.append(row)
    t = pd.DataFrame(tbl)
    res.tables["ecl"] = t
    jump = t.loc[1, "coverage_%"] / t.loc[0, "coverage_%"]
    res.add("ECL", f"Coverage ratio moves with the cycle ({book.label(e0)} -> {book.label(e1)})", "ECL / balance",
            f"{t.loc[0,'coverage_%']:.2f}% -> {t.loc[1,'coverage_%']:.2f}% (x{jump:.1f})",
            "information; a ratio below 1.3 would mean the model ignores the cycle",
            "green" if jump >= 1.3 else "amber")
    up = t.loc[1, "ECL_100%_downside"] / t.loc[1, "ECL_100%_base"]
    res.add("ECL", f"Scenario sensitivity at {book.label(e1)} (100% downside / 100% base)", "ratio", f"{up:.2f}",
            "information; weights 60 / 25 / 15 are a judgement", "info")


# ----------------------------------------------------------------------------- LGD
def _lgd(book, model, res):
    d, dev_end = book.defaults, book.windows.dev_end
    done = d[d.resolved_q <= book.n_q - 1].copy()     # completed workouts only: no censoring bias
    val = done[done.q > dev_end].copy()               # out-of-time completed workouts
    dev = done[done.resolved_q <= dev_end]
    val["pred"] = val.seg.map(model.lgd_mean).to_numpy()
    val["pred_dt"] = np.clip(val.pred + model.lgd_slope * np.maximum(0.0, -val.z), 0, 1)
    rows = []
    for seg, g in val.groupby("seg"):
        diff = g.lgd.to_numpy() - g.pred.to_numpy()
        se = diff.std(ddof=1) / np.sqrt(len(g))
        diff_dt = g.lgd.to_numpy() - g.pred_dt.to_numpy()
        rows.append({"segment": seg, "n": len(g), "predicted": g.pred.mean(), "challenger": g.pred_dt.mean(),
                     "realised": g.lgd.mean(), "gap_pp": 100 * diff.mean(), "gap_ci_lo_pp": 100 * (diff.mean() - 1.96 * se),
                     "gap_ci_hi_pp": 100 * (diff.mean() + 1.96 * se), "challenger_gap_pp": 100 * diff_dt.mean()})
    seg_t = pd.DataFrame(rows)
    res.tables["lgd_segments"] = seg_t
    res.tables["lgd_by_quarter"] = val.groupby("q").agg(n=("lgd", "size"), realised=("lgd", "mean"), pred=("pred", "mean"),
                                                        challenger=("pred_dt", "mean"), z=("z", "mean")).reset_index()
    gap = 100 * (val.lgd.mean() - val.pred.mean())
    gap_c = 100 * (val.lgd.mean() - val.pred_dt.mean())
    res.add("LGD", "Segment-mean LGD vs realised LGD on completed out-of-time workouts", "realised - predicted (pp)",
            f"{gap:+.1f} pp over {len(val)} defaults", "green |gap| < 3 pp, amber < 6 pp",
            "green" if abs(gap) < 3 else "amber" if abs(gap) < 6 else "red")
    res.add("LGD", "Downturn-aware challenger (segment + slope x negative z)", "realised - predicted (pp)",
            f"{gap_c:+.1f} pp; slope estimated {model.lgd_slope:.3f} per unit of negative z",
            "green |gap| < 3 pp, amber < 6 pp", "green" if abs(gap_c) < 3 else "amber" if abs(gap_c) < 6 else "red",
            "The slope is estimated on a benign development window, so it is weakly identified and understates the downturn effect.")
    rho, p = sps.spearmanr(val.pred_dt, val.lgd)
    res.add("LGD", "Rank correlation of predicted and realised LGD (loan level)", "Spearman [p]", f"{rho:.2f} [{p:.1e}]",
            "information (segment-level model: low rank power is expected)", "green" if rho > 0.2 else "amber")
    dev_gap = 100 * (dev.lgd.mean() - dev.seg.map(model.lgd_mean).mean())
    res.add("LGD", "In-sample check on development workouts", "realised - predicted (pp)", f"{dev_gap:+.2f} pp",
            "must be ~0 by construction", "green" if abs(dev_gap) < 0.5 else "amber")
    res.extras["val_defaults"] = val


# ----------------------------------------------------------------------------- market risk
@dataclass
class MarketSeries:
    """One daily return series to backtest. `regimes` maps a regime name to a boolean mask over the days; days in no
    regime are 'calm'. `dates` is optional (synthetic series are indexed by day number)."""
    name: str
    r: np.ndarray
    regimes: dict
    dates: np.ndarray | None = None
    start: int = 500                       # first backtest day: every model has a full estimation window


def synthetic_market(seed: int) -> list:
    r = market.simulate_returns(seed)
    stress = np.zeros(len(r), dtype=bool)
    stress[2100:2160] = True
    return [MarketSeries("", r, {"stress (days 2100-2159)": stress})]


def _market(series: list, res, models: dict | None = None):
    rows, es_rows = [], []
    for s in series:
        r, start = s.r, s.start
        prefix = f" {s.name}" if s.name else ""
        regimes = {k: np.asarray(m, dtype=bool)[start:] for k, m in s.regimes.items()}
        calm = ~np.any(np.vstack(list(regimes.values())), axis=0) if regimes else np.ones(len(r) - start, dtype=bool)
        sigma = market.ewma_vol(r)
        fitted = {}
        for name, (fvar, fes) in (models or market.MODELS).items():
            v = fvar(r)
            fitted[name] = v
            h = market.exceptions(r, v, start)
            n, x = len(h), int(h.sum())
            _, p_pof = st.kupiec_pof(x, n, 0.01)
            _, p_ind = st.christoffersen_independence(h)
            _, p_cc = st.christoffersen_cc(h, 0.01)
            worst = max(int(h[i:i + 250].sum()) for i in range(0, n - 249))
            zone = st.basel_zone(worst)
            loss = -r[start:][h == 1]
            sev = float(np.mean(loss / v[start:][h == 1])) if x else float("nan")
            rag = "green" if p_cc > 0.05 else "amber" if p_cc > 0.01 else "red"
            row = {"series": s.name or "synthetic", "model": name, "days": n, "exceptions": x, "rate_%": 100 * x / n,
                   "expected": 0.01 * n, "kupiec_p": p_pof, "independence_p": p_ind, "cond_coverage_p": p_cc,
                   "worst_250d_exceptions": worst, "basel_zone_worst_250d": zone, "avg_loss_over_VaR": sev}
            for k, m in {**regimes, "calm": calm}.items():
                row[f"days_{k}"] = int(m.sum())
                row[f"exceptions_{k}"] = int(h[m].sum())
                row[f"rate_%_{k}"] = 100 * float(h[m].mean()) if m.any() else float("nan")
            row["rag"] = rag
            rows.append(row)
            res.add("Market risk", f"99% 1-day VaR backtest{prefix}: {name}", "exceptions (rate); conditional coverage p",
                    f"{x} of {n} ({100*x/n:.2f}%, expected 1.00%); p = {p_cc:.4f}; worst 250d {worst} = {zone}",
                    "green p > 5%, amber p > 1%", rag)
            # expected shortfall 97.5% (the FRTB measure): Acerbi-Szekely Z2 per 250-day block and McNeil-Frey
            v975, es = fvar(r, level=0.975), fes(r)
            L = -r[start:]
            blocks = [(i, min(i + 250, len(L))) for i in range(0, len(L) - 249, 250)]
            z2 = [st.acerbi_szekely_z2(L[a:b], v975[start:][a:b], es[start:][a:b]) for a, b in blocks]
            z2_all = st.acerbi_szekely_z2(L, v975[start:], es[start:])
            mf_mean, mf_p, mf_n = st.mcneil_frey(L, v975[start:], es[start:], sigma[start:])
            worst_z2 = float(min(z2))
            n_red = sum(st.as_zone(z) == "red" for z in z2)
            n_flag = sum(st.as_zone(z) != "green" for z in z2)
            p_blocks = float(sps.binom.sf(n_flag - 1, len(z2), 0.05))    # many blocks: one yellow by chance is normal
            es_rag = "red" if mf_p < 0.01 or n_red > 0 else "amber" if mf_p < 0.05 or p_blocks < 0.05 else "green"
            es_rows.append({"series": s.name or "synthetic", "model": name, "Z2_full_sample": z2_all,
                            "Z2_worst_250d": worst_z2, "blocks": len(z2), "blocks_yellow": sum(st.as_zone(z) == "yellow" for z in z2),
                            "blocks_red": n_red, "mcneil_frey_mean_residual": mf_mean, "mcneil_frey_p": mf_p,
                            "exceedances_97.5": mf_n, "p_yellow_blocks_by_chance": p_blocks, "rag": es_rag})
            res.add("Market risk", f"97.5% ES backtest{prefix}: {name}", "Acerbi-Szekely Z2 (worst 250d); McNeil-Frey p",
                    f"Z2 {z2_all:+.2f} full sample, worst block {worst_z2:+.2f}; {n_flag} of {len(z2)} blocks yellow or red "
                    f"({n_red} red); MF p = {mf_p:.3f}",
                    "red: a 250d block with Z2 <= -1.80 or MF p < 1%; amber: more yellow blocks than chance (binomial p < 5%) "
                    "or MF p < 5%", es_rag)
        res.extras.setdefault("market", []).append((s, fitted))
    res.tables["var"] = pd.DataFrame(rows)
    res.tables["es"] = pd.DataFrame(es_rows)


# ----------------------------------------------------------------------------- liquidity / ALM
def _liquidity(seed, res):
    a, o, i = alm.toy_balance_sheet(seed)
    base = alm.lcr(a, o, i)
    stress_o = {k: v * (1.5 if k.startswith("retail") else 1.0) for k, v in o.items()}
    stress_a = {"L1": a["L1"], "L2A": a["L2A"] * 0.9, "L2B": a["L2B"] * 0.8}
    stressed = alm.lcr(stress_a, stress_o, i)
    rows = [{"case": "base", **base.__dict__}, {"case": "stress: retail run-off x1.5, L2 prices -10% / -20%", **stressed.__dict__}]
    res.tables["lcr"] = pd.DataFrame(rows)

    def rag(x):
        return "green" if x >= 1.2 else "amber" if x >= 1.0 else "red"

    res.add("Liquidity", "Liquidity Coverage Ratio, base", "HQLA / net 30-day outflows", f"{base.ratio*100:.0f}%",
            "regulatory minimum 100%; internal buffer 120%", rag(base.ratio))
    res.add("Liquidity", "Liquidity Coverage Ratio, stress", "HQLA / net 30-day outflows", f"{stressed.ratio*100:.0f}%",
            "regulatory minimum 100%; internal buffer 120%", rag(stressed.ratio))
    cap_ok = (base.hqla <= base.hqla_l1 + base.hqla_l2a * 0.85 + base.hqla_l2b * 0.75 + 1e-9) and \
             (base.hqla - base.hqla_l1) / base.hqla <= 0.40 + 1e-9
    res.add("Liquidity", "Recomputation: level 2 share of HQLA at most 40%", "share", f"{(base.hqla-base.hqla_l1)/base.hqla*100:.1f}%",
            "<= 40% and HQLA never above haircut-adjusted assets", "green" if cap_ok else "red")
    up, dn = alm.delta_nii(0.02), alm.delta_nii(-0.02)
    res.tables["nii"] = pd.DataFrame({"shock_bp": [200, -200], "delta_NII": [up, dn]})
    res.add("Interest-rate risk", "Repricing-gap change in 12-month NII for a parallel +/-200 bp shock", "delta NII (currency units)",
            f"{up:+.0f} / {dn:+.0f}", "information: liability-sensitive balance sheet (loss when rates rise)", "info")


def _liquidity_published(liq, res):
    """Sanity comparison against one bank's published LIQ1 / IRRBB1 figures. This recomputes the ratio from the
    published aggregates; it cannot reproduce or validate the bank's own balance sheet."""
    from .data import pillar3 as p3
    probs = p3.check_liq1(liq.liq1)
    res.add("Liquidity", "Transcription check: LIQ1 rows add up to the template totals", "problems found",
            "none" if not probs else "; ".join(probs), "green when the template's own arithmetic holds",
            "green" if not probs else "red")
    published = float(liq.liq1.weighted["23"]) / 100.0
    base = p3.recompute_lcr(liq.liq1)
    gap = 100 * (base["lcr"] - published)
    res.add("Liquidity", f"Recomputed LCR vs published ({liq.source})", "HQLA / net outflows from the template rows",
            f"{base['lcr']*100:.0f}% recomputed vs {published*100:.0f}% published ({gap:+.1f} pp)",
            "green within 5 pp (averages of month-end values: an exact match is not expected), amber within 15 pp",
            "green" if abs(gap) < 5 else "amber" if abs(gap) < 15 else "red",
            "A consistency check of the method on public aggregates; it does not validate the bank.")
    stressed = p3.recompute_lcr(liq.liq1, retail_mult=1.5, wholesale_mult=1.25, hqla_haircut=0.05)
    res.add("Liquidity", "LCR under my stress (retail run-off x1.5, wholesale x1.25, HQLA -5%)", "recomputed LCR",
            f"{stressed['lcr']*100:.0f}%", "regulatory minimum 100%; internal buffer 120% (my assumption)",
            "green" if stressed["lcr"] >= 1.2 else "amber" if stressed["lcr"] >= 1.0 else "red")
    run = p3.implied_runoff(liq.liq1)
    res.tables["runoff"] = run
    if len(run):
        off = run[~run.within_basel_range]
        res.add("Liquidity", "Implied run-off rates (weighted / unweighted) inside the Basel III ranges", "rows outside",
                f"{len(off)} of {len(run)}" + (f": {', '.join(off.item)}" if len(off) else ""),
                "information: rates outside the range point to a transcription error or a national option",
                "green" if off.empty else "amber")
    rows = [{"case": "published (row 23)", "lcr": published}, {"case": "recomputed", **base},
            {"case": "stress: retail x1.5, wholesale x1.25, HQLA -5%", **stressed}]
    if liq.sector_lcr is not None and len(liq.sector_lcr):
        last = liq.sector_lcr.iloc[-1]
        rows.append({"case": f"banking sector, KNF ({last['date']})", "lcr": float(last["lcr_percent"]) / 100})
        res.add("Liquidity", "Bank LCR compared with the Polish banking-sector LCR (KNF)", "published bank vs sector",
                f"{published*100:.0f}% vs {float(last['lcr_percent']):.0f}%", "information", "info")
    res.tables["lcr"] = pd.DataFrame(rows)
    if liq.irrbb is not None:
        irr, tier1 = liq.irrbb
        o = p3.outlier_tests(irr, tier1)
        res.tables["nii"] = irr
        res.add("Interest-rate risk", "Supervisory outlier test on published delta EVE", "worst decline / Tier 1",
                f"{o['eve_share_tier1']*100:.1f}% ({o['eve_scenario']})", f"EBA outlier threshold {p3.SOT_EVE:.0%} of Tier 1",
                "red" if o["eve_share_tier1"] > p3.SOT_EVE else "amber" if o["eve_share_tier1"] > 0.8 * p3.SOT_EVE else "green")
        res.add("Interest-rate risk", "Supervisory outlier test on published delta NII", "worst decline / Tier 1",
                f"{o['nii_share_tier1']*100:.1f}%", f"EBA large-decline threshold {p3.SOT_NII:.0%} of Tier 1",
                "red" if o["nii_share_tier1"] > p3.SOT_NII else "green")
    else:
        res.tables["nii"] = pd.DataFrame()


# ----------------------------------------------------------------------------- findings
RECOMMEND = {
    "PD": "Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time "
          "overlay; document the lag of the credit-cycle nowcast.",
    "Staging": "Review the significant-increase-in-credit-risk thresholds and keep monitoring the stage 2 default-rate ratio.",
    "ECL": "Keep scenario weights under annual review with a documented rationale.",
    "LGD": "Add a downturn component to LGD (or a floor from a downturn period) and re-estimate when more workouts complete.",
    "Market risk": "Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change.",
    "Liquidity": "Review buffers and the run-off assumptions in stress.",
    "Interest-rate risk": "Add an economic value of equity view and basis risk to the gap analysis.",
}


def _findings(res: Result):
    n = 0
    for r in res.rows:
        if r["rag"] in ("red", "amber"):
            n += 1
            sev = "High" if r["rag"] == "red" else "Medium"
            res.findings.append({"id": f"F{n:02d}", "severity": sev, "area": r["area"], "test": r["test"],
                                 "result": r["value"], "recommendation": RECOMMEND.get(r["area"], "Review."),
                                 "status": "Open"})
