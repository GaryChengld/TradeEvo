# E017 validation on the reference period (v3 vs v17)

## Checks

| Check | Result | Detail |
|---|---|---|
| approved preview file and input fingerprints unchanged | PASS | match |
| runs: complete, span, data dates and closed/missing dates as D015, clean commit, frozen engine/build/configs, hashes, configs | PASS | 8 runs |
| scored development runs: complete, development period, freeze commit, frozen configs | PASS | 8 runs |
| at most one trade per date in every run | PASS | 16 runs |
| development reproduction, layer 1: entry identities equal the scored development runs | PASS | 8 runs |
| baseline trace has no duplicate step | PASS | 10220 steps |
| v3 (1,1) trace aligned with D015 on every step | PASS | 10220 steps |
| v3 step parity with D015 (every field and every fact except the four momentum fields) | PASS | 10220 steps |
| v17 (1,1) trace aligned with D015 up to 15:45; later steps match its own open position | PASS | 10220 steps up to 15:45 |
| fact parity: the four momentum facts on every step of the v3 (1,1) trace equal the candle preview | PASS | 10220 steps |
| fact parity: the four momentum facts on every step of the v17 (1,1) trace equal the candle preview | PASS | 10220 steps |
| replay in v3 mode reproduces every v3 trade of D015 over the span | PASS | 111 trades |
| development: momentum groups' scoring counts sum to the activations | PASS | sum equal |
| reference: momentum groups' scoring counts sum to the activations | PASS | sum equal |
| combined: momentum groups' scoring counts sum to the activations | PASS | sum equal |
| development preview equals E017's development expectation | PASS | unchanged |
| regenerated preview and candle fingerprints equal the approved preview | PASS | identical |
| v3 (1,1) entries equal the preview over the span | PASS | 111 trades |
| v17 (1,1) entries equal the preview over the span | PASS | 128 trades |
| every other cell's entries equal its own (1,1) run | PASS | 6 cell runs |
| v17 rule results agree with the facts; old rules absent | PASS | 10220 steps |
| development reproduction, layer 2: trades with P&L equal the scored development runs | PASS | 8 runs |
| control reproduces D015's trades with P&L over the span | PASS | 111 trades |
| unchanged days equal in entry fill, exit time, exit reason and net P&L, every cell | PASS | 106 days x 4 cells |

Checks: PASS

Reference verdict: **NOT VALIDATED** (development and combined are descriptive; v3 stays the official baseline)

# Period: development (2026-04-01..2026-08-31)

## development, cell (1.0, 1.0) (base)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0.726 | 0 | -475.14 | 0.793 | 0.623 | 0.479 | -6.89 | 1058.46 | 4 | STOP_LOSS 26, TAKE_PROFIT 43 | CALL 34 / -242.88, PUT 35 / -232.26 |
| v3 - changed | 52 | 0.547 | 0 | -32.68 | 0.978 | 0.654 | 0.518 | -0.63 | 330.37 | 2 | STOP_LOSS 18, TAKE_PROFIT 34 | CALL 26 / 13.93, PUT 26 / -46.61 |
| E017 | 79 | 0.832 | 0 | -159.68 | 0.931 | 0.646 | 0.511 | -2.02 | 540.07 | 3 | STOP_LOSS 28, TAKE_PROFIT 51 | CALL 35 / 117.04, PUT 44 / -276.72 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 16 | 351.88 | 45.39 | 397.27 |
| later, other side | 1 | 90.59 | 26.98 | 117.57 |
| added | 10 | 0.00 | -199.38 | -199.38 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | 311.66 | 135.87 | 447.53 |
| earlier, other side | 7 | 40.21 | -90.48 | -50.26 |

## development, cell (0.6, 0.6)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0.726 | 0 | -600.12 | 0.597 | 0.594 | 0.408 | -8.70 | 774.74 | 4 | STOP_LOSS 28, TAKE_PROFIT 41 | CALL 34 / -328.83, PUT 35 / -271.29 |
| v3 - changed | 52 | 0.547 | 0 | -193.63 | 0.790 | 0.635 | 0.455 | -3.72 | 233.31 | 3 | STOP_LOSS 19, TAKE_PROFIT 33 | CALL 26 / -69.73, PUT 26 / -123.90 |
| E017 | 79 | 0.832 | 0 | -355.16 | 0.755 | 0.633 | 0.438 | -4.50 | 421.61 | 3 | STOP_LOSS 29, TAKE_PROFIT 50 | CALL 35 / -42.58, PUT 44 / -312.58 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 16 | 348.14 | -22.55 | 325.59 |
| later, other side | 1 | 58.35 | 12.19 | 70.54 |
| added | 10 | 0.00 | -151.16 | -151.16 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | 223.00 | 51.27 | 274.27 |
| earlier, other side | 7 | 125.14 | -73.82 | 51.32 |

## development, cell (0.6, 1.0)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0.726 | 0 | -2785.36 | 0.085 | 0.174 | 0.402 | -40.37 | 2807.69 | 23 | STOP_LOSS 57, TAKE_PROFIT 12 | CALL 34 / -1571.29, PUT 35 / -1214.07 |
| v3 - changed | 52 | 0.547 | 0 | -1997.17 | 0.082 | 0.154 | 0.451 | -38.41 | 2019.50 | 16 | STOP_LOSS 44, TAKE_PROFIT 8 | CALL 26 / -1078.44, PUT 26 / -918.73 |
| E017 | 79 | 0.832 | 0 | -2614.89 | 0.139 | 0.241 | 0.440 | -33.10 | 2637.22 | 11 | STOP_LOSS 60, TAKE_PROFIT 19 | CALL 35 / -1244.30, PUT 44 / -1370.59 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 16 | 674.08 | -236.17 | 437.91 |
| later, other side | 1 | 114.10 | -29.23 | 84.88 |
| added | 10 | 0.00 | -352.32 | -352.32 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | 473.80 | -4.20 | 469.60 |
| earlier, other side | 7 | 200.28 | -231.97 | -31.69 |

## development, cell (1.0, 0.6)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0.726 | 0 | 820.46 | 1.605 | 0.768 | 0.485 | 11.89 | 482.22 | 3 | STOP_LOSS 16, TAKE_PROFIT 53 | CALL 34 / 220.72, PUT 35 / 599.73 |
| v3 - changed | 52 | 0.547 | 0 | 768.11 | 1.801 | 0.788 | 0.483 | 14.77 | 210.09 | 2 | STOP_LOSS 11, TAKE_PROFIT 41 | CALL 26 / 392.09, PUT 26 / 376.02 |
| E017 | 79 | 0.832 | 0 | 1556.12 | 2.317 | 0.823 | 0.499 | 19.70 | 178.18 | 2 | STOP_LOSS 14, TAKE_PROFIT 65 | CALL 35 / 704.16, PUT 44 / 851.96 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 16 | -14.33 | 568.06 | 553.73 |
| later, other side | 1 | -38.02 | 30.26 | -7.75 |
| added | 10 | 0.00 | 189.70 | 189.70 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | 32.58 | 387.36 | 419.95 |
| earlier, other side | 7 | -46.91 | 180.69 | 133.78 |

