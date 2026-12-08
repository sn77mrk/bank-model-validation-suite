# Validation report (synthetic data)

Seed 0. Everything is simulated; thresholds are the author's assumptions. Traffic lights: {'green': 15, 'red': 10, 'amber': 2, 'info': 2}.

## Summary of tests

| area | test | value | rag |
|---|---|---|---|
| PD | Discrimination (grade ranking) in-sample (q12-15) | 0.774 [0.748, 0.798] | green |
| PD | 12-month PD calibration (TTC) in-sample (q12-15) | 2.28% vs 2.63% (x0.87); 0 of 5 grades red | green |
| PD | 12-month PD calibration (PIT) in-sample (q12-15) | 2.28% vs 2.41% (x0.95); 0 of 4 grades red | green |
| PD | Discrimination (grade ranking) out-of-time recession (q16-19) | 0.672 [0.657, 0.690] | green |
| PD | 12-month PD calibration (TTC) out-of-time recession (q16-19) | 11.86% vs 2.52% (x4.71); 5 of 5 grades red | red |
| PD | 12-month PD calibration (PIT) out-of-time recession (q16-19) | 11.86% vs 2.00% (x5.92); 4 of 4 grades red | red |
| PD | Discrimination (grade ranking) out-of-time recovery (q20-23) | 0.729 [0.695, 0.760] | green |
| PD | 12-month PD calibration (TTC) out-of-time recovery (q20-23) | 3.89% vs 3.21% (x1.21); 0 of 5 grades red | green |
| PD | 12-month PD calibration (PIT) out-of-time recovery (q20-23) | 3.89% vs 6.15% (x0.63); 1 of 5 grades red | amber |
| PD | Population stability of the rating distribution (q15 vs q19) | 0.027 | green |
| PD | Transition matrix stability, development (q0-15) vs recession (q17-20) | 7 of 7 | red |
| Staging | Stage 2 vs stage 1 realised 12-month default rate (reference q16) | 33.59% vs 10.68% (x3.1) | green |
| Staging | Stage 2 vs stage 1 realised 12-month default rate (reference q20) | 7.46% vs 2.66% (x2.8) | amber |
| ECL | Coverage ratio moves with the cycle (q15 -> q19) | 0.99% -> 3.91% (x4.0) | green |
| ECL | Scenario sensitivity at q19 (100% downside / 100% base) | 2.06 | info |
| LGD | Segment-mean LGD vs realised LGD on completed out-of-time workouts | +16.4 pp over 2158 defaults | red |
| LGD | Downturn-aware challenger (segment + slope x negative z) | +8.5 pp; slope estimated 0.044 per unit of negative z | red |
| LGD | Rank correlation of predicted and realised LGD (loan level) | 0.43 [2.7e-97] | green |
| LGD | In-sample check on development workouts | +0.00 pp | green |
| Market risk | 99% 1-day VaR backtest: historical simulation (250d) | 47 of 2500 (1.88%, expected 1.00%); p = 0.0001; worst 250d 14 = red | red |
| Market risk | 97.5% ES backtest: historical simulation (250d) | Z2 -0.49 full sample, worst block -2.52; 4 of 10 blocks yellow or red (2 red); MF p = 0.024 | red |
| Market risk | 99% 1-day VaR backtest: normal + EWMA volatility | 45 of 2500 (1.80%, expected 1.00%); p = 0.0014; worst 250d 7 = yellow | red |
| Market risk | 97.5% ES backtest: normal + EWMA volatility | Z2 -0.43 full sample, worst block -1.14; 1 of 10 blocks yellow or red (0 red); MF p = 0.001 | red |
| Market risk | 99% 1-day VaR backtest: filtered historical simulation | 32 of 2500 (1.28%, expected 1.00%); p = 0.2945; worst 250d 6 = yellow | green |
| Market risk | 97.5% ES backtest: filtered historical simulation | Z2 -0.10 full sample, worst block -0.73; 1 of 10 blocks yellow or red (0 red); MF p = 0.229 | green |
| Liquidity | Liquidity Coverage Ratio, base | 132% | green |
| Liquidity | Liquidity Coverage Ratio, stress | 93% | red |
| Liquidity | Recomputation: level 2 share of HQLA at most 40% | 38.1% | green |
| Interest-rate risk | Repricing-gap change in 12-month NII for a parallel +/-200 bp shock | -40 / +40 | info |

## Findings log

