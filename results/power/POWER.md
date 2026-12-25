# How reliable are the validation tests?

Written by `scripts/run_power.py`. All worlds are simulated. Every cell is **red / red or amber**, the share of
simulated worlds in which the light came up: 400 credit worlds and 1000 return series per cell
(95% intervals in `lights.csv`). In the rows and columns marked *correct model* the suite is given the simulator's own
parameters, so every red light there is a false alarm.

![power](power.png)

## False alarms: lights on a correct model

| credit test | no cycle (rho 0) | weak cycle (rho 0.05) | cycle (rho 0.15) |
|---|---|---|---|
| PD calibration TTC | 0.0% / 0.0% | 12.2% / 48.2% | 35.8% / 71.2% |
| PD calibration PIT | 0.0% / 0.0% | 9.2% / 52.2% | 36.0% / 66.8% |
| PD calibration, cycle-aware (challenger) | 0.0% / 0.0% | 0.0% / 0.2% | 0.2% / 9.2% |
| Rating distribution PSI | 0.0% / 0.0% | 0.0% / 0.0% | 0.0% / 0.5% |
| Transition matrix chi-square | 0.0% / 7.5% | 68.5% / 82.8% | 87.0% / 94.0% |
| Discrimination (Gini) | not run | not run | 0.0% / 0.0% |
| LGD gap (downturn model) | not run | not run | 1.5% / 11.2% |

Of the red TTC lights on the correct model in the `cycle` world, 78% come from a *good* year: the default rate is
below half of the PD, which the two-sided factor-2 materiality rule also calls red.

## Power: PD understated, one 12-month window

| world | test | correct model | x1.5 | x2 | x3 |
|---|---|---|---|---|---|
| no cycle | PD calibration TTC | 0.0% / 0.0% | 0.0% / 90.8% | 37.0% / 100.0% | 100.0% / 100.0% |
| no cycle | PD calibration PIT | 0.0% / 0.0% | 0.0% / 90.8% | 37.0% / 100.0% | 100.0% / 100.0% |
| no cycle | PD calibration, cycle-aware (challenger) | 0.0% / 0.0% | 0.0% / 0.0% | 0.0% / 0.0% | 0.0% / 5.2% |
| cycle | PD calibration TTC | 35.8% / 71.2% | 41.0% / 74.2% | 49.0% / 77.8% | 63.7% / 85.8% |
| cycle | PD calibration PIT | 36.0% / 66.8% | 42.8% / 77.2% | 50.2% / 80.8% | 64.8% / 85.8% |
| cycle | PD calibration, cycle-aware (challenger) | 0.2% / 9.2% | 0.5% / 10.5% | 2.2% / 18.2% | 5.5% / 34.0% |

## Power: PD understated, by years of history

Cycle-aware test on the average default rate of consecutive years (two-sided 95%; large portfolio with a constant grade
mix; the validator assumes rho = 0.12, the truth is 0.15, so the first row is slightly above 5%).

| true PD / model PD | 1 y | 3 y | 5 y | 10 y | 20 y |
|---|---|---|---|---|---|
| 1 (correct model) | 7.8% | 10.0% | 7.5% | 8.4% | 9.7% |
| 1.5 | 12.4% | 14.5% | 15.3% | 22.4% | 35.0% |
| 2 | 18.6% | 26.2% | 31.5% | 50.0% | 74.4% |
| 3 | 32.5% | 50.1% | 59.4% | 83.9% | 98.4% |

## Power: ranking and LGD (`cycle` world)

| grades replaced by random ones | 0% | 25% | 50% | 75% |
|---|---|---|---|---|
| Gini light | 0.0% / 0.0% | 1.0% / 4.2% | 38.8% / 90.0% | 98.8% / 100.0% |

| LGD understated by | 0 pp | 3 pp | 6 pp | 10 pp |
|---|---|---|---|---|
| LGD gap light | 1.5% / 11.2% | 6.8% / 54.8% | 54.0% / 95.5% | 98.5% / 99.8% |

## Market risk: false alarms and power by backtest length

Forecasts use the true volatility and the true Student-t tail, multiplied by (1 - cut).