## development: added trades (base cell)

| Date | Entry | Side | Exit | P&L |
|---|---|---|---|---|
| 2026-04-24 | 11:55:00 | PUT | TAKE_PROFIT | 40.81 |
| 2026-05-15 | 10:20:00 | PUT | TAKE_PROFIT | 42.29 |
| 2026-06-08 | 11:05:00 | PUT | STOP_LOSS | -85.41 |
| 2026-06-11 | 10:00:00 | PUT | STOP_LOSS | -78.16 |
| 2026-06-12 | 10:05:00 | PUT | TAKE_PROFIT | 41.75 |
| 2026-06-18 | 10:50:00 | PUT | STOP_LOSS | -71.29 |
| 2026-06-24 | 11:00:00 | PUT | STOP_LOSS | -69.58 |
| 2026-07-14 | 10:40:00 | PUT | TAKE_PROFIT | 37.15 |
| 2026-07-27 | 10:00:00 | CALL | TAKE_PROFIT | 58.53 |
| 2026-07-30 | 10:00:00 | PUT | STOP_LOSS | -115.44 |

Added trades' contribution -199.38 of the total difference 315.46: share -0.632

## development: unresolved trades (every run and cell)

None.

## development: changed days (base cell; entry identities v3, remove-only, v17)

| Date | Class | Side | v3 | remove-only | v17 | v3 exit | v17 exit | v3 P&L | v17 P&L |
|---|---|---|---|---|---|---|---|---|---|
| 2026-04-13 | earlier | - | ['10:05:00', 'PUT', 6745.0, 6735.0] | ['10:05:00', 'PUT', 6745.0, 6735.0] | ['10:00:00', 'PUT', 6745.0, 6735.0] | TAKE_PROFIT | TAKE_PROFIT | 44.58 | 42.78 |
| 2026-04-24 | added | - | None | None | ['11:55:00', 'PUT', 7115.0, 7105.0] | None | TAKE_PROFIT | 0.00 | 40.81 |
| 2026-05-06 | earlier | side switch | ['12:55:00', 'CALL', 7365.0, 7375.0] | ['12:55:00', 'CALL', 7365.0, 7375.0] | ['10:50:00', 'PUT', 7290.0, 7280.0] | STOP_LOSS | TAKE_PROFIT | -89.09 | 32.33 |
| 2026-05-07 | earlier | - | ['12:20:00', 'CALL', 7380.0, 7390.0] | ['12:20:00', 'CALL', 7380.0, 7390.0] | ['12:05:00', 'CALL', 7395.0, 7405.0] | STOP_LOSS | TAKE_PROFIT | -51.87 | 40.60 |
| 2026-05-15 | added | - | None | None | ['10:20:00', 'PUT', 7375.0, 7365.0] | None | TAKE_PROFIT | 0.00 | 42.29 |
| 2026-05-18 | later, other side | side switch | ['12:25:00', 'PUT', 7340.0, 7330.0] | None | ['14:20:00', 'CALL', 7390.0, 7400.0] | STOP_LOSS | TAKE_PROFIT | -90.59 | 26.98 |
| 2026-05-19 | earlier | - | ['10:20:00', 'CALL', 7395.0, 7405.0] | ['10:20:00', 'CALL', 7395.0, 7405.0] | ['10:15:00', 'CALL', 7400.0, 7410.0] | STOP_LOSS | STOP_LOSS | -86.56 | -92.19 |
| 2026-05-21 | earlier | side switch | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:05:00', 'PUT', 7360.0, 7350.0] | TAKE_PROFIT | STOP_LOSS | 39.34 | -74.81 |
| 2026-05-27 | earlier | - | ['12:40:00', 'PUT', 7480.0, 7470.0] | ['12:40:00', 'PUT', 7480.0, 7470.0] | ['10:05:00', 'PUT', 7475.0, 7465.0] | STOP_LOSS | STOP_LOSS | -84.45 | -66.03 |
| 2026-06-08 | added | - | None | None | ['11:05:00', 'PUT', 7405.0, 7395.0] | None | STOP_LOSS | 0.00 | -85.41 |
| 2026-06-09 | earlier | side switch | ['11:15:00', 'PUT', 7330.0, 7320.0] | ['14:10:00', 'PUT', 7310.0, 7300.0] | ['10:45:00', 'CALL', 7450.0, 7460.0] | STOP_LOSS | TAKE_PROFIT | -150.27 | 52.93 |
| 2026-06-11 | added | - | None | None | ['10:00:00', 'PUT', 7220.0, 7210.0] | None | STOP_LOSS | 0.00 | -78.16 |
| 2026-06-12 | added | - | None | None | ['10:05:00', 'PUT', 7325.0, 7315.0] | None | TAKE_PROFIT | 0.00 | 41.75 |
| 2026-06-17 | earlier | - | ['14:05:00', 'CALL', 7485.0, 7495.0] | ['14:05:00', 'CALL', 7485.0, 7495.0] | ['10:45:00', 'CALL', 7555.0, 7565.0] | STOP_LOSS | TAKE_PROFIT | -189.82 | 44.03 |
| 2026-06-18 | added | - | None | None | ['10:50:00', 'PUT', 7450.0, 7440.0] | None | STOP_LOSS | 0.00 | -71.29 |
| 2026-06-24 | added | - | None | None | ['11:00:00', 'PUT', 7365.0, 7355.0] | None | STOP_LOSS | 0.00 | -69.58 |
| 2026-06-30 | earlier | - | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:00:00', 'PUT', 7405.0, 7395.0] | STOP_LOSS | TAKE_PROFIT | -61.47 | 35.82 |
| 2026-07-01 | earlier | - | ['10:05:00', 'PUT', 7425.0, 7415.0] | ['10:05:00', 'PUT', 7425.0, 7415.0] | ['10:00:00', 'PUT', 7425.0, 7415.0] | TAKE_PROFIT | TAKE_PROFIT | 36.69 | 43.74 |
| 2026-07-14 | added | - | None | None | ['10:40:00', 'PUT', 7495.0, 7485.0] | None | TAKE_PROFIT | 0.00 | 37.15 |
| 2026-07-20 | earlier | - | ['10:15:00', 'CALL', 7530.0, 7540.0] | ['10:15:00', 'CALL', 7530.0, 7540.0] | ['10:00:00', 'CALL', 7535.0, 7545.0] | TAKE_PROFIT | TAKE_PROFIT | 45.90 | 51.58 |
| 2026-07-27 | added | - | None | None | ['10:00:00', 'CALL', 7495.0, 7505.0] | None | TAKE_PROFIT | 0.00 | 58.53 |
| 2026-07-29 | earlier | side switch | ['13:05:00', 'PUT', 7335.0, 7325.0] | None | ['10:00:00', 'CALL', 7455.0, 7465.0] | TAKE_PROFIT | TAKE_PROFIT | 43.49 | 49.27 |
| 2026-07-30 | added | - | None | None | ['10:00:00', 'PUT', 7345.0, 7335.0] | None | STOP_LOSS | 0.00 | -115.44 |
| 2026-08-03 | earlier | - | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:05:00', 'PUT', 7505.0, 7495.0] | TAKE_PROFIT | TAKE_PROFIT | 35.35 | 35.54 |
| 2026-08-04 | earlier | side switch | ['14:10:00', 'CALL', 7765.0, 7775.0] | None | ['10:05:00', 'PUT', 7610.0, 7600.0] | TAKE_PROFIT | TAKE_PROFIT | 38.34 | 35.81 |
| 2026-08-07 | earlier | side switch | ['10:20:00', 'PUT', 7695.0, 7685.0] | ['10:20:00', 'PUT', 7695.0, 7685.0] | ['10:15:00', 'CALL', 7765.0, 7775.0] | TAKE_PROFIT | STOP_LOSS | 41.02 | -128.61 |
| 2026-08-13 | earlier | side switch | ['10:45:00', 'CALL', 7850.0, 7860.0] | ['10:45:00', 'CALL', 7850.0, 7860.0] | ['10:05:00', 'PUT', 7755.0, 7745.0] | TAKE_PROFIT | STOP_LOSS | 36.96 | -57.39 |