| id | severity | area | test | result | recommendation |
|---|---|---|---|---|---|
| F01 | High | PD | 12-month PD calibration (TTC) out-of-time recession (q16-19) | 11.86% vs 2.52% (x4.71); 5 of 5 grades red | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F02 | High | PD | 12-month PD calibration (PIT) out-of-time recession (q16-19) | 11.86% vs 2.00% (x5.92); 4 of 4 grades red | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F03 | Medium | PD | 12-month PD calibration (PIT) out-of-time recovery (q20-23) | 3.89% vs 6.15% (x0.63); 1 of 5 grades red | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F04 | High | PD | Transition matrix stability, development (q0-15) vs recession (q17-20) | 7 of 7 | Recalibrate the PD term structure to a through-the-cycle window that includes a downturn, and keep the point-in-time overlay; document the lag of the credit-cycle nowcast. |
| F05 | Medium | Staging | Stage 2 vs stage 1 realised 12-month default rate (reference q20) | 7.46% vs 2.66% (x2.8) | Review the significant-increase-in-credit-risk thresholds and keep monitoring the stage 2 default-rate ratio. |
| F06 | High | LGD | Segment-mean LGD vs realised LGD on completed out-of-time workouts | +16.4 pp over 2158 defaults | Add a downturn component to LGD (or a floor from a downturn period) and re-estimate when more workouts complete. |
| F07 | High | LGD | Downturn-aware challenger (segment + slope x negative z) | +8.5 pp; slope estimated 0.044 per unit of negative z | Add a downturn component to LGD (or a floor from a downturn period) and re-estimate when more workouts complete. |
| F08 | High | Market risk | 99% 1-day VaR backtest: historical simulation (250d) | 47 of 2500 (1.88%, expected 1.00%); p = 0.0001; worst 250d 14 = red | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F09 | High | Market risk | 97.5% ES backtest: historical simulation (250d) | Z2 -0.49 full sample, worst block -2.52; 4 of 10 blocks yellow or red (2 red); MF p = 0.024 | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F10 | High | Market risk | 99% 1-day VaR backtest: normal + EWMA volatility | 45 of 2500 (1.80%, expected 1.00%); p = 0.0014; worst 250d 7 = yellow | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F11 | High | Market risk | 97.5% ES backtest: normal + EWMA volatility | Z2 -0.43 full sample, worst block -1.14; 1 of 10 blocks yellow or red (0 red); MF p = 0.001 | Do not use the model for limits without a volatility-scaling or filtered approach; re-backtest after the change. |
| F12 | High | Liquidity | Liquidity Coverage Ratio, stress | 93% | Review buffers and the run-off assumptions in stress. |

## PD calibration (portfolio level)

| window | variant | n | defaults | observed | predicted | ratio | jeffreys_lo | jeffreys_hi | binomial_p | rag |
|---|---|---|---|---|---|---|---|---|---|---|
| in-sample (q12-15) | ttc | 15189 | 347 | 0.0228 | 0.0263 | 0.8687 | 0.0206 | 0.0253 | 0.0072 | green |
| in-sample (q12-15) | pit | 15189 | 347 | 0.0228 | 0.0241 | 0.9469 | 0.0206 | 0.0253 | 0.3150 | green |
| out-of-time recession (q16-19) | ttc | 15290 | 1813 | 0.1186 | 0.0252 | 4.7136 | 0.1135 | 0.1238 | 0.0000 | red |
| out-of-time recession (q16-19) | pit | 15290 | 1813 | 0.1186 | 0.0200 | 5.9193 | 0.1135 | 0.1238 | 0.0000 | red |
| out-of-time recovery (q20-23) | ttc | 13364 | 520 | 0.0389 | 0.0321 | 1.2115 | 0.0357 | 0.0423 | 0.0000 | green |
| out-of-time recovery (q20-23) | pit | 13364 | 520 | 0.0389 | 0.0615 | 0.6329 | 0.0357 | 0.0423 | 0.0000 | amber |

![PD](pd_calibration.png)

## Credit cycle nowcast and staging

| q | z_nowcast | z_true_prev | stage2_share |
|---|---|---|---|
| 12.000 | -0.542 | -0.192 | 0.055 |
| 13.000 | -0.575 | 0.082 | 0.059 |
| 14.000 | -0.146 | 0.448 | 0.052 |
| 15.000 | -0.030 | 0.438 | 0.049 |
| 16.000 | -0.219 | 0.148 | 0.052 |
| 17.000 | -0.603 | -0.200 | 0.053 |
| 18.000 | -2.494 | -1.800 | 0.163 |
| 19.000 | -2.904 | -2.200 | 0.258 |
| 20.000 | -2.351 | -1.600 | 0.233 |
| 21.000 | -1.309 | -0.800 | 0.147 |
| 22.000 | -0.411 | 0.000 | 0.103 |
| 23.000 | -0.166 | 0.300 | 0.092 |

