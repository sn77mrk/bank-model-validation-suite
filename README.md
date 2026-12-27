# bank-model-validation-suite

**Independent validation of bank risk models, built to run on public data (Freddie Mac loans, index returns, published
Pillar 3 figures), with a synthetic test bench that checks the tests find what they should.** An IFRS 9 expected credit
loss model (PD term structure, staging, LGD, EAD, scenarios), three VaR / expected shortfall models with backtests, and a
liquidity coverage and interest-rate risk check. The output is what a model validation team hands back: tests with
traffic lights, a findings log with recommendations, and an Excel workbook, all produced by one command.

> **Status of the public-data run (25 December 2026):** credit risk ran on the Freddie Mac sample files (700,000 loans,
> 2000-2014) and market risk on S&P 500 closes (2005-2026); see "Results on public data". Still pending: WIG20 (no
> history on Yahoo Finance; needs a Stooq download) and one bank's Pillar 3 figures, so the liquidity rows of that run
> still come from the toy balance sheet and are not counted as public-data results.
>
> Thresholds are my assumptions for this exercise. I have no work experience in a bank's model risk team; this is a
> miniature of the *method*, built to learn it.

## Can the tests be trusted?

A validation report is only as good as its tests, so the suite also validates itself: `scripts/run_power.py` gives the same
traffic-light code a **correct** model and models with a defect of known size, in hundreds of simulated worlds, and counts the
lights. Full tables: [`results/power/POWER.md`](results/power/POWER.md).

![False alarms and power](results/power/power.png)

- **The one-year PD calibration light is close to uninformative when there is a credit cycle.** It is red on a correct model in
  36% of worlds and red on a PD understated by a factor of 2 in 49%. Without a cycle the same light never fires on a correct model.
- **78% of those false alarms come from good years**: the factor-2 materiality rule is two-sided and ignores the cycle.
- **More history is what helps.** A test that allows for the cycle catches a PD understated by a factor of 2 in 19% of worlds
  with one year of data, 50% with ten years and 74% with twenty.
- **The chi-square test of transition matrices is red on a correct model in 87% of worlds**, because it assumes independent
  loans. "7 of 7 rows reject" in the results below is therefore weak evidence.
- **VaR backtests cannot see a tail that is too thin.** With expected shortfall 20% too low and VaR right, 1,000 days give a red or
  amber ES light in 98% of series and a VaR light in 2%.

The lights in the validation report were **not** changed after this study: a red PD or transition light has to be read together
with its false-alarm rate. The cycle-aware test is reported as a challenger only.

## Two modes

| | synthetic test bench | public data |
|---|---|---|
| credit book | simulated amortising leases with a planted credit cycle (`bmv/synth.py`) | Freddie Mac Single-Family Loan-Level Dataset, sample files, vintages 1999-2012 (`bmv/data/freddie.py`) |
| market | one simulated GARCH-t series with a planted stress episode (`bmv/market.py`) | S&P 500 and WIG20 daily closes, at least 10 years including 2008, 2020 and 2022 (`bmv/data/market_data.py`) |
| liquidity | toy balance sheet with Basel III categories (`bmv/alm.py`) | one bank's Pillar 3 LIQ1 and IRRBB1 templates, optionally the KNF sector LCR (`bmv/data/pillar3.py`) |
| what a red light means | the planted flaw was found (asserted by tests) | what the data shows; nothing is planted and nothing is tuned until it turns green |
| command | `./run_all_mac.sh` -> `results/` | `./run_real_mac.sh` -> `results_real/` |
| in CI | yes | no (data are not redistributed); the same pipeline runs in CI on fake files in the real layouts |

Both modes go through the same `Book` data contract (`bmv/book.py`): a loan x quarter panel, one row per default, and the
validation windows. The model and the validation never look at calendar dates or at the data source.

## What it does