Path guards (development, base cell): near at 60 min v3 (13, 69, 0), v17 (12, 79, 0); in the money at the close v3 (5, 69, 0), v17 (5, 79, 0)

## development: timing and continuation (descriptive, base cell; differences v17 - v3)

| Entry-time shift | Days | Resolved | P&L difference |
|---|---|---|---|
| added | 10 | 10 | -199.38 |
| earlier by more than 60 min | 5 | 5 | 376.94 |
| earlier by up to 60 min | 11 | 11 | 20.33 |
| later | 1 | 1 | 117.57 |

| v3 entry at or after 12:00 | Days | Resolved | P&L difference |
|---|---|---|---|
| at or after 12:00 | 7 | 7 | 586.97 |
| before 12:00 | 10 | 10 | -72.14 |
| no v3 entry | 10 | 10 | -199.38 |

| Continuation rule TRUE for the entered side at the v17 entry step | Days | Resolved | P&L difference |
|---|---|---|---|
| True | 27 | 27 | 315.46 |

| Shift group | Days with both distances | Median distance difference (EM) |
|---|---|---|
| earlier by more than 60 min | 5 | 0.079 |
| earlier by up to 60 min | 11 | 0.004 |
| later | 1 | -0.116 |

Spearman (distance difference, P&L difference): -0.176, n = 17

| Date | Shift | v3 entry time | Scored | Dist v3 (EM) | Dist v17 (EM) | Dist diff | P&L diff |
|---|---|---|---|---|---|---|---|
| 2026-04-13 | earlier by up to 60 min | before 12:00 | True | 0.874 | 0.879 | 0.005 | -1.80 |
| 2026-04-24 | added | no v3 entry | True | - | 0.719 | - | 40.81 |
| 2026-05-06 | earlier by more than 60 min | at or after 12:00 | True | 0.593 | 0.739 | 0.146 | 121.42 |
| 2026-05-07 | earlier by up to 60 min | at or after 12:00 | True | 0.635 | 0.590 | -0.045 | 92.47 |
| 2026-05-15 | added | no v3 entry | True | - | 0.784 | - | 42.29 |
| 2026-05-18 | later | at or after 12:00 | True | 0.724 | 0.608 | -0.116 | 117.57 |
| 2026-05-19 | earlier by up to 60 min | before 12:00 | True | 0.664 | 0.668 | 0.004 | -5.63 |
| 2026-05-21 | earlier by up to 60 min | before 12:00 | True | 0.666 | 0.745 | 0.079 | -114.15 |
| 2026-05-27 | earlier by more than 60 min | at or after 12:00 | True | 0.668 | 0.709 | 0.042 | 18.43 |
| 2026-06-08 | added | no v3 entry | True | - | 0.745 | - | -85.41 |
| 2026-06-09 | earlier by up to 60 min | before 12:00 | True | 0.772 | 0.663 | -0.108 | 203.19 |
| 2026-06-11 | added | no v3 entry | True | - | 0.932 | - | -78.16 |
| 2026-06-12 | added | no v3 entry | True | - | 0.847 | - | 41.75 |
| 2026-06-17 | earlier by more than 60 min | at or after 12:00 | True | 0.517 | 0.597 | 0.079 | 233.85 |
| 2026-06-18 | added | no v3 entry | True | - | 0.702 | - | -71.29 |
| 2026-06-24 | added | no v3 entry | True | - | 0.792 | - | -69.58 |
| 2026-06-30 | earlier by up to 60 min | before 12:00 | True | 0.747 | 0.787 | 0.041 | 97.28 |
| 2026-07-01 | earlier by up to 60 min | before 12:00 | True | 0.746 | 0.721 | -0.026 | 7.06 |
| 2026-07-14 | added | no v3 entry | True | - | 0.706 | - | 37.15 |
| 2026-07-20 | earlier by up to 60 min | before 12:00 | True | 0.679 | 0.641 | -0.038 | 5.68 |
| 2026-07-27 | added | no v3 entry | True | - | 0.655 | - | 58.53 |
| 2026-07-29 | earlier by more than 60 min | at or after 12:00 | True | 0.756 | 0.694 | -0.062 | 5.78 |
| 2026-07-30 | added | no v3 entry | True | - | 0.792 | - | -115.44 |
| 2026-08-03 | earlier by up to 60 min | before 12:00 | True | 0.713 | 0.725 | 0.011 | 0.19 |
| 2026-08-04 | earlier by more than 60 min | at or after 12:00 | True | 0.518 | 0.732 | 0.214 | -2.53 |
| 2026-08-07 | earlier by up to 60 min | before 12:00 | True | 0.680 | 0.630 | -0.050 | -169.63 |
| 2026-08-13 | earlier by up to 60 min | before 12:00 | True | 0.629 | 0.741 | 0.112 | -94.35 |

# Period: reference (2026-09-01..2026-11-24)

## reference, cell (1.0, 1.0) (base)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 42 | 0.824 | 0 | 761.32 | 2.100 | 0.810 | 0.494 | 18.13 | 199.13 | 2 | STOP_LOSS 8, TAKE_PROFIT 34 | CALL 15 / 312.86, PUT 27 / 448.46 |
| v3 - changed | 36 | 0.706 | 0 | 670.64 | 2.146 | 0.806 | 0.518 | 18.63 | 150.16 | 2 | STOP_LOSS 7, TAKE_PROFIT 29 | CALL 13 / 364.83, PUT 23 / 305.81 |
| E017 | 49 | 0.961 | 0 | 477.00 | 1.443 | 0.735 | 0.521 | 9.73 | 211.46 | 2 | STOP_LOSS 13, TAKE_PROFIT 36 | CALL 20 / 48.77, PUT 29 / 428.23 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | -90.68 | -143.55 | -234.23 |
| added | 7 | 0.00 | -50.09 | -50.09 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 3 | 34.11 | -161.67 | -127.56 |
| earlier, other side | 3 | -124.79 | 18.12 | -106.67 |

