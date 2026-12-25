# Validation report (public data)

Public data: Freddie Mac Single-Family Loan-Level Dataset (sample) (2000Q1-2014Q4, 700,000 loans), index returns (S&P 500), toy balance sheet (no Pillar 3 file). Credit-cycle proxy: macro proxy: UNRATE (FRED), quarterly mean, standardised on the development window, sign flipped. Thresholds are the author's assumptions. Traffic lights: {'green': 13, 'red': 12, 'amber': 2, 'info': 2}.

## Summary of tests

| area | test | value | rag |
|---|---|---|---|
| PD | Discrimination (grade ranking) in-sample (2006Q1-2006Q4) | 0.714 [0.687, 0.737] | green |
| PD | 12-month PD calibration (TTC) in-sample (2006Q1-2006Q4) | 0.55% vs 0.65% (x0.86); 1 of 6 grades red | green |
| PD | 12-month PD calibration (PIT) in-sample (2006Q1-2006Q4) | 0.55% vs 0.73% (x0.75); 2 of 6 grades red | green |
| PD | Discrimination (grade ranking) out-of-time recession (2008Q3-2009Q2) | 0.593 [0.582, 0.606] | green |
| PD | 12-month PD calibration (TTC) out-of-time recession (2008Q3-2009Q2) | 2.36% vs 0.69% (x3.41); 6 of 7 grades red | red |
| PD | 12-month PD calibration (PIT) out-of-time recession (2008Q3-2009Q2) | 2.36% vs 0.78% (x3.04); 6 of 7 grades red | red |
| PD | Discrimination (grade ranking) out-of-time recovery (2011Q1-2011Q4) | 0.575 [0.565, 0.587] | green |
| PD | 12-month PD calibration (TTC) out-of-time recovery (2011Q1-2011Q4) | 1.97% vs 0.61% (x3.25); 6 of 7 grades red | red |
| PD | 12-month PD calibration (PIT) out-of-time recovery (2011Q1-2011Q4) | 1.97% vs 1.14% (x1.73); 4 of 7 grades red | amber |
| PD | Population stability of the rating distribution (2006Q4 vs 2009Q2) | 0.005 | green |
| PD | Transition matrix stability, development (2000Q1-2006Q4) vs recession (2008Q4-2009Q3) | 7 of 7 | red |
| Staging | Stage 2 vs stage 1 realised 12-month default rate (reference 2008Q3) | 44.43% vs 1.75% (x25.4) | green |
| Staging | Stage 2 vs stage 1 realised 12-month default rate (reference 2011Q1) | 36.74% vs 1.25% (x29.5) | green |
| ECL | Coverage ratio moves with the cycle (2006Q4 -> 2009Q2) | 0.07% -> 0.15% (x2.2) | green |
| ECL | Scenario sensitivity at 2009Q2 (100% downside / 100% base) | 2.46 | info |
| LGD | Segment-mean LGD vs realised LGD on completed out-of-time workouts | +30.3 pp over 16316 defaults | red |
| LGD | Downturn-aware challenger (segment + slope x negative z) | +26.7 pp; slope estimated 0.008 per unit of negative z | red |
| LGD | Rank correlation of predicted and realised LGD (loan level) | 0.13 [2.3e-65] | amber |
| LGD | In-sample check on development workouts | +0.00 pp | green |
| Market risk | 99% 1-day VaR backtest S&P 500: historical simulation (250d) | 93 of 5029 (1.85%, expected 1.00%); p = 0.0000; worst 250d 15 = red | red |
| Market risk | 97.5% ES backtest S&P 500: historical simulation (250d) | Z2 -0.58 full sample, worst block -3.20; 8 of 20 blocks yellow or red (4 red); MF p = 0.005 | red |
| Market risk | 99% 1-day VaR backtest S&P 500: normal + EWMA volatility | 126 of 5029 (2.51%, expected 1.00%); p = 0.0000; worst 250d 13 = red | red |
| Market risk | 97.5% ES backtest S&P 500: normal + EWMA volatility | Z2 -1.00 full sample, worst block -1.88; 14 of 20 blocks yellow or red (1 red); MF p = 0.000 | red |
| Market risk | 99% 1-day VaR backtest S&P 500: filtered historical simulation | 63 of 5029 (1.25%, expected 1.00%); p = 0.0071; worst 250d 8 = yellow | red |
| Market risk | 97.5% ES backtest S&P 500: filtered historical simulation | Z2 -0.10 full sample, worst block -1.07; 1 of 20 blocks yellow or red (0 red); MF p = 0.203 | green |
| Liquidity | Liquidity Coverage Ratio, base | 132% | green |
| Liquidity | Liquidity Coverage Ratio, stress | 93% | red |
| Liquidity | Recomputation: level 2 share of HQLA at most 40% | 38.1% | green |
| Interest-rate risk | Repricing-gap change in 12-month NII for a parallel +/-200 bp shock | -40 / +40 | info |