![cycle](cycle_and_staging.png)

## ECL

| date | z_nowcast | balance | stage2_share | ECL_total | coverage_% | coverage_stage1_% | coverage_stage2_% | ECL_100%_base | ECL_100%_downside | ECL_100%_upside | ECL_sicr_ratio_1.5 | stage2_share_sicr_ratio_1.5 | ECL_sicr_ratio_3.0 | stage2_share_sicr_ratio_3.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pre-recession (q15) | -0.030 | 504666291.520 | 0.049 | 4978121.160 | 0.986 | 0.737 | 5.777 | 3832589.453 | 9311118.727 | 2338585.375 | 5045948.840 | 0.055 | 4931286.401 | 0.044 |
| recession (q19) | -2.904 | 442249720.834 | 0.258 | 17310748.893 | 3.914 | 2.487 | 7.488 | 14252020.872 | 29358909.860 | 9465392.702 | 17803095.095 | 0.317 | 16405507.343 | 0.164 |

## LGD

| segment | n | predicted | challenger | realised | gap_pp | gap_ci_lo_pp | gap_ci_hi_pp | challenger_gap_pp |
|---|---|---|---|---|---|---|---|---|
| car | 703 | 0.360 | 0.440 | 0.530 | 16.933 | 15.508 | 18.359 | 8.976 |
| equipment | 741 | 0.566 | 0.644 | 0.723 | 15.707 | 14.488 | 16.927 | 7.894 |
| truck | 714 | 0.475 | 0.554 | 0.639 | 16.476 | 15.088 | 17.865 | 8.512 |

![lgd](lgd.png)

## VaR backtests

| series | model | days | exceptions | rate_% | expected | kupiec_p | independence_p | cond_coverage_p | worst_250d_exceptions | basel_zone_worst_250d | avg_loss_over_VaR | days_stress (days 2100-2159) | exceptions_stress (days 2100-2159) | rate_%_stress (days 2100-2159) | days_calm | exceptions_calm | rate_%_calm | rag |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| synthetic | historical simulation (250d) | 2500 | 47 | 1.8800 | 25.0000 | 0.0001 | 0.0693 | 0.0001 | 14 | red | 1.4340 | 60 | 6 | 10.0000 | 2440 | 41 | 1.6803 | red |
| synthetic | normal + EWMA volatility | 2500 | 45 | 1.8000 | 25.0000 | 0.0003 | 0.8358 | 0.0014 | 7 | yellow | 1.3480 | 60 | 1 | 1.6667 | 2440 | 44 | 1.8033 | red |
| synthetic | filtered historical simulation | 2500 | 32 | 1.2800 | 25.0000 | 0.1774 | 0.4287 | 0.2945 | 6 | yellow | 1.3420 | 60 | 1 | 1.6667 | 2440 | 31 | 1.2705 | green |

![var](var.png)

## Expected shortfall backtests (97.5%)

| series | model | Z2_full_sample | Z2_worst_250d | blocks | blocks_yellow | blocks_red | mcneil_frey_mean_residual | mcneil_frey_p | exceedances_97.5 | p_yellow_blocks_by_chance | rag |
|---|---|---|---|---|---|---|---|---|---|---|---|
| synthetic | historical simulation (250d) | -0.490 | -2.520 | 10 | 2 | 2 | 0.218 | 0.024 | 82 | 0.001 | red |
| synthetic | normal + EWMA volatility | -0.428 | -1.142 | 10 | 1 | 0 | 0.371 | 0.001 | 77 | 0.401 | red |
| synthetic | filtered historical simulation | -0.100 | -0.730 | 10 | 1 | 0 | 0.093 | 0.229 | 66 | 0.401 | green |

## Liquidity

| case | hqla_l1 | hqla_l2a | hqla_l2b | hqla | outflows | inflows | net_outflows | ratio |
|---|---|---|---|---|---|---|---|---|
| base | 462.33 | 238.49 | 108.98 | 746.78 | 1219.16 | 653.93 | 565.24 | 1.32 |
| stress: retail run-off x1.5, L2 prices -10% / -20% | 462.33 | 214.64 | 87.19 | 710.16 | 1415.88 | 653.93 | 761.95 | 0.93 |

| shock_bp | delta_NII |
|---|---|
| 200.0 | -40.1 |
| -200.0 | 40.1 |
