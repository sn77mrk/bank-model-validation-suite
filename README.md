# bank-model-validation-suite

**Independent validation of bank risk models on synthetic data**: an IFRS 9 expected credit loss model for a lease book
(PD term structure, staging, LGD, EAD, scenarios), three VaR models with backtests, and a liquidity coverage / repricing-gap check.
The output is what a model validation team hands back: tests with traffic lights, a findings log with recommendations,
and an Excel workbook, all produced by one command.

> **Everything here is synthetic.** The loan book, the ratings, the credit cycle, the returns and the balance sheet are simulated
> by `bmv/synth.py`, `bmv/market.py` and `bmv/alm.py`. This is not a bank's data and not a bank's methodology. The truth is planted
> (a benign development window followed by a recession, lower recoveries in a downturn, a volatility regime the VaR models have not
> seen), so the validation can be checked against what it should find. Traffic-light thresholds are my assumptions for this exercise.
> I have no work experience in a bank's model risk team; this is a miniature of the *method*, built to learn it.

## What it does

| area | file | what is built and what is tested |
|---|---|---|
| Synthetic book | `bmv/synth.py`, `bmv/migrations.py` | amortising leases (annuity schedule, three segments), quarterly rating migration with a Belkin-Suchower-Forest credit-cycle factor, absorbing default, 30-days-past-due flag, loss given default from a Beta distribution that depends on segment and on the cycle; workouts take 4 quarters, so recent defaults have no final LGD yet |
| IFRS 9 model | `bmv/ifrs9.py` | transition matrix estimated by counting (development window q0-15), point-in-time version through a credit-cycle nowcast from the latest default rate, 12-month and lifetime PD, staging (significant increase in credit risk: lifetime PD ratio and absolute rise, plus a 30-day backstop), LGD by segment and a downturn-aware challenger, EAD from the schedule, probability-weighted ECL over base / downside / upside |
| PD validation | `bmv/validation.py`, `bmv/stats.py` | discrimination (Gini with bootstrap interval), calibration by grade and overall with a **correlation-aware** test (Vasicek quantiles) plus a materiality rule, rating-distribution stability (PSI), transition-matrix homogeneity (chi-square per row) |
| Staging and ECL | `bmv/validation.py` | does stage 2 really default more than stage 1; coverage ratio over the cycle; scenario and threshold sensitivity |
| LGD validation | `bmv/validation.py` | predicted vs realised on **completed** workouts only (no censoring bias), by segment and by quarter, challenger with a downturn term, rank correlation |
| Market risk | `bmv/market.py`, `bmv/stats.py` | historical simulation, normal with EWMA volatility, filtered historical simulation; Kupiec, Christoffersen independence and conditional coverage, Basel traffic light, size of the exceedances |
| Liquidity and IRRBB | `bmv/alm.py` | Basel III LCR with haircuts and the 40% / 15% caps and the 75% inflow cap; repricing-gap estimate of the change in net interest income for +/-200 bp |
| Report | `bmv/report.py` | `results/validation_report.xlsx` (sheet per area, red / amber / green fills), `results/REPORT.md`, four figures, `metrics.json`, findings log |

## Run it

```bash
./run_all_mac.sh                       # venv, tests (about 10 s), validation (a few seconds), results/
python scripts/run_validation.py --quick --out results/_scratch   # small book, smoke test
```

## Design choices (and why)

- **Out-of-time, not random split.** The development window is quarters 0-15; the validation windows are 16-19 (recession) and 20-23 (recovery) and an in-sample window 12-15 as a control. Reference dates are chosen so that 12-month outcomes are fully observed.
- **Correlated defaults.** An exact binomial test rejects almost always when a systematic shock moves the whole portfolio. The calibration light is the worse of a Vasicek-quantile test (asset correlation 0.12 assumed in the test, 0.15 in the simulation) and a materiality rule (observed / predicted within a factor of 2).
- **Honest LGD sample.** Only defaults whose workout has finished are used; using recent defaults would bias LGD downwards.
- **Components, not only the total.** PD, staging, LGD and EAD are validated separately; the ECL is a combination and is checked for sensitivity.
- **No leakage of the truth.** The model never sees the simulated credit cycle except through the default rate it observes (the LGD challenger uses the credit cycle at the quarter of default as a macro proxy, as a bank would use an economic series).
- **Everything deterministic** (seeded), covered by tests that check the planted flaws are found and that the in-sample control is clean.

## Tests

`pytest -q` (47 tests): migration matrices (stochastic rows, absorbing default, monotone in the cycle, averaging over the cycle recovers the through-the-cycle matrix); simulator (annuity schedule, defaulted loans leave the book, LGD in [0, 1] and higher in a downturn, determinism); statistics (Kupiec against the formula, Christoffersen on clustered vs spread hits, Basel table 0-4 green / 5-9 yellow / 10+ red, Gini on known cases, PSI, Vasicek quantiles, interval edges); IFRS 9 (nowcast recovers a known cycle, dpd30 backstop, lifetime ECL at least 12-month ECL, ECL linear in LGD, scenario weights add up, zero balance gives zero ECL); VaR (no look-ahead, correct model passes Kupiec); LCR (caps, haircuts, inflow cap); validation (planted flaws found, no false alarm in sample, deterministic, report files written).