## reference, cell (0.6, 0.6)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 42 | 0.824 | 0 | 162.99 | 1.296 | 0.762 | 0.405 | 3.88 | 188.43 | 3 | STOP_LOSS 10, TAKE_PROFIT 32 | CALL 15 / 130.35, PUT 27 / 32.64 |
| v3 - changed | 36 | 0.706 | 0 | 127.64 | 1.264 | 0.750 | 0.421 | 3.55 | 134.43 | 2 | STOP_LOSS 9, TAKE_PROFIT 27 | CALL 13 / 169.54, PUT 23 / -41.90 |
| E017 | 49 | 0.961 | 0 | -40.14 | 0.950 | 0.694 | 0.419 | -0.82 | 204.85 | 3 | STOP_LOSS 15, TAKE_PROFIT 34 | CALL 20 / -48.10, PUT 29 / 7.96 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | -35.35 | -109.72 | -145.07 |
| added | 7 | 0.00 | -58.06 | -58.06 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 3 | 28.91 | -109.00 | -80.09 |
| earlier, other side | 3 | -64.26 | -0.72 | -64.98 |

## reference, cell (0.6, 1.0)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 42 | 0.824 | 0 | -826.50 | 0.320 | 0.429 | 0.427 | -19.68 | 890.16 | 4 | STOP_LOSS 24, TAKE_PROFIT 18 | CALL 15 / -342.08, PUT 27 / -484.42 |
| v3 - changed | 36 | 0.706 | 0 | -723.81 | 0.315 | 0.417 | 0.441 | -20.11 | 766.98 | 4 | STOP_LOSS 21, TAKE_PROFIT 15 | CALL 13 / -227.13, PUT 23 / -496.68 |
| E017 | 49 | 0.961 | 0 | -1213.44 | 0.233 | 0.347 | 0.439 | -24.76 | 1256.61 | 7 | STOP_LOSS 32, TAKE_PROFIT 17 | CALL 20 / -573.92, PUT 29 / -639.52 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | 102.69 | -279.83 | -177.14 |
| added | 7 | 0.00 | -209.80 | -209.80 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 3 | 71.05 | -136.04 | -64.99 |
| earlier, other side | 3 | 31.64 | -143.79 | -112.15 |

## reference, cell (1.0, 0.6)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 42 | 0.824 | 0 | 1381.38 | 5.838 | 0.929 | 0.449 | 32.89 | 223.20 | 2 | STOP_LOSS 3, TAKE_PROFIT 39 | CALL 15 / 495.69, PUT 27 / 885.68 |
| v3 - changed | 36 | 0.706 | 0 | 1331.83 | 12.075 | 0.944 | 0.710 | 37.00 | 62.33 | 1 | STOP_LOSS 2, TAKE_PROFIT 34 | CALL 13 / 598.69, PUT 23 / 733.14 |
| E017 | 49 | 0.961 | 0 | 1463.96 | 4.675 | 0.898 | 0.531 | 29.88 | 182.18 | 2 | STOP_LOSS 5, TAKE_PROFIT 44 | CALL 20 / 497.92, PUT 29 / 966.04 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | -49.55 | -23.11 | -72.66 |
| added | 7 | 0.00 | 155.23 | 155.23 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 3 | 86.91 | -48.31 | 38.60 |
| earlier, other side | 3 | -136.45 | 25.20 | -111.26 |

## reference: added trades (base cell)

| Date | Entry | Side | Exit | P&L |
|---|---|---|---|---|
| 2026-09-14 | 10:30:00 | CALL | STOP_LOSS | -81.23 |
| 2026-09-18 | 10:05:00 | CALL | TAKE_PROFIT | 50.71 |
| 2026-09-30 | 10:05:00 | PUT | TAKE_PROFIT | 43.22 |
| 2026-10-02 | 11:20:00 | CALL | STOP_LOSS | -57.31 |
| 2026-10-30 | 10:20:00 | CALL | STOP_LOSS | -83.33 |
| 2026-11-04 | 11:45:00 | PUT | TAKE_PROFIT | 36.19 |
| 2026-11-09 | 10:00:00 | PUT | TAKE_PROFIT | 41.66 |

Added trades' contribution -50.09 of the total difference -284.32: share 0.176

## reference: unresolved trades (every run and cell)

None.

## reference: changed days (base cell; entry identities v3, remove-only, v17)

| Date | Class | Side | v3 | remove-only | v17 | v3 exit | v17 exit | v3 P&L | v17 P&L |
|---|---|---|---|---|---|---|---|---|---|
| 2026-09-10 | earlier | - | ['10:40:00', 'PUT', 7550.0, 7540.0] | ['10:40:00', 'PUT', 7550.0, 7540.0] | ['10:25:00', 'PUT', 7545.0, 7535.0] | TAKE_PROFIT | TAKE_PROFIT | 33.86 | 37.77 |
| 2026-09-14 | added | - | None | None | ['10:30:00', 'CALL', 7650.0, 7660.0] | None | STOP_LOSS | 0.00 | -81.23 |
| 2026-09-18 | added | - | None | None | ['10:05:00', 'CALL', 7665.0, 7675.0] | None | TAKE_PROFIT | 0.00 | 50.71 |
| 2026-09-28 | earlier | - | ['10:55:00', 'CALL', 7710.0, 7720.0] | ['10:55:00', 'CALL', 7710.0, 7720.0] | ['10:45:00', 'CALL', 7725.0, 7735.0] | STOP_LOSS | STOP_LOSS | -106.88 | -121.78 |
| 2026-09-30 | added | - | None | None | ['10:05:00', 'PUT', 7665.0, 7655.0] | None | TAKE_PROFIT | 0.00 | 43.22 |
| 2026-10-01 | earlier | side switch | ['12:30:00', 'PUT', 7600.0, 7590.0] | ['13:20:00', 'PUT', 7620.0, 7610.0] | ['10:20:00', 'CALL', 7685.0, 7695.0] | TAKE_PROFIT | TAKE_PROFIT | 30.21 | 46.88 |
| 2026-10-02 | added | - | None | None | ['11:20:00', 'CALL', 7750.0, 7760.0] | None | STOP_LOSS | 0.00 | -57.31 |
| 2026-10-27 | earlier | side switch | ['10:40:00', 'PUT', 7640.0, 7630.0] | ['10:40:00', 'PUT', 7640.0, 7630.0] | ['10:00:00', 'CALL', 7745.0, 7755.0] | TAKE_PROFIT | STOP_LOSS | 39.68 | -69.98 |
| 2026-10-30 | added | - | None | None | ['10:20:00', 'CALL', 7665.0, 7675.0] | None | STOP_LOSS | 0.00 | -83.33 |
| 2026-11-04 | added | - | None | None | ['11:45:00', 'PUT', 7645.0, 7635.0] | None | TAKE_PROFIT | 0.00 | 36.19 |
| 2026-11-09 | added | - | None | None | ['10:00:00', 'PUT', 7405.0, 7395.0] | None | TAKE_PROFIT | 0.00 | 41.66 |
| 2026-11-23 | earlier | side switch | ['11:05:00', 'CALL', 7350.0, 7360.0] | None | ['10:00:00', 'PUT', 7065.0, 7055.0] | TAKE_PROFIT | TAKE_PROFIT | 54.90 | 41.22 |
| 2026-11-24 | earlier | - | ['10:45:00', 'PUT', 7000.0, 6990.0] | None | ['10:00:00', 'PUT', 7055.0, 7045.0] | TAKE_PROFIT | STOP_LOSS | 38.90 | -77.66 |