| area | file | what is built and what is tested |
|---|---|---|
| IFRS 9 model | `bmv/ifrs9.py` | transition matrix estimated by counting on the development window, point-in-time version through a credit-cycle nowcast from the latest default rate, 12-month and lifetime PD, staging (significant increase in credit risk: lifetime PD ratio and absolute rise, plus a 30-day backstop), LGD by segment and a downturn-aware challenger, EAD from the schedule, probability-weighted ECL over base / downside / upside |
| PD validation | `bmv/validation.py`, `bmv/stats.py` | discrimination (Gini with bootstrap interval), calibration by grade and overall with a **correlation-aware** test (Vasicek quantiles) plus a materiality rule, Jeffreys intervals, rating-distribution stability (PSI), transition-matrix homogeneity (chi-square per row) |
| Staging and ECL | `bmv/validation.py` | does stage 2 really default more than stage 1; coverage ratio over the cycle; scenario and threshold sensitivity |
| LGD validation | `bmv/validation.py` | predicted vs realised on **completed** workouts only (no censoring bias), by segment and by quarter, challenger with a downturn term, rank correlation |
| Market risk | `bmv/market.py`, `bmv/stats.py` | historical simulation, normal with EWMA volatility, filtered historical simulation; VaR 99%: Kupiec, Christoffersen independence and conditional coverage, Basel traffic light, exceptions by regime (crisis vs calm); **ES 97.5%**: Acerbi-Szekely Z2 per 250-day block and the McNeil-Frey exceedance-residual test |
| Liquidity and IRRBB | `bmv/alm.py`, `bmv/data/pillar3.py` | Basel III LCR with haircuts, the 40% / 15% caps and the 75% inflow cap; on published figures: the template's own totals as a transcription check, LCR recomputed and stressed, implied run-off rates against Basel ranges, EBA supervisory outlier tests on delta EVE and delta NII |
| Report | `bmv/report.py` | `validation_report.xlsx` (sheet per area, red / amber / green fills), `REPORT.md`, figures, `metrics.json`, findings log |

## Run it

```bash
./run_all_mac.sh                       # synthetic: venv, tests, validation -> results/
./run_real_mac.sh                      # public data: checks data/raw/, tests, validation -> results_real/
python scripts/run_power.py             # false alarms and power of the tests (about 4 minutes on 4 cores)
python scripts/run_validation.py --quick --out results/_scratch   # small synthetic book, smoke test
```

The first public-data run with the windows still `TBD` in `data/config.yml` stops after writing
`results_real/default_rate_series.csv` and a suggested window choice. Look at the series, write the three quarters into
the config, and run again.

## Data sources (public-data mode)

How to download each file, the expected names and what goes where: [`data/README.md`](data/README.md).

| source | what | where it goes | version / download date |
|---|---|---|---|
| Freddie Mac Single-Family Loan-Level Dataset, sample files (Clarity Data Intelligence, registration required) | origination + monthly performance, vintages 1999-2012 (31-field origination, 35-field performance layout) | `data/raw/freddie/` | files dated 20 October 2026, downloaded 8 December 2026 |
| FRED `UNRATE` | US unemployment rate, monthly: credit-cycle proxy for the LGD challenger | `data/raw/macro/UNRATE.csv` | downloaded 25 December 2026 (to November 2026) |
| Yahoo Finance chart API | S&P 500 (`^GSPC`) daily closes, 3 January 2005 to 24 December 2026 | `data/raw/market/sp500.csv` | downloaded 25 December 2026 |
| Stooq (API key) | WIG20 daily closes | `data/raw/market/wig20.csv` | pending |
| one bank's Pillar 3 disclosure | EU LIQ1 and EU IRRBB1 templates, transcribed by hand to CSV | `data/raw/alm/` | pending |
| KNF monthly banking-sector data | sector LCR, for comparison only | `data/raw/alm/knf_lcr.csv` | pending |

Every run records a SHA-256 prefix of each input file in the report (sheet "Data sources"), so a result can be tied to
the exact files without publishing them.

## Definitions (public-data mode)

Fixed in `bmv/data/freddie.py` before any validation window was looked at; not tuned afterwards.

- **Default**: the first month with 90+ days past due, REO acquisition (`RA`), or a credit-event zero-balance code
  (02 third-party sale, 03 short sale or charge-off, 09 REO disposition, 15 whole-loan sale). Default is absorbing.
- **Grade** (7 grades + default): there are no internal ratings, so the grade is derived:
  `min(6, FICO points + LTV points + delinquency points)`, with FICO at origination (>= 780: 0, 740-779: 1, 700-739: 2,
  660-699: 3, 620-659: 4, < 620: 5, missing: 4), the estimated current LTV from the performance file (falling back to the
  original LTV; <= 80: 0, 80-95: 1, 95-105: 2, > 105: 3) and delinquency at quarter end (30 days: +2, 60 days: +3).
  In the files used, the estimated current LTV is populated only from 2017, so over the 2000-2014 panel the LTV part is
  the original LTV and **grades migrate only through arrears**. A house-price index could mark LTVs to market; that would
  change the model, so it is listed under follow-ups rather than added after seeing the results.