## Findings log

| id | severity | area | test | result | recommendation |
|---|---|---|---|---|---|
| F01 | High | PD | 12-month PD calibration (TTC) out-of-time recession (2008Q3-2009Q2) | 2.36% vs 0.69% (x3.41); 6 of 7 grades red | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F02 | High | PD | 12-month PD calibration (PIT) out-of-time recession (2008Q3-2009Q2) | 2.36% vs 0.78% (x3.04); 6 of 7 grades red | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F03 | High | PD | 12-month PD calibration (TTC) out-of-time recovery (2011Q1-2011Q4) | 1.97% vs 0.61% (x3.25); 6 of 7 grades red | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F04 | Medium | PD | 12-month PD calibration (PIT) out-of-time recovery (2011Q1-2011Q4) | 1.97% vs 1.14% (x1.73); 4 of 7 grades red | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F05 | High | PD | Transition matrix stability, development (2000Q1-2006Q4) vs recession (2008Q4-2009Q3) | 7 of 7 | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F06 | High | LGD | Segment-mean LGD vs realised LGD on completed out-of-time workouts | +30.3 pp over 16316 defaults | Add a downturn component to LGD (or a floor from a downturn period) and re-estimate when more workouts complete. |
| F07 | High | LGD | Downturn-aware challenger (segment + slope x negative z) | +26.7 pp; slope estimated 0.008 per unit of negative z | Add a downturn component to LGD (or a floor from a downturn period) and re-estimate when more workouts complete. |
| F08 | Medium | LGD | Rank correlation of predicted and realised LGD (loan level) | 0.13 [2.3e-65] | Add a downturn component to LGD (or a floor from a downturn period) and re-estimate when more workouts complete. |
| F09 | High | Market risk | 99% 1-day VaR backtest S&P 500: historical simulation (250d) | 93 of 5029 (1.85%, expected 1.00%); p = 0.0000; worst 250d 15 = red | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F10 | High | Market risk | 97.5% ES backtest S&P 500: historical simulation (250d) | Z2 -0.58 full sample, worst block -3.20; 8 of 20 blocks yellow or red (4 red); MF p = 0.005 | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F11 | High | Market risk | 99% 1-day VaR backtest S&P 500: normal + EWMA volatility | 126 of 5029 (2.51%, expected 1.00%); p = 0.0000; worst 250d 13 = red | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F12 | High | Market risk | 97.5% ES backtest S&P 500: normal + EWMA volatility | Z2 -1.00 full sample, worst block -1.88; 14 of 20 blocks yellow or red (1 red); MF p = 0.000 | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F13 | High | Market risk | 99% 1-day VaR backtest S&P 500: filtered historical simulation | 63 of 5029 (1.25%, expected 1.00%); p = 0.0071; worst 250d 8 = yellow | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F14 | High | Liquidity | Liquidity Coverage Ratio, stress | 93% | Review buffers and the run-off assumptions in stress. |

## PD calibration (portfolio level)

| window | variant | n | defaults | observed | predicted | ratio | jeffreys_lo | jeffreys_hi | binomial_p | rag |
|---|---|---|---|---|---|---|---|---|---|---|
| in-sample (2006Q1-2006Q4) | ttc | 156661 | 865 | 0.0055 | 0.0065 | 0.8554 | 0.0052 | 0.0059 | 0.0000 | green |
| in-sample (2006Q1-2006Q4) | pit | 156661 | 865 | 0.0055 | 0.0073 | 0.7549 | 0.0052 | 0.0059 | 0.0000 | green |
| out-of-time recession (2008Q3-2009Q2) | ttc | 230987 | 5447 | 0.0236 | 0.0069 | 3.4089 | 0.0230 | 0.0242 | 0.0000 | red |
| out-of-time recession (2008Q3-2009Q2) | pit | 230987 | 5447 | 0.0236 | 0.0078 | 3.0393 | 0.0230 | 0.0242 | 0.0000 | red |
| out-of-time recovery (2011Q1-2011Q4) | ttc | 233403 | 4605 | 0.0197 | 0.0061 | 3.2504 | 0.0192 | 0.0203 | 0.0000 | red |
| out-of-time recovery (2011Q1-2011Q4) | pit | 233403 | 4605 | 0.0197 | 0.0114 | 1.7298 | 0.0192 | 0.0203 | 0.0000 | amber |