Path guards (reference, base cell): near at 60 min v3 (3, 42, 0), v17 (4, 49, 0); in the money at the close v3 (2, 42, 0), v17 (3, 49, 0)

## reference: timing and continuation (descriptive, base cell; differences v17 - v3)

| Entry-time shift | Days | Resolved | P&L difference |
|---|---|---|---|
| added | 7 | 7 | -50.09 |
| earlier by more than 60 min | 2 | 2 | 2.99 |
| earlier by up to 60 min | 4 | 4 | -237.22 |

| v3 entry at or after 12:00 | Days | Resolved | P&L difference |
|---|---|---|---|
| at or after 12:00 | 1 | 1 | 16.67 |
| before 12:00 | 5 | 5 | -250.90 |
| no v3 entry | 7 | 7 | -50.09 |

| Continuation rule TRUE for the entered side at the v17 entry step | Days | Resolved | P&L difference |
|---|---|---|---|
| True | 13 | 13 | -284.32 |

| Shift group | Days with both distances | Median distance difference (EM) |
|---|---|---|
| earlier by more than 60 min | 2 | 0.145 |
| earlier by up to 60 min | 4 | 0.018 |

Spearman (distance difference, P&L difference): 0.257, n = 6

| Date | Shift | v3 entry time | Scored | Dist v3 (EM) | Dist v17 (EM) | Dist diff | P&L diff |
|---|---|---|---|---|---|---|---|
| 2026-09-10 | earlier by up to 60 min | before 12:00 | True | 0.748 | 0.778 | 0.030 | 3.91 |
| 2026-09-14 | added | no v3 entry | True | - | 0.645 | - | -81.23 |
| 2026-09-18 | added | no v3 entry | True | - | 0.621 | - | 50.71 |
| 2026-09-28 | earlier by up to 60 min | before 12:00 | True | 0.597 | 0.621 | 0.024 | -14.91 |
| 2026-09-30 | added | no v3 entry | True | - | 0.691 | - | 43.22 |
| 2026-10-01 | earlier by more than 60 min | at or after 12:00 | True | 0.694 | 0.640 | -0.054 | 16.67 |
| 2026-10-02 | added | no v3 entry | True | - | 0.621 | - | -57.31 |
| 2026-10-27 | earlier by up to 60 min | before 12:00 | True | 0.746 | 0.691 | -0.054 | -109.66 |
| 2026-10-30 | added | no v3 entry | True | - | 0.701 | - | -83.33 |
| 2026-11-04 | added | no v3 entry | True | - | 0.733 | - | 36.19 |
| 2026-11-09 | added | no v3 entry | True | - | 0.975 | - | 41.66 |
| 2026-11-23 | earlier by more than 60 min | before 12:00 | True | 0.969 | 1.313 | 0.344 | -13.68 |
| 2026-11-24 | earlier by up to 60 min | before 12:00 | True | 1.289 | 1.301 | 0.012 | -116.56 |

## Reference criteria (fixed before the run)

| # | Pass | Detail |
|---|---|---|
| 1 | no | net P&L E017 477.00 vs v3 761.32 |
| 2 | no | E017 not below v3 in 1 resolved cell(s) of 4 |
| 3 | no | profit factor E017 1.443 vs v3 2.100 |
| 4 | no | max drawdown E017 211.46 vs v3 199.13 |
| 5 | no | expectancy (resolved trades) E017 9.73 vs v3 18.13 |
| 6 | yes | trades E017 49 vs v3 42 (band 80-120 %) |
| 7 | no | changed days 13: better 6, worse 7, ties 0 |
| 8 | no | near at 60 min: E017 4/49 (missing 0) vs v3 3/42 (missing 0) |

Minimum v3 trades: 42 (INSUFFICIENT below 20)
Verdict: **NOT VALIDATED**

# Period: combined (2026-04-01..2026-11-24)

## combined, cell (1.0, 1.0) (base)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 111 | 0.760 | 0 | 286.18 | 1.096 | 0.694 | 0.484 | 2.58 | 1058.46 | 4 | STOP_LOSS 34, TAKE_PROFIT 77 | CALL 49 / 69.98, PUT 62 / 216.20 |
| v3 - changed | 88 | 0.603 | 0 | 637.96 | 1.308 | 0.716 | 0.519 | 7.25 | 330.37 | 2 | STOP_LOSS 25, TAKE_PROFIT 63 | CALL 39 / 378.76, PUT 49 / 259.20 |
| E017 | 128 | 0.877 | 0 | 317.31 | 1.093 | 0.680 | 0.515 | 2.48 | 540.07 | 3 | STOP_LOSS 41, TAKE_PROFIT 87 | CALL 55 / 165.81, PUT 73 / 151.50 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 22 | 261.20 | -98.16 | 163.04 |
| later, other side | 1 | 90.59 | 26.98 | 117.57 |
| added | 17 | 0.00 | -249.47 | -249.47 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 12 | 345.77 | -25.80 | 319.97 |
| earlier, other side | 10 | -84.58 | -72.36 | -156.94 |

## combined, cell (0.6, 0.6)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 111 | 0.760 | 0 | -437.13 | 0.786 | 0.658 | 0.409 | -3.94 | 774.74 | 4 | STOP_LOSS 38, TAKE_PROFIT 73 | CALL 49 / -198.48, PUT 62 / -238.65 |
| v3 - changed | 88 | 0.603 | 0 | -65.99 | 0.953 | 0.682 | 0.445 | -0.75 | 236.24 | 3 | STOP_LOSS 28, TAKE_PROFIT 60 | CALL 39 / 99.81, PUT 49 / -165.80 |
| E017 | 128 | 0.877 | 0 | -395.30 | 0.824 | 0.656 | 0.432 | -3.09 | 519.03 | 3 | STOP_LOSS 44, TAKE_PROFIT 84 | CALL 55 / -90.67, PUT 73 / -304.62 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 22 | 312.79 | -132.27 | 180.51 |
| later, other side | 1 | 58.35 | 12.19 | 70.54 |
| added | 17 | 0.00 | -209.22 | -209.22 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 12 | 251.91 | -57.73 | 194.18 |
| earlier, other side | 10 | 60.88 | -74.54 | -13.67 |