## Results

Seed 0 (`python scripts/run_validation.py`, about 3 seconds). The run is deterministic (seeded); `metrics.json` was byte-identical in two separate environments. Full output with all tables and figures: `results/REPORT.md`, `results/validation_report.xlsx`. All numbers are from synthetic data with planted flaws; they show that the tests find what was planted, not how any real model behaves.

| item | result (seed 0) |
|---|---|
| PD calibration in the recession window (q16-19): observed vs predicted 12-month default rate | observed 11.86%; TTC predicts 2.52% (x4.71, 5 of 5 grades red); PiT predicts 2.00% (x5.92, 4 of 4 grades red) |
| PD calibration in the recovery window (q20-23) | observed 3.89%; TTC predicts 3.21% (x1.21, green); PiT predicts 6.15% (x0.63, amber): the nowcast lags the recovery and over-predicts |
| In-sample control (q12-15) | TTC x0.87 and PiT x0.95, both green: no false alarm where the model was fitted |
| Discrimination: Gini of the grade ranking | in-sample 0.774; recession 0.672; recovery 0.729 (all green) |
| Transition matrices, development (q0-15) vs recession (q17-20) | 7 of 7 rows reject equality (red) |
| Stage 2 vs stage 1 realised 12-month default rate | x3.1 at reference q16 (33.59% vs 10.68%, green); x2.8 at q20 (7.46% vs 2.66%, amber) |
| ECL coverage ratio, before and during the recession | 0.99% at q15 to 3.91% at q19 (x4.0); 100% downside weight gives 2.06 times the 100% base ECL at q19 |
| LGD: realised minus predicted on 2,158 completed workouts | segment mean +16.4 pp (red); downturn-aware challenger +8.5 pp (red), slope estimated 0.044 against 0.10 planted |
| VaR 99% 1-day, 2,500 days: exceptions (Kupiec p / conditional-coverage p) | historical simulation 47 (0.0001 / 0.0001, red); normal + EWMA 45 (0.0003 / 0.0014, red); filtered historical simulation 32 (0.177 / 0.295, green) |
| LCR and interest-rate risk | LCR 132% base and 93% in stress (red); change in 12-month NII -40.1 for +200 bp and +40.1 for -200 bp (toy units) |
| Findings log | 10 findings: 8 High, 2 Medium; 26 tests: 14 green, 2 amber, 8 red, 2 info |

What the numbers say, in one paragraph: the PD model fitted on a benign window is clearly under-predicting in the recession (through-the-cycle and point-in-time alike, because the nowcast reacts one quarter late), then the point-in-time version over-predicts in the recovery; segment-average LGD ignores that recoveries fall in a downturn; historical simulation and the normal model with EWMA volatility are exceeded far more often than 1% (only 6 of 47 and 1 of 45 exceptions fall in the planted stress episode, so the main causes are volatility clustering and fat tails; the filtered historical simulation is not rejected); the liquidity buffer is adequate in the base case and not in the stress case. The flaws are planted in `bmv/synth.py` and `bmv/market.py`; `tests/test_validation_report.py` asserts that the recession PD miss, the LGD gap and the historical-simulation VaR failure are found, that filtered historical simulation passes, and that the in-sample control is clean.

## Limitations (say these before an interviewer does)

- Synthetic and cleaner than reality: the book is simple (one product type, one rating scale, no collateral valuation model, no prepayment, no cures, no forward-looking macro model beyond a one-factor nowcast).
- The model uses the same Vasicek structure as the simulator (with a different correlation), so the PD model is closer to the truth than any real model is to reality.
- The weak identification of the downturn LGD slope on a benign development window is a *feature of the exercise*; in practice it is solved with external downturn data or a regulatory floor.
- Thresholds (traffic lights, materiality factor 2, scenario weights 60 / 25 / 15, the SICR rule) are mine, not a bank's policy and not IFRS 9 requirements.
- The VaR data are simulated returns of one risk factor; no portfolio, no liquidity horizons, no expected shortfall backtest beyond the exceedance size.
- The LCR balance sheet and run-off rates are a toy based on the standard Basel III categories; the repricing gap is a first-order estimate with no basis risk or optionality.
- I have not worked in model risk; the report format is what I understand a validation report to contain, not what a specific bank uses.

## Layout

```
bmv/            migrations.py  synth.py  ifrs9.py  stats.py  validation.py  market.py  alm.py  report.py
scripts/        run_validation.py  publish_to_github.sh
tests/          one file per area (47 tests)
ci/ci.yml       copied to .github/workflows/ci.yml when you publish
run_all_mac.sh  venv + tests + validation
```