![PD](pd_calibration.png)

## Credit cycle nowcast and staging

| q | z_nowcast | z_true_prev | stage2_share |
|---|---|---|---|
| 24.000 | -1.002 | 0.191 | 0.012 |
| 25.000 | -0.250 | 0.518 | 0.009 |
| 26.000 | -0.200 | 0.659 | 0.010 |
| 27.000 | -0.412 | 0.659 | 0.012 |
| 28.000 | -0.366 | 0.940 | 0.014 |
| 29.000 | -0.371 | 0.846 | 0.010 |
| 30.000 | -0.430 | 0.846 | 0.012 |
| 31.000 | -0.589 | 0.612 | 0.015 |
| 32.000 | -0.834 | 0.425 | 0.015 |
| 33.000 | -0.776 | 0.144 | 0.013 |
| 34.000 | -0.968 | -0.324 | 0.014 |
| 35.000 | -1.386 | -1.261 | 0.017 |
| 36.000 | -1.815 | -2.478 | 0.021 |
| 37.000 | -2.070 | -4.444 | 0.019 |
| 38.000 | -2.121 | -5.895 | 0.022 |
| 39.000 | -2.370 | -6.363 | 0.027 |
| 40.000 | -2.538 | -6.784 | 0.026 |
| 41.000 | -2.428 | -6.644 | 0.020 |
| 42.000 | -2.068 | -6.363 | 0.021 |
| 43.000 | -2.023 | -6.129 | 0.021 |
| 44.000 | -2.035 | -6.176 | 0.020 |
| 45.000 | -1.826 | -5.520 | 0.016 |
| 46.000 | -1.821 | -5.567 | 0.017 |
| 47.000 | -1.829 | -5.473 | 0.017 |
| 48.000 | -1.885 | -4.959 | 0.017 |
| 49.000 | -1.594 | -4.444 | 0.014 |
| 50.000 | -1.590 | -4.350 | 0.015 |
| 51.000 | -1.468 | -4.116 | 0.017 |
| 52.000 | -1.399 | -3.788 | 0.016 |
| 53.000 | -1.097 | -3.695 | 0.014 |
| 54.000 | -0.882 | -3.414 | 0.015 |
| 55.000 | -0.965 | -2.993 | 0.015 |
| 56.000 | -0.901 | -2.571 | 0.015 |
| 57.000 | -0.780 | -2.197 | 0.012 |
| 58.000 | -0.685 | -1.541 | 0.013 |
| 59.000 | -0.693 | -1.354 | 0.013 |

![cycle](cycle_and_staging.png)

## ECL

| date | z_nowcast | balance | stage2_share | ECL_total | coverage_% | coverage_stage1_% | coverage_stage2_% | ECL_100%_base | ECL_100%_downside | ECL_100%_upside | ECL_sicr_ratio_1.5 | stage2_share_sicr_ratio_1.5 | ECL_sicr_ratio_3.0 | stage2_share_sicr_ratio_3.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-recession (2006Q4) | -0.412 | 25219696562.820 | 0.012 | 17135109.727 | 0.068 | 0.042 | 2.562 | 12394979.363 | 34790130.130 | 6670597.178 | 17135109.727 | 0.012 | 17135109.727 | 0.012 |
| recession (2009Q2) | -2.070 | 36452422987.070 | 0.019 | 55575685.765 | 0.152 | 0.088 | 3.245 | 42683860.293 | 104889535.165 | 24953238.656 | 55575685.765 | 0.019 | 55575685.765 | 0.019 |

## LGD

| segment | n | predicted | challenger | realised | gap_pp | gap_ci_lo_pp | gap_ci_hi_pp | challenger_gap_pp |
|---|---|---|---|---|---|---|---|---|
| investor | 1847 | 0.107 | 0.145 | 0.518 | 41.164 | 39.563 | 42.765 | 37.313 |
| purchase | 4999 | 0.042 | 0.079 | 0.330 | 28.824 | 28.006 | 29.642 | 25.129 |
| refinance | 9470 | 0.095 | 0.131 | 0.385 | 29.032 | 28.364 | 29.700 | 25.402 |

![lgd](lgd.png)

## VaR backtests