## combined, cell (0.6, 1.0)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 111 | 0.760 | 0 | -3611.86 | 0.152 | 0.270 | 0.410 | -32.54 | 3632.35 | 23 | STOP_LOSS 81, TAKE_PROFIT 30 | CALL 49 / -1913.37, PUT 62 / -1698.49 |
| v3 - changed | 88 | 0.603 | 0 | -2720.98 | 0.158 | 0.261 | 0.447 | -30.92 | 2720.98 | 16 | STOP_LOSS 65, TAKE_PROFIT 23 | CALL 39 / -1305.57, PUT 49 / -1415.41 |
| E017 | 128 | 0.877 | 0 | -3828.33 | 0.171 | 0.281 | 0.438 | -29.91 | 3828.33 | 11 | STOP_LOSS 92, TAKE_PROFIT 36 | CALL 55 / -1818.22, PUT 73 / -2010.11 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 22 | 776.78 | -516.01 | 260.77 |
| later, other side | 1 | 114.10 | -29.23 | 84.88 |
| added | 17 | 0.00 | -562.11 | -562.11 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 12 | 544.86 | -140.24 | 404.62 |
| earlier, other side | 10 | 231.92 | -375.77 | -143.85 |

## combined, cell (1.0, 0.6)

| Arm | Trades | Trades per day | Unresolved | Net P&L | Profit factor | Win rate | Avg win / |avg loss| | Expectancy | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 111 | 0.760 | 0 | 2201.83 | 2.342 | 0.829 | 0.484 | 19.84 | 482.22 | 3 | STOP_LOSS 19, TAKE_PROFIT 92 | CALL 49 / 716.42, PUT 62 / 1485.42 |
| v3 - changed | 88 | 0.603 | 0 | 2099.94 | 2.945 | 0.852 | 0.511 | 23.86 | 210.09 | 2 | STOP_LOSS 13, TAKE_PROFIT 75 | CALL 39 / 990.78, PUT 49 / 1109.16 |
| E017 | 128 | 0.877 | 0 | 3020.08 | 2.912 | 0.852 | 0.508 | 23.59 | 182.18 | 2 | STOP_LOSS 19, TAKE_PROFIT 109 | CALL 55 / 1202.08, PUT 73 / 1818.00 |

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 22 | -63.88 | 544.94 | 481.07 |
| later, other side | 1 | -38.02 | 30.26 | -7.75 |
| added | 17 | 0.00 | 344.93 | 344.93 |

| Earlier group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 12 | 119.49 | 339.05 | 458.55 |
| earlier, other side | 10 | -183.37 | 205.89 | 22.52 |

## combined: added trades (base cell)

| Date | Entry | Side | Exit | P&L |
|---|---|---|---|---|
| 2026-04-24 | 11:55:00 | PUT | TAKE_PROFIT | 40.81 |
| 2026-05-15 | 10:20:00 | PUT | TAKE_PROFIT | 42.29 |
| 2026-06-08 | 11:05:00 | PUT | STOP_LOSS | -85.41 |
| 2026-06-11 | 10:00:00 | PUT | STOP_LOSS | -78.16 |
| 2026-06-12 | 10:05:00 | PUT | TAKE_PROFIT | 41.75 |
| 2026-06-18 | 10:50:00 | PUT | STOP_LOSS | -71.29 |
| 2026-06-24 | 11:00:00 | PUT | STOP_LOSS | -69.58 |
| 2026-07-14 | 10:40:00 | PUT | TAKE_PROFIT | 37.15 |
| 2026-07-27 | 10:00:00 | CALL | TAKE_PROFIT | 58.53 |
| 2026-07-30 | 10:00:00 | PUT | STOP_LOSS | -115.44 |
| 2026-09-14 | 10:30:00 | CALL | STOP_LOSS | -81.23 |
| 2026-09-18 | 10:05:00 | CALL | TAKE_PROFIT | 50.71 |
| 2026-09-30 | 10:05:00 | PUT | TAKE_PROFIT | 43.22 |
| 2026-10-02 | 11:20:00 | CALL | STOP_LOSS | -57.31 |
| 2026-10-30 | 10:20:00 | CALL | STOP_LOSS | -83.33 |
| 2026-11-04 | 11:45:00 | PUT | TAKE_PROFIT | 36.19 |
| 2026-11-09 | 10:00:00 | PUT | TAKE_PROFIT | 41.66 |

Added trades' contribution -249.47 of the total difference 31.14: share -8.012

## combined: unresolved trades (every run and cell)

None.

## combined: changed days (base cell; entry identities v3, remove-only, v17)