- **Segment**: investor (occupancy investment or second home), purchase (owner-occupied, purchase loan), refinance
  (owner-occupied, cash-out or no-cash-out refinance).
- **EAD**: unpaid principal balance at the start of the default quarter; the ECL uses the annuity schedule on the current
  balance over the remaining term (up to 120 quarters).
- **LGD**: on completed workouts only. A credit-event zero balance gives `Actual Loss / EAD` (capped to [0, 1]; the
  current release reports a loss as a positive number, older ones as negative, so the sign is detected per file); a
  defaulted loan that later pays off in full gives 0 (cure); anything still open is censored and left out. Censoring
  matters: defaults near the end of the panel are resolved only if they resolve fast, and fast resolutions are
  usually cures or small losses, so the latest quarters' realised LGD is biased down and is read with that in mind.
- **Quarterly aggregation**: the state of a loan in a quarter is its last monthly record in that quarter; the outcome of
  a quarter is a default if any month in it has a default event; quarters that end in prepayment or in the end of the
  data are censored (dropped), not counted as survivals.
- **Windows**: chosen from the observed default-rate series (development before the stress, stress, recovery) and
  written into `data/config.yml`; the rest of the design follows from three quarters (`Windows.from_key_quarters`). Every
  out-of-time window ends at least 12 months before the last observed quarter, so 12-month outcomes are fully observed.
- **Credit-cycle proxy**: US unemployment rate, quarterly mean, standardised with the development window's mean and
  standard deviation only (no look-ahead), sign flipped so that a negative value is a downturn.
- **Market regimes**: fixed date ranges in `data/config.yml` (2008 financial crisis, 2020 COVID crash, 2022 rate shock);
  every other day counts as calm.

## Design choices (and why)

- **Out-of-time, not random split.** The model is fitted on the development window only; validation windows come after
  it, with an in-sample window inside the development period as a control.
- **Correlated defaults.** An exact binomial test rejects almost always when a systematic shock moves the whole portfolio.
  The calibration light is the worse of a Vasicek-quantile test (asset correlation 0.12) and a materiality rule
  (observed / predicted within a factor of 2).
- **Honest LGD sample.** Only defaults whose workout has finished are used, with the actual completion date
  (`resolved_q`) rather than an assumed workout length.
- **Components, not only the total.** PD, staging, LGD and EAD are validated separately; the ECL is a combination and is
  checked for sensitivity.
- **Expected shortfall as well as VaR.** VaR backtests count exceptions; they do not see how large the tail losses are.
  Z2 is judged on 250-day blocks (the horizon its critical values were derived for), and one yellow block among many is
  treated as chance unless more blocks are flagged than a binomial count would allow.
- **Public liquidity figures are a sanity check, not a validation.** A recomputation from published aggregates can show
  that the method and the transcription are consistent; it cannot reproduce or validate the bank's balance sheet.
- **Everything deterministic** (seeded); the real-data pipeline is checked to give byte-identical output for the same
  files.

## Tests

`pytest -q` (81 tests, 2 of them run only when `data/raw/` has files). Migration matrices, simulator, statistics (Kupiec,
Christoffersen, Basel table, Gini, PSI, Vasicek, Jeffreys, Acerbi-Szekely Z2 and McNeil-Frey on a correct and on an
understated model), IFRS 9 (nowcast, backstop, lifetime vs 12-month ECL, scenario weights), VaR and ES forecasts (no
look-ahead, ES above VaR), LCR (caps, haircuts, inflow cap), the `Book` contract, the Freddie Mac parser on hand-made
rows (layout mismatch fails loudly, default / grade / segment / LGD / censoring rules), the index and Pillar 3 loaders
(holidays dropped not filled, template totals, outlier tests), the synthetic validation (planted flaws found, no false
alarm in sample, deterministic, report files written) and an end-to-end run of `scripts/run_real.py` on fake files in
the real layouts (window suggestion, no loan identifier in any output, identical output on a second run). CI runs
`ruff` and the tests on Python 3.10, 3.12 and 3.13, offline, and checks that the committed `results/metrics.json` is
reproduced. The study of the tests has its own checks: the simulated cycle and the true forecasts really are the truth, and
the Basel light's false-alarm rate matches the binomial probability.

## Results on public data

One run of `python scripts/run_real.py` on 25 December 2026 (5.7 minutes). Full output: `results_real/REPORT.md`,
`results_real/validation_report.xlsx`, `results_real/run_info.json`; input files are identified by hash in the sheet
"Data sources". Nothing was tuned after this run: the definitions, thresholds and the window rule were fixed before it.