| series | model | days | exceptions | rate_% | expected | kupiec_p | independence_p | cond_coverage_p | worst_250d_exceptions | basel_zone_worst_250d | avg_loss_over_VaR | days_2008 financial crisis | exceptions_2008 financial crisis | rate_%_2008 financial crisis | days_2020 COVID crash | exceptions_2020 COVID crash | rate_%_2020 COVID crash | days_2022 rate shock | exceptions_2022 rate shock | rate_%_2022 rate shock | days_calm | exceptions_calm | rate_%_calm | rag |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S&P 500 | historical simulation (250d) | 5029 | 93 | 1.8493 | 50.2900 | 0.0000 | 0.0003 | 0.0000 | 15 | red | 1.4108 | 209 | 10 | 4.7847 | 92 | 8 | 8.6957 | 173 | 9 | 5.2023 | 4555 | 66 | 1.4490 | red |
| S&P 500 | normal + EWMA volatility | 5029 | 126 | 2.5055 | 50.2900 | 0.0000 | 0.1423 | 0.0000 | 13 | red | 1.4072 | 209 | 6 | 2.8708 | 92 | 7 | 7.6087 | 173 | 4 | 2.3121 | 4555 | 109 | 2.3930 | red |
| S&P 500 | filtered historical simulation | 5029 | 63 | 1.2527 | 50.2900 | 0.0831 | 0.0086 | 0.0071 | 8 | yellow | 1.3363 | 209 | 2 | 0.9569 | 92 | 3 | 3.2609 | 173 | 1 | 0.5780 | 4555 | 57 | 1.2514 | red |

![var](var.png)

## Expected shortfall backtests (97.5%)

| series | model | Z2_full_sample | Z2_worst_250d | blocks | blocks_yellow | blocks_red | mcneil_frey_mean_residual | mcneil_frey_p | exceedances_97.5 | p_yellow_blocks_by_chance | rag |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S&P 500 | historical simulation (250d) | -0.578 | -3.196 | 20 | 4 | 4 | 0.182 | 0.005 | 180 | 0.000 | red |
| S&P 500 | normal + EWMA volatility | -1.001 | -1.882 | 20 | 13 | 1 | 0.476 | 0.000 | 209 | 0.000 | red |
| S&P 500 | filtered historical simulation | -0.104 | -1.068 | 20 | 1 | 0 | 0.075 | 0.203 | 134 | 0.642 | green |

## Liquidity

| case | hqla_l1 | hqla_l2a | hqla_l2b | hqla | outflows | inflows | net_outflows | ratio |
|---|---|---|---|---|---|---|---|---|
| base | 462.33 | 238.49 | 108.98 | 746.78 | 1219.16 | 653.93 | 565.24 | 1.32 |
| stress: retail run-off x1.5, L2 prices -10% / -20% | 462.33 | 214.64 | 87.19 | 710.16 | 1415.88 | 653.93 | 761.95 | 0.93 |

| shock_bp | delta_NII |
|---|---|
| 200.0 | -40.1 |
| -200.0 | 40.1 |

## Observed quarterly default rate (window choice)