| Date | Class | Side | v3 | remove-only | v17 | v3 exit | v17 exit | v3 P&L | v17 P&L |
|---|---|---|---|---|---|---|---|---|---|
| 2026-04-13 | earlier | - | ['10:05:00', 'PUT', 6745.0, 6735.0] | ['10:05:00', 'PUT', 6745.0, 6735.0] | ['10:00:00', 'PUT', 6745.0, 6735.0] | TAKE_PROFIT | TAKE_PROFIT | 44.58 | 42.78 |
| 2026-04-24 | added | - | None | None | ['11:55:00', 'PUT', 7115.0, 7105.0] | None | TAKE_PROFIT | 0.00 | 40.81 |
| 2026-05-06 | earlier | side switch | ['12:55:00', 'CALL', 7365.0, 7375.0] | ['12:55:00', 'CALL', 7365.0, 7375.0] | ['10:50:00', 'PUT', 7290.0, 7280.0] | STOP_LOSS | TAKE_PROFIT | -89.09 | 32.33 |
| 2026-05-07 | earlier | - | ['12:20:00', 'CALL', 7380.0, 7390.0] | ['12:20:00', 'CALL', 7380.0, 7390.0] | ['12:05:00', 'CALL', 7395.0, 7405.0] | STOP_LOSS | TAKE_PROFIT | -51.87 | 40.60 |
| 2026-05-15 | added | - | None | None | ['10:20:00', 'PUT', 7375.0, 7365.0] | None | TAKE_PROFIT | 0.00 | 42.29 |
| 2026-05-18 | later, other side | side switch | ['12:25:00', 'PUT', 7340.0, 7330.0] | None | ['14:20:00', 'CALL', 7390.0, 7400.0] | STOP_LOSS | TAKE_PROFIT | -90.59 | 26.98 |
| 2026-05-19 | earlier | - | ['10:20:00', 'CALL', 7395.0, 7405.0] | ['10:20:00', 'CALL', 7395.0, 7405.0] | ['10:15:00', 'CALL', 7400.0, 7410.0] | STOP_LOSS | STOP_LOSS | -86.56 | -92.19 |
| 2026-05-21 | earlier | side switch | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:05:00', 'PUT', 7360.0, 7350.0] | TAKE_PROFIT | STOP_LOSS | 39.34 | -74.81 |
| 2026-05-27 | earlier | - | ['12:40:00', 'PUT', 7480.0, 7470.0] | ['12:40:00', 'PUT', 7480.0, 7470.0] | ['10:05:00', 'PUT', 7475.0, 7465.0] | STOP_LOSS | STOP_LOSS | -84.45 | -66.03 |
| 2026-06-08 | added | - | None | None | ['11:05:00', 'PUT', 7405.0, 7395.0] | None | STOP_LOSS | 0.00 | -85.41 |
| 2026-06-09 | earlier | side switch | ['11:15:00', 'PUT', 7330.0, 7320.0] | ['14:10:00', 'PUT', 7310.0, 7300.0] | ['10:45:00', 'CALL', 7450.0, 7460.0] | STOP_LOSS | TAKE_PROFIT | -150.27 | 52.93 |
| 2026-06-11 | added | - | None | None | ['10:00:00', 'PUT', 7220.0, 7210.0] | None | STOP_LOSS | 0.00 | -78.16 |
| 2026-06-12 | added | - | None | None | ['10:05:00', 'PUT', 7325.0, 7315.0] | None | TAKE_PROFIT | 0.00 | 41.75 |
| 2026-06-17 | earlier | - | ['14:05:00', 'CALL', 7485.0, 7495.0] | ['14:05:00', 'CALL', 7485.0, 7495.0] | ['10:45:00', 'CALL', 7555.0, 7565.0] | STOP_LOSS | TAKE_PROFIT | -189.82 | 44.03 |
| 2026-06-18 | added | - | None | None | ['10:50:00', 'PUT', 7450.0, 7440.0] | None | STOP_LOSS | 0.00 | -71.29 |
| 2026-06-24 | added | - | None | None | ['11:00:00', 'PUT', 7365.0, 7355.0] | None | STOP_LOSS | 0.00 | -69.58 |
| 2026-06-30 | earlier | - | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:00:00', 'PUT', 7405.0, 7395.0] | STOP_LOSS | TAKE_PROFIT | -61.47 | 35.82 |
| 2026-07-01 | earlier | - | ['10:05:00', 'PUT', 7425.0, 7415.0] | ['10:05:00', 'PUT', 7425.0, 7415.0] | ['10:00:00', 'PUT', 7425.0, 7415.0] | TAKE_PROFIT | TAKE_PROFIT | 36.69 | 43.74 |
| 2026-07-14 | added | - | None | None | ['10:40:00', 'PUT', 7495.0, 7485.0] | None | TAKE_PROFIT | 0.00 | 37.15 |
| 2026-07-20 | earlier | - | ['10:15:00', 'CALL', 7530.0, 7540.0] | ['10:15:00', 'CALL', 7530.0, 7540.0] | ['10:00:00', 'CALL', 7535.0, 7545.0] | TAKE_PROFIT | TAKE_PROFIT | 45.90 | 51.58 |
| 2026-07-27 | added | - | None | None | ['10:00:00', 'CALL', 7495.0, 7505.0] | None | TAKE_PROFIT | 0.00 | 58.53 |
| 2026-07-29 | earlier | side switch | ['13:05:00', 'PUT', 7335.0, 7325.0] | None | ['10:00:00', 'CALL', 7455.0, 7465.0] | TAKE_PROFIT | TAKE_PROFIT | 43.49 | 49.27 |
| 2026-07-30 | added | - | None | None | ['10:00:00', 'PUT', 7345.0, 7335.0] | None | STOP_LOSS | 0.00 | -115.44 |
| 2026-08-03 | earlier | - | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:05:00', 'PUT', 7505.0, 7495.0] | TAKE_PROFIT | TAKE_PROFIT | 35.35 | 35.54 |
| 2026-08-04 | earlier | side switch | ['14:10:00', 'CALL', 7765.0, 7775.0] | None | ['10:05:00', 'PUT', 7610.0, 7600.0] | TAKE_PROFIT | TAKE_PROFIT | 38.34 | 35.81 |
| 2026-08-07 | earlier | side switch | ['10:20:00', 'PUT', 7695.0, 7685.0] | ['10:20:00', 'PUT', 7695.0, 7685.0] | ['10:15:00', 'CALL', 7765.0, 7775.0] | TAKE_PROFIT | STOP_LOSS | 41.02 | -128.61 |
| 2026-08-13 | earlier | side switch | ['10:45:00', 'CALL', 7850.0, 7860.0] | ['10:45:00', 'CALL', 7850.0, 7860.0] | ['10:05:00', 'PUT', 7755.0, 7745.0] | TAKE_PROFIT | STOP_LOSS | 36.96 | -57.39 |
| 2026-09-10 | earlier | - | ['10:40:00', 'PUT', 7550.0, 7540.0] | ['10:40:00', 'PUT', 7550.0, 7540.0] | ['10:25:00', 'PUT', 7545.0, 7535.0] | TAKE_PROFIT | TAKE_PROFIT | 33.86 | 37.77 |
| 2026-09-14 | added | - | None | None | ['10:30:00', 'CALL', 7650.0, 7660.0] | None | STOP_LOSS | 0.00 | -81.23 |
| 2026-09-18 | added | - | None | None | ['10:05:00', 'CALL', 7665.0, 7675.0] | None | TAKE_PROFIT | 0.00 | 50.71 |
| 2026-09-28 | earlier | - | ['10:55:00', 'CALL', 7710.0, 7720.0] | ['10:55:00', 'CALL', 7710.0, 7720.0] | ['10:45:00', 'CALL', 7725.0, 7735.0] | STOP_LOSS | STOP_LOSS | -106.88 | -121.78 |
| 2026-09-30 | added | - | None | None | ['10:05:00', 'PUT', 7665.0, 7655.0] | None | TAKE_PROFIT | 0.00 | 43.22 |
| 2026-10-01 | earlier | side switch | ['12:30:00', 'PUT', 7600.0, 7590.0] | ['13:20:00', 'PUT', 7620.0, 7610.0] | ['10:20:00', 'CALL', 7685.0, 7695.0] | TAKE_PROFIT | TAKE_PROFIT | 30.21 | 46.88 |
| 2026-10-02 | added | - | None | None | ['11:20:00', 'CALL', 7750.0, 7760.0] | None | STOP_LOSS | 0.00 | -57.31 |
| 2026-10-27 | earlier | side switch | ['10:40:00', 'PUT', 7640.0, 7630.0] | ['10:40:00', 'PUT', 7640.0, 7630.0] | ['10:00:00', 'CALL', 7745.0, 7755.0] | TAKE_PROFIT | STOP_LOSS | 39.68 | -69.98 |
| 2026-10-30 | added | - | None | None | ['10:20:00', 'CALL', 7665.0, 7675.0] | None | STOP_LOSS | 0.00 | -83.33 |
| 2026-11-04 | added | - | None | None | ['11:45:00', 'PUT', 7645.0, 7635.0] | None | TAKE_PROFIT | 0.00 | 36.19 |
| 2026-11-09 | added | - | None | None | ['10:00:00', 'PUT', 7405.0, 7395.0] | None | TAKE_PROFIT | 0.00 | 41.66 |
| 2026-11-23 | earlier | side switch | ['11:05:00', 'CALL', 7350.0, 7360.0] | None | ['10:00:00', 'PUT', 7065.0, 7055.0] | TAKE_PROFIT | TAKE_PROFIT | 54.90 | 41.22 |
| 2026-11-24 | earlier | - | ['10:45:00', 'PUT', 7000.0, 6990.0] | None | ['10:00:00', 'PUT', 7055.0, 7045.0] | TAKE_PROFIT | STOP_LOSS | 38.90 | -77.66 |