| item | result |
|---|---|
| panel | 700,000 loans (14 vintages x 50,000), 10.1 million loan-quarters 2000Q1-2014Q4, 37,467 defaults, 29,068 completed workouts |
| windows and why | development 2000Q1-2006Q4 (before the house-price peak); stress from 2008Q3, the first quarter whose default rate (0.40% per quarter) is above the development maximum (0.28%, 2003Q1); recovery from 2011Q1, the first quarter after the 2009Q4 peak (0.99%) below 0.589%, half way between the pooled development rate (0.189%) and the peak (2010Q3 was 0.590%). 2007Q1-2008Q2 is left out of every window: it is the onset, neither benign nor stress |
| PD calibration, stress window 2008Q3-2009Q2 | observed 2.36%; TTC predicts 0.69% (x3.41, red); PiT predicts 0.78% (x3.04, red). The nowcast barely moves (z -0.97 at 2008Q3) because it reads only last quarter's default rate |
| PD calibration, recovery window 2011Q1-2011Q4 | observed 1.97%; TTC 0.61% (x3.25, red); PiT 1.14% (x1.73, amber): default rates stay far above the 2000-2006 level for years after the peak |
| in-sample control 2006Q1-2006Q4 | observed 0.55%; TTC 0.65% (x0.86) and PiT 0.73% (x0.75), both green |
| discrimination (Gini of the grade) | 0.714 in-sample, 0.593 stress, 0.575 recovery (all green, but falling) |
| transition-matrix stability, development vs 2008Q4-2009Q3 | 7 of 7 rows reject equality (red) |
| population stability, 2006Q4 vs 2009Q2 | PSI 0.005 (green): the grade mix hardly changes, because grades move only through arrears |
| staging | stage 2 defaults 25 times more often than stage 1 at 2008Q3 (44.4% vs 1.75%) and 29 times at 2011Q1. Stage 2 is in practice the 30-day backstop: a SICR ratio of 1.5 or 3.0 leaves stage 2 and the ECL unchanged, so the quantitative SICR criterion does no work on this data |
| ECL coverage | 0.07% of balance at 2006Q4 to 0.15% at 2009Q2 (x2.2); 100% downside weight gives 2.46 times the 100% base ECL |
| LGD on 16,316 completed out-of-time workouts | realised 0.33-0.52 by segment against a development segment mean of 0.04-0.11: gap +30.3 pp (red); the downturn challenger closes only 3.6 pp (+26.7 pp, red); Spearman 0.13 (amber); in-sample check +0.00 pp (green) |
| VaR 99%, S&P 500, 5,029 backtest days (28 December 2006 to 24 December 2026) | historical simulation 93 exceptions (1.85%; 4.8% of days in the 2008 crisis, 8.7% in the 2020 crash; red); normal + EWMA 126 (2.51%, red); filtered historical simulation 63 (1.25%, Kupiec p 0.083 but clustering rejected, conditional coverage p 0.007, red) |
| ES 97.5%, S&P 500, 20 blocks of 250 days | historical simulation Z2 worst block -3.20, 4 blocks red, McNeil-Frey p 0.005 (red); normal + EWMA -1.88, 1 block red, p < 0.001 (red); filtered historical simulation -1.07, 1 yellow block (chance level), p 0.20 (green) |
| liquidity, interest-rate risk | not run on public data yet (Pillar 3 file pending) |
| findings log | 25 public-data tests: 11 green, 2 amber, 11 red, 1 info; 13 findings from them (PD 5, LGD 3, market risk 5), plus 1 from the toy liquidity stress |

What the numbers say: a PD model fitted on 2000-2006 under-predicts the crisis by a factor of about three, and a
point-in-time overlay driven only by last quarter's default rate does not fix it, because it reacts too slowly and the
grades carry no house-price information. The ranking still works (Gini 0.57-0.71), so the failure is calibration, not
discrimination. LGD is the largest gap: workouts that finished during 2000-2006 were mostly cures and small losses in a
rising housing market, so the development LGD of 4-11% is a boom-time number; crisis liquidations lost 33-52% of the
balance. The latest default quarters show realised LGD falling towards 3%, which is the censoring bias described in the
definitions (only fast, cheap resolutions have finished by the end of the panel), not a recovery. On the S&P 500, only
the filtered historical simulation gets the size of tail losses right (ES green), but its exceptions still cluster.