| q | quarter | loans | defaults | rate_% |
|---|---|---|---|---|
| 0 | 2000Q1 | 38969 | 38 | 0.098 |
| 1 | 2000Q2 | 50833 | 37 | 0.073 |
| 2 | 2000Q3 | 61791 | 58 | 0.094 |
| 3 | 2000Q4 | 73943 | 115 | 0.156 |
| 4 | 2001Q1 | 84658 | 153 | 0.181 |
| 5 | 2001Q2 | 88932 | 193 | 0.217 |
| 6 | 2001Q3 | 96129 | 239 | 0.249 |
| 7 | 2001Q4 | 102340 | 269 | 0.263 |
| 8 | 2002Q1 | 102165 | 235 | 0.230 |
| 9 | 2002Q2 | 108361 | 209 | 0.193 |
| 10 | 2002Q3 | 114645 | 285 | 0.249 |
| 11 | 2002Q4 | 112053 | 305 | 0.272 |
| 12 | 2003Q1 | 110220 | 311 | 0.282 |
| 13 | 2003Q2 | 104871 | 242 | 0.231 |
| 14 | 2003Q3 | 97086 | 264 | 0.272 |
| 15 | 2003Q4 | 98343 | 240 | 0.244 |
| 16 | 2004Q1 | 104107 | 227 | 0.218 |
| 17 | 2004Q2 | 106854 | 184 | 0.172 |
| 18 | 2004Q3 | 115617 | 217 | 0.188 |
| 19 | 2004Q4 | 121656 | 243 | 0.200 |
| 20 | 2005Q1 | 128599 | 188 | 0.146 |
| 21 | 2005Q2 | 134935 | 160 | 0.119 |
| 22 | 2005Q3 | 142186 | 183 | 0.129 |
| 23 | 2005Q4 | 148848 | 388 | 0.261 |
| 24 | 2006Q1 | 156665 | 212 | 0.135 |
| 25 | 2006Q2 | 163929 | 194 | 0.118 |
| 26 | 2006Q3 | 171400 | 252 | 0.147 |
| 27 | 2006Q4 | 179591 | 268 | 0.149 |
| 28 | 2007Q1 | 186944 | 299 | 0.160 |
| 29 | 2007Q2 | 194544 | 302 | 0.155 |
| 30 | 2007Q3 | 201903 | 382 | 0.189 |
| 31 | 2007Q4 | 209571 | 531 | 0.253 |
| 32 | 2008Q1 | 217395 | 534 | 0.246 |
| 33 | 2008Q2 | 222291 | 617 | 0.278 |
| 34 | 2008Q3 | 231091 | 915 | 0.396 |
| 35 | 2008Q4 | 238373 | 1357 | 0.569 |
| 36 | 2009Q1 | 242164 | 1731 | 0.715 |
| 37 | 2009Q2 | 238365 | 1666 | 0.699 |
| 38 | 2009Q3 | 235000 | 2013 | 0.857 |
| 39 | 2009Q4 | 237968 | 2353 | 0.989 |
| 40 | 2010Q1 | 237606 | 2110 | 0.888 |
| 41 | 2010Q2 | 239883 | 1459 | 0.608 |
| 42 | 2010Q3 | 242003 | 1427 | 0.590 |
| 43 | 2010Q4 | 237026 | 1432 | 0.604 |
| 44 | 2011Q1 | 233485 | 1182 | 0.506 |
| 45 | 2011Q2 | 237567 | 1110 | 0.467 |
| 46 | 2011Q3 | 240258 | 1135 | 0.472 |
| 47 | 2011Q4 | 239585 | 1213 | 0.506 |
| 48 | 2012Q1 | 238371 | 955 | 0.401 |
| 49 | 2012Q2 | 235915 | 903 | 0.383 |
| 50 | 2012Q3 | 233116 | 896 | 0.384 |
| 51 | 2012Q4 | 227344 | 907 | 0.399 |
| 52 | 2013Q1 | 223016 | 719 | 0.322 |
| 53 | 2013Q2 | 212514 | 579 | 0.272 |
| 54 | 2013Q3 | 198211 | 597 | 0.301 |
| 55 | 2013Q4 | 189355 | 542 | 0.286 |
| 56 | 2014Q1 | 183084 | 477 | 0.261 |
| 57 | 2014Q2 | 177398 | 411 | 0.232 |
| 58 | 2014Q3 | 171046 | 407 | 0.238 |
| 59 | 2014Q4 | 165220 | 397 | 0.240 |

## Data sources

| dataset | file | sha256_16 | first | last | closes | returns | rows_without_close_dropped | rows_with_bad_date_dropped | was_unsorted | max_gap_days | gaps_over_5_days | largest_abs_return |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Freddie Mac sample | sample_orig_1999.txt | 21fc3f1b34ea556e | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_1999.txt | fa81e7b1a2ce725e | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2000.txt | 2c4a87889fcc1c5f | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2000.txt | fdd6aa027a013421 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2001.txt | 2856ad07eb17e658 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2001.txt | 5b22b03db8ec4ced | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2002.txt | e34672141357b34f | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2002.txt | e4c7270e8c6ff14f | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2003.txt | 5421799e7db45555 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2003.txt | a386ccba4ef30386 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2004.txt | 86bffb230d5f77e0 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2004.txt | 24d073cbda099332 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2005.txt | 4c3699a46afa7527 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2005.txt | b967e463d926465d | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2006.txt | 17057fd755bd208c | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2006.txt | 09344f649383de48 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2007.txt | 94ea24e3502fb314 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2007.txt | 058513efa491d330 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2008.txt | 1bbe0bb8af5f6f1e | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2008.txt | 698fd96907561920 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2009.txt | cc7171e7bfeb7ceb | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2009.txt | 01c7707a647fbc4a | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2010.txt | 769ab58be6a4f198 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2010.txt | a4a4836fec9890a9 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2011.txt | a5d8ef83c77fb6d5 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2011.txt | cac533253f455795 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_orig_2012.txt | a428c6af7b1d4408 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| Freddie Mac sample | sample_perf_2012.txt | 00a62e21026728b3 | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| index: S&P 500 | /home/user/bank-model-validation-suite/data/raw/market/sp500.csv | f2878c9a3d4df48d | 2005-01-03 | 2026-12-24 | 5530.000 | 5529.000 | 0.000 | 0.000 | False | 5.000 | 0.000 | 0.128 |