**VaR and ES too low**

| test | days | correct model | cut 10% | cut 20% | cut 30% |
|---|---|---|---|---|---|
| VaR 99% conditional coverage | 250 | 0.2% / 0.4% | 1.6% / 3.9% | 11.4% / 19.1% | 43.4% / 60.0% |
| ES 97.5% (Z2 + McNeil-Frey) | 250 | 1.7% / 3.3% | 1.9% / 3.7% | 9.8% / 13.6% | 49.6% / 52.3% |
| Basel traffic light | 250 | 0.1% / 10.5% | 0.6% / 29.0% | 5.7% / 62.6% | 28.9% / 90.2% |
| VaR 99% conditional coverage | 500 | 1.6% / 2.3% | 3.9% / 7.5% | 27.8% / 41.8% | 83.3% / 90.5% |
| ES 97.5% (Z2 + McNeil-Frey) | 500 | 0.4% / 2.3% | 1.7% / 9.1% | 17.4% / 50.2% | 73.7% / 94.5% |
| VaR 99% conditional coverage | 1000 | 1.1% / 2.2% | 6.5% / 17.6% | 57.7% / 75.9% | 99.3% / 99.5% |
| ES 97.5% (Z2 + McNeil-Frey) | 1000 | 0.1% / 2.7% | 2.8% / 29.2% | 34.4% / 91.6% | 94.1% / 100.0% |
| VaR 99% conditional coverage | 2500 | 0.7% / 2.5% | 22.2% / 45.7% | 96.9% / 99.1% | 100.0% / 100.0% |
| ES 97.5% (Z2 + McNeil-Frey) | 2500 | 0.5% / 2.9% | 6.6% / 51.4% | 64.1% / 99.8% | 99.9% / 100.0% |

**only ES too low**

| test | days | correct model | cut 10% | cut 20% | cut 30% |
|---|---|---|---|---|---|
| VaR 99% conditional coverage | 250 | 0.2% / 0.4% | 0.2% / 0.4% | 0.2% / 0.4% | 0.2% / 0.4% |
| ES 97.5% (Z2 + McNeil-Frey) | 250 | 1.7% / 3.3% | 6.9% / 17.8% | 33.5% / 64.6% | 80.4% / 94.2% |
| Basel traffic light | 250 | 0.1% / 10.5% | 0.1% / 10.5% | 0.1% / 10.5% | 0.1% / 10.5% |
| VaR 99% conditional coverage | 500 | 1.6% / 2.3% | 1.6% / 2.3% | 1.6% / 2.3% | 1.6% / 2.3% |
| ES 97.5% (Z2 + McNeil-Frey) | 500 | 0.4% / 2.3% | 5.0% / 22.2% | 48.9% / 85.6% | 89.6% / 98.3% |
| VaR 99% conditional coverage | 1000 | 1.1% / 2.2% | 1.1% / 2.2% | 1.1% / 2.2% | 1.1% / 2.2% |
| ES 97.5% (Z2 + McNeil-Frey) | 1000 | 0.1% / 2.7% | 11.6% / 45.4% | 84.1% / 98.2% | 98.6% / 99.9% |
| VaR 99% conditional coverage | 2500 | 0.7% / 2.5% | 0.7% / 2.5% | 0.7% / 2.5% | 0.7% / 2.5% |
| ES 97.5% (Z2 + McNeil-Frey) | 2500 | 0.5% / 2.9% | 49.1% / 85.7% | 99.7% / 100.0% | 100.0% / 100.0% |

The Basel light has a known false-alarm rate that checks the harness: P(5 or more exceptions in 250 days at 1%) = 10.8%.

## Limits of this study

- The rates hold for these simulated worlds: about 3,800 loans per window, an AR(1) cycle with quarterly persistence 0.6, one
  asset correlation for all grades. With a different cycle the numbers move.
- 'Correct model' means correct parameters. Real models are never exactly right, so on real data a red light is not
  automatically one of these false alarms.
- PSI and the transition-matrix test are studied for false alarms only. Staging, ECL sensitivity and liquidity are not covered.
- The cycle-aware test is a challenger. It does not drive any light in the validation report.