How much weight a red light carries: a power study on simulated worlds with a correct model (pull request #2) found
that the one-year calibration light is red in about a third of worlds with a credit cycle, mostly in good years, and the
transition-matrix chi-square in most of them. So "7 of 7 rows reject" and a red recovery window are weak evidence on
their own; the stress-window miss (x3, with 5,447 defaults) and the LGD gap (30 pp on 16,316 workouts) are not.

## Results on the synthetic test bench

Seed 0 (`python scripts/run_validation.py`, a few seconds). Deterministic; CI checks that `results/metrics.json` is
reproduced. Full output: `results/REPORT.md`, `results/validation_report.xlsx`. These numbers show that the tests find
what was planted, not how any real model behaves.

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
| ES 97.5%, 10 blocks of 250 days: Acerbi-Szekely Z2 worst block; McNeil-Frey p | historical simulation -2.52, 2 blocks red; p 0.024 (red); normal + EWMA -1.14; p 0.001 (red); filtered historical simulation -0.73; p 0.229 (green) |
| Findings log | 12 findings: 10 High, 2 Medium; 29 tests: 15 green, 2 amber, 10 red, 2 info |

The flaws are planted in `bmv/synth.py` and `bmv/market.py`; `tests/test_validation_report.py` asserts that the
recession PD miss, the LGD gap and the historical-simulation VaR failure are found, that filtered historical simulation
passes, and that the in-sample control is clean. Of the 47 historical-simulation exceptions only 6 fall in the planted
stress episode, so the main causes are volatility clustering and fat tails.

## Limitations (say these before an interviewer does)

- **US mortgages instead of leases.** The public credit data are US residential mortgages bought or guaranteed by
  Freddie Mac: long-dated, collateralised, with prepayment, cures and modifications. They are not a European lease book
  and not a bank's whole portfolio, and the sample files are a random subset of the full dataset.
- **No internal ratings.** Grades are derived from FICO at origination, LTV and arrears; with no current LTV before 2017
  in the files, they migrate only through arrears. A bank's rating model would use far more information and refreshed
  scores.
- **LGD censoring and cures.** A defaulted loan that cures and keeps paying is censored, not counted as LGD 0, because
  its workout never closes in the data; recent default quarters are biased towards fast resolutions.
- **Market data**: one index so far (S&P 500 from Yahoo Finance); WIG20 is pending.
- **The model family is simple**: one-factor migration matrix, segment LGD, a one-factor nowcast. On public data it is
  validated as it is, with red lights reported, not tuned until green.
- **Public aggregate liquidity data.** LIQ1 shows averages of month-end values and no level 1 / level 2 split of HQLA;
  the recomputation is a consistency check and cannot reproduce the bank's balance sheet or its internal stress tests.
  The repricing-gap model of the synthetic bench has no basis risk or optionality.
- **Index returns are not a trading book**: one risk factor per series, no portfolio, no liquidity horizons.
- **My thresholds.** Traffic lights, materiality factor 2, scenario weights 60 / 25 / 15, the SICR rule, the 120% internal
  LCR buffer and the liquidity stress multipliers are mine, not a bank's policy and not IFRS 9 or CRR requirements
  (the Basel traffic light, the Acerbi-Szekely critical values and the EBA outlier thresholds are taken from their sources).
- **No bank experience.** I have not worked in model risk; the report format is what I understand a validation report to
  contain, not what a specific bank uses.

## Data and licence

- **Not redistributed:** raw Freddie Mac files, anything loan-level derived from them (panels, default lists, LGD by
  loan), the index price files and the transcribed Pillar 3 / KNF figures. `data/raw/` is git-ignored. Freddie Mac
  allows free use of the dataset for non-commercial, academic and research purposes; redistribution needs a licence.
  Read the current terms on the Freddie Mac site before publishing anything derived from it.
- **Committed:** code, tests, the synthetic results, and from the public-data run only aggregate tables, figures and the
  findings log (`results_real/`), with file hashes instead of the files.
- **To reproduce:** follow `data/README.md` to download the same files, check the hashes in the "Data sources" sheet,
  then run `./run_real_mac.sh`.

## Layout

```
bmv/            book.py  migrations.py  synth.py  ifrs9.py  stats.py  validation.py  market.py  alm.py  report.py
                power.py  power_report.py                       (study of the tests themselves)
bmv/data/       freddie.py  market_data.py  pillar3.py          (real-data loaders)
data/           README.md (download steps)  config.yml  raw/ (git-ignored)
scripts/        run_validation.py (synthetic)  run_real.py (public data)  run_power.py  publish_to_github.sh
tests/          one file per area; fake_public_data.py writes fake files in the real layouts
run_all_mac.sh  run_real_mac.sh
```