Path guards (combined, base cell): near at 60 min v3 (16, 111, 0), v17 (16, 128, 0); in the money at the close v3 (7, 111, 0), v17 (8, 128, 0)

## combined: timing and continuation (descriptive, base cell; differences v17 - v3)

| Entry-time shift | Days | Resolved | P&L difference |
|---|---|---|---|
| added | 17 | 17 | -249.47 |
| earlier by more than 60 min | 7 | 7 | 379.93 |
| earlier by up to 60 min | 15 | 15 | -216.89 |
| later | 1 | 1 | 117.57 |

| v3 entry at or after 12:00 | Days | Resolved | P&L difference |
|---|---|---|---|
| at or after 12:00 | 8 | 8 | 603.64 |
| before 12:00 | 15 | 15 | -323.03 |
| no v3 entry | 17 | 17 | -249.47 |

| Continuation rule TRUE for the entered side at the v17 entry step | Days | Resolved | P&L difference |
|---|---|---|---|
| True | 40 | 40 | 31.14 |

| Shift group | Days with both distances | Median distance difference (EM) |
|---|---|---|
| earlier by more than 60 min | 7 | 0.079 |
| earlier by up to 60 min | 15 | 0.005 |
| later | 1 | -0.116 |

Spearman (distance difference, P&L difference): -0.161, n = 23

| Date | Shift | v3 entry time | Scored | Dist v3 (EM) | Dist v17 (EM) | Dist diff | P&L diff |
|---|---|---|---|---|---|---|---|
| 2026-04-13 | earlier by up to 60 min | before 12:00 | True | 0.874 | 0.879 | 0.005 | -1.80 |
| 2026-04-24 | added | no v3 entry | True | - | 0.719 | - | 40.81 |
| 2026-05-06 | earlier by more than 60 min | at or after 12:00 | True | 0.593 | 0.739 | 0.146 | 121.42 |
| 2026-05-07 | earlier by up to 60 min | at or after 12:00 | True | 0.635 | 0.590 | -0.045 | 92.47 |
| 2026-05-15 | added | no v3 entry | True | - | 0.784 | - | 42.29 |
| 2026-05-18 | later | at or after 12:00 | True | 0.724 | 0.608 | -0.116 | 117.57 |
| 2026-05-19 | earlier by up to 60 min | before 12:00 | True | 0.664 | 0.668 | 0.004 | -5.63 |
| 2026-05-21 | earlier by up to 60 min | before 12:00 | True | 0.666 | 0.745 | 0.079 | -114.15 |
| 2026-05-27 | earlier by more than 60 min | at or after 12:00 | True | 0.668 | 0.709 | 0.042 | 18.43 |
| 2026-06-08 | added | no v3 entry | True | - | 0.745 | - | -85.41 |
| 2026-06-09 | earlier by up to 60 min | before 12:00 | True | 0.772 | 0.663 | -0.108 | 203.19 |
| 2026-06-11 | added | no v3 entry | True | - | 0.932 | - | -78.16 |
| 2026-06-12 | added | no v3 entry | True | - | 0.847 | - | 41.75 |
| 2026-06-17 | earlier by more than 60 min | at or after 12:00 | True | 0.517 | 0.597 | 0.079 | 233.85 |
| 2026-06-18 | added | no v3 entry | True | - | 0.702 | - | -71.29 |
| 2026-06-24 | added | no v3 entry | True | - | 0.792 | - | -69.58 |
| 2026-06-30 | earlier by up to 60 min | before 12:00 | True | 0.747 | 0.787 | 0.041 | 97.28 |
| 2026-07-01 | earlier by up to 60 min | before 12:00 | True | 0.746 | 0.721 | -0.026 | 7.06 |
| 2026-07-14 | added | no v3 entry | True | - | 0.706 | - | 37.15 |
| 2026-07-20 | earlier by up to 60 min | before 12:00 | True | 0.679 | 0.641 | -0.038 | 5.68 |
| 2026-07-27 | added | no v3 entry | True | - | 0.655 | - | 58.53 |
| 2026-07-29 | earlier by more than 60 min | at or after 12:00 | True | 0.756 | 0.694 | -0.062 | 5.78 |
| 2026-07-30 | added | no v3 entry | True | - | 0.792 | - | -115.44 |
| 2026-08-03 | earlier by up to 60 min | before 12:00 | True | 0.713 | 0.725 | 0.011 | 0.19 |
| 2026-08-04 | earlier by more than 60 min | at or after 12:00 | True | 0.518 | 0.732 | 0.214 | -2.53 |
| 2026-08-07 | earlier by up to 60 min | before 12:00 | True | 0.680 | 0.630 | -0.050 | -169.63 |
| 2026-08-13 | earlier by up to 60 min | before 12:00 | True | 0.629 | 0.741 | 0.112 | -94.35 |
| 2026-09-10 | earlier by up to 60 min | before 12:00 | True | 0.748 | 0.778 | 0.030 | 3.91 |
| 2026-09-14 | added | no v3 entry | True | - | 0.645 | - | -81.23 |
| 2026-09-18 | added | no v3 entry | True | - | 0.621 | - | 50.71 |
| 2026-09-28 | earlier by up to 60 min | before 12:00 | True | 0.597 | 0.621 | 0.024 | -14.91 |
| 2026-09-30 | added | no v3 entry | True | - | 0.691 | - | 43.22 |
| 2026-10-01 | earlier by more than 60 min | at or after 12:00 | True | 0.694 | 0.640 | -0.054 | 16.67 |
| 2026-10-02 | added | no v3 entry | True | - | 0.621 | - | -57.31 |
| 2026-10-27 | earlier by up to 60 min | before 12:00 | True | 0.746 | 0.691 | -0.054 | -109.66 |
| 2026-10-30 | added | no v3 entry | True | - | 0.701 | - | -83.33 |
| 2026-11-04 | added | no v3 entry | True | - | 0.733 | - | 36.19 |
| 2026-11-09 | added | no v3 entry | True | - | 0.975 | - | 41.66 |
| 2026-11-23 | earlier by more than 60 min | before 12:00 | True | 0.969 | 1.313 | 0.344 | -13.68 |
| 2026-11-24 | earlier by up to 60 min | before 12:00 | True | 1.289 | 1.301 | 0.012 | -116.56 |


