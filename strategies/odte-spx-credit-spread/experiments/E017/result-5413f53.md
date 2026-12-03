# E017 trend continuation vs v3 (development dates only)

## Checks

| Check | Result | Detail |
|---|---|---|
| runs: development period and dates, clean commit, hashes, configs | PASS | 8 runs |
| baseline development trace has no duplicate step | PASS | 6650 steps |
| both (1,1) traces aligned with the baseline by date and time (no missing or duplicate) | PASS | 6650 steps each |
| v3 step parity with the D015 baseline (decision, reason, side, candidate, candidates, scores, rule results, and every fact except the four momentum fields) | PASS | 6650 steps |
| fact parity: the four momentum facts in the v3 (1,1) trace equal the candle preview | PASS | 6650 steps |
| fact parity: the four momentum facts in the E017 (1,1) trace equal the candle preview | PASS | 6410 of 6650 steps with facts |
| identities file equals the preview regenerated from the candles | PASS | identical |
| state groups' scoring counts sum to the activations | PASS | sum equal |
| preview matches the expectation | PASS | 79 trades; 27 changed days; remove-only 4 |
| at most one trade per date in every run | PASS | 8 runs |
| v3 (1,1) entries equal the preview | PASS | 69 trades |
| E017 (1,1) entries equal the preview | PASS | 79 trades |
| every other cell's entries equal its own (1,1) run | PASS | 6 cell runs |
| E017 trace: new rule results agree with the facts; old rules absent | PASS | 6650 steps |
| control reproduces the D015 baseline's development trades (with P&L) | PASS | 69 trades |
| unchanged days equal in entry fill, exit time, exit reason and net P&L, every cell | PASS | 68 days x 4 cells |

Checks: PASS

## Preview counts

| Count | Value |
|---|---|
| development days | 95 |
| v3 trades | 69 |
| E017 trades | 79 |
| remove-only trades | 66 |
| earlier | 16 |
| later, same side | 0 |
| later, other side | 1 |
| same step, other side | 0 |
| same step, changed strikes | 0 |
| added | 10 |
| removed | 0 |
| earlier, same side | 9 |
| earlier, other side | 7 |
| activations CALL | 133 |
| activations PUT | 130 |
| activations at 10:00 CALL | 5 |
| activations at 10:00 PUT | 9 |
| activations with the VWAP side | 239 |
| remove-only changed | 4 |
| remove-only earlier | 0 |
| remove-only later, same side | 1 |
| remove-only later, other side | 0 |
| remove-only same step, other side | 0 |
| remove-only same step, changed strikes | 0 |
| remove-only added | 0 |
| remove-only removed | 3 |
| tie breaks | 0 |
| differs from remove-only | 27 |
| 10:00 steps | 95 |
| 10:00 steps with the facts | 91 |
| trace steps with the facts | 6410 |
| trace steps | 6650 |
| entry time shifts (min) | [-245, -200, -185, -155, -125, -40, -35, -30, -25, -15, -15, -15, -5, -5, -5, -5, 115] |

## Momentum groups over window steps (total / scoring by the continuation rule of that trend)

| Trend | Group | Steps | Scoring steps |
|---|---|---|---|
| up | not decelerating | 7 | 7 |
| up | deceleration | 8 | 8 |
| up | stall | 131 | 58 |
| up | reversal | 9 | 0 |
| up | previous window with the trend but below 0.16 | 2712 | 57 |
| down | not decelerating | 12 | 12 |
| down | deceleration | 10 | 10 |
| down | stall | 119 | 44 |
| down | reversal | 26 | 0 |
| down | previous window with the trend but below 0.16 | 2542 | 67 |

## Changed days: entry identities (v3, remove-only, E017)

| Date | Class | Side | v3 | remove-only | E017 | E017 vs remove-only |
|---|---|---|---|---|---|---|
| 2026-04-13 | earlier | - | ['10:05:00', 'PUT', 6745.0, 6735.0] | ['10:05:00', 'PUT', 6745.0, 6735.0] | ['10:00:00', 'PUT', 6745.0, 6735.0] | differs |
| 2026-04-24 | added | - | None | None | ['11:55:00', 'PUT', 7115.0, 7105.0] | differs |
| 2026-05-06 | earlier | side switch | ['12:55:00', 'CALL', 7365.0, 7375.0] | ['12:55:00', 'CALL', 7365.0, 7375.0] | ['10:50:00', 'PUT', 7290.0, 7280.0] | differs |
| 2026-05-07 | earlier | - | ['12:20:00', 'CALL', 7380.0, 7390.0] | ['12:20:00', 'CALL', 7380.0, 7390.0] | ['12:05:00', 'CALL', 7395.0, 7405.0] | differs |
| 2026-05-15 | added | - | None | None | ['10:20:00', 'PUT', 7375.0, 7365.0] | differs |
| 2026-05-18 | later, other side | side switch | ['12:25:00', 'PUT', 7340.0, 7330.0] | None | ['14:20:00', 'CALL', 7390.0, 7400.0] | differs |
| 2026-05-19 | earlier | - | ['10:20:00', 'CALL', 7395.0, 7405.0] | ['10:20:00', 'CALL', 7395.0, 7405.0] | ['10:15:00', 'CALL', 7400.0, 7410.0] | differs |
| 2026-05-21 | earlier | side switch | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:05:00', 'PUT', 7360.0, 7350.0] | differs |
| 2026-05-27 | earlier | - | ['12:40:00', 'PUT', 7480.0, 7470.0] | ['12:40:00', 'PUT', 7480.0, 7470.0] | ['10:05:00', 'PUT', 7475.0, 7465.0] | differs |
| 2026-06-08 | added | - | None | None | ['11:05:00', 'PUT', 7405.0, 7395.0] | differs |
| 2026-06-09 | earlier | side switch | ['11:15:00', 'PUT', 7330.0, 7320.0] | ['14:10:00', 'PUT', 7310.0, 7300.0] | ['10:45:00', 'CALL', 7450.0, 7460.0] | differs |
| 2026-06-11 | added | - | None | None | ['10:00:00', 'PUT', 7220.0, 7210.0] | differs |
| 2026-06-12 | added | - | None | None | ['10:05:00', 'PUT', 7325.0, 7315.0] | differs |
| 2026-06-17 | earlier | - | ['14:05:00', 'CALL', 7485.0, 7495.0] | ['14:05:00', 'CALL', 7485.0, 7495.0] | ['10:45:00', 'CALL', 7555.0, 7565.0] | differs |
| 2026-06-18 | added | - | None | None | ['10:50:00', 'PUT', 7450.0, 7440.0] | differs |
| 2026-06-24 | added | - | None | None | ['11:00:00', 'PUT', 7365.0, 7355.0] | differs |
| 2026-06-30 | earlier | - | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:00:00', 'PUT', 7405.0, 7395.0] | differs |
| 2026-07-01 | earlier | - | ['10:05:00', 'PUT', 7425.0, 7415.0] | ['10:05:00', 'PUT', 7425.0, 7415.0] | ['10:00:00', 'PUT', 7425.0, 7415.0] | differs |
| 2026-07-14 | added | - | None | None | ['10:40:00', 'PUT', 7495.0, 7485.0] | differs |
| 2026-07-20 | earlier | - | ['10:15:00', 'CALL', 7530.0, 7540.0] | ['10:15:00', 'CALL', 7530.0, 7540.0] | ['10:00:00', 'CALL', 7535.0, 7545.0] | differs |
| 2026-07-27 | added | - | None | None | ['10:00:00', 'CALL', 7495.0, 7505.0] | differs |
| 2026-07-29 | earlier | side switch | ['13:05:00', 'PUT', 7335.0, 7325.0] | None | ['10:00:00', 'CALL', 7455.0, 7465.0] | differs |
| 2026-07-30 | added | - | None | None | ['10:00:00', 'PUT', 7345.0, 7335.0] | differs |
| 2026-08-03 | earlier | - | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:05:00', 'PUT', 7505.0, 7495.0] | differs |
| 2026-08-04 | earlier | side switch | ['14:10:00', 'CALL', 7765.0, 7775.0] | None | ['10:05:00', 'PUT', 7610.0, 7600.0] | differs |
| 2026-08-07 | earlier | side switch | ['10:20:00', 'PUT', 7695.0, 7685.0] | ['10:20:00', 'PUT', 7695.0, 7685.0] | ['10:15:00', 'CALL', 7765.0, 7775.0] | differs |
| 2026-08-13 | earlier | side switch | ['10:45:00', 'CALL', 7850.0, 7860.0] | ['10:45:00', 'CALL', 7850.0, 7860.0] | ['10:05:00', 'PUT', 7755.0, 7745.0] | differs |

Entries at 10:00: v3 31, E017 39; 10:00 steps where each new rule is TRUE (E017 trace): call-down-continuation 5, put-up-continuation 9

## Momentum groups from the traced E017 run (total / scoring)

| Trend | Group | Steps | Scoring steps |
|---|---|---|---|
| up | not decelerating | 7 | 7 |
| up | deceleration | 8 | 8 |
| up | stall | 131 | 58 |
| up | reversal | 9 | 0 |
| up | previous window with the trend but below 0.16 | 2712 | 57 |
| down | not decelerating | 12 | 12 |
| down | deceleration | 10 | 10 |
| down | stall | 119 | 44 |
| down | reversal | 26 | 0 |
| down | previous window with the trend but below 0.16 | 2542 | 67 |

## Unresolved trades (every run and cell)

None.

## Pricing cell (entry, mark) = (1.0, 1.0) (base)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -475.14 | 0.623 | 42.23 | -88.11 | -6.89 | 0.793 | 1058.46 | 4 | STOP_LOSS 26, TAKE_PROFIT 43 | CALL 34 / -242.88, PUT 35 / -232.26 |
| v3 - changed | 52 | 0 | -32.68 | 0.654 | 42.77 | -82.60 | -0.63 | 0.978 | 330.37 | 2 | STOP_LOSS 18, TAKE_PROFIT 34 | CALL 26 / 13.93, PUT 26 / -46.61 |
| E017 | 79 | 0 | -159.68 | 0.646 | 42.47 | -83.06 | -2.02 | 0.931 | 540.07 | 3 | STOP_LOSS 28, TAKE_PROFIT 51 | CALL 35 / 117.04, PUT 44 / -276.72 |

Decomposition by class (removal = minus v3's original trades; addition = E017's trades):

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 16 | 351.88 | 45.39 | 397.27 |
| later, other side | 1 | 90.59 | 26.98 | 117.57 |
| added | 10 | 0.00 | -199.38 | -199.38 |

Earlier entries by side (description only; the criteria are unchanged):

| Group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | 311.66 | 135.87 | 447.53 |
| earlier, other side | 7 | 40.21 | -90.48 | -50.26 |

## Pricing cell (entry, mark) = (0.6, 0.6)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -600.12 | 0.594 | 21.71 | -53.22 | -8.70 | 0.597 | 774.74 | 4 | STOP_LOSS 28, TAKE_PROFIT 41 | CALL 34 / -328.83, PUT 35 / -271.29 |
| v3 - changed | 52 | 0 | -193.63 | 0.635 | 22.08 | -48.54 | -3.72 | 0.790 | 233.31 | 3 | STOP_LOSS 19, TAKE_PROFIT 33 | CALL 26 / -69.73, PUT 26 / -123.90 |
| E017 | 79 | 0 | -355.16 | 0.633 | 21.87 | -49.96 | -4.50 | 0.755 | 421.61 | 3 | STOP_LOSS 29, TAKE_PROFIT 50 | CALL 35 / -42.58, PUT 44 / -312.58 |

Decomposition by class (removal = minus v3's original trades; addition = E017's trades):

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 16 | 348.14 | -22.55 | 325.59 |
| later, other side | 1 | 58.35 | 12.19 | 70.54 |
| added | 10 | 0.00 | -151.16 | -151.16 |

Earlier entries by side (description only; the criteria are unchanged):

| Group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | 223.00 | 51.27 | 274.27 |
| earlier, other side | 7 | 125.14 | -73.82 | 51.32 |

## Pricing cell (entry, mark) = (0.6, 1.0)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -2785.36 | 0.174 | 21.46 | -53.38 | -40.37 | 0.085 | 2807.69 | 23 | STOP_LOSS 57, TAKE_PROFIT 12 | CALL 34 / -1571.29, PUT 35 / -1214.07 |
| v3 - changed | 52 | 0 | -1997.17 | 0.154 | 22.27 | -49.44 | -38.41 | 0.082 | 2019.50 | 16 | STOP_LOSS 44, TAKE_PROFIT 8 | CALL 26 / -1078.44, PUT 26 / -918.73 |
| E017 | 79 | 0 | -2614.89 | 0.241 | 22.26 | -50.63 | -33.10 | 0.139 | 2637.22 | 11 | STOP_LOSS 60, TAKE_PROFIT 19 | CALL 35 / -1244.30, PUT 44 / -1370.59 |

Decomposition by class (removal = minus v3's original trades; addition = E017's trades):

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 16 | 674.08 | -236.17 | 437.91 |
| later, other side | 1 | 114.10 | -29.23 | 84.88 |
| added | 10 | 0.00 | -352.32 | -352.32 |

Earlier entries by side (description only; the criteria are unchanged):

| Group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | 473.80 | -4.20 | 469.60 |
| earlier, other side | 7 | 200.28 | -231.97 | -31.69 |

## Pricing cell (entry, mark) = (1.0, 0.6)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | 820.46 | 0.768 | 41.05 | -84.69 | 11.89 | 1.605 | 482.22 | 3 | STOP_LOSS 16, TAKE_PROFIT 53 | CALL 34 / 220.72, PUT 35 / 599.73 |
| v3 - changed | 52 | 0 | 768.11 | 0.788 | 42.13 | -87.20 | 14.77 | 1.801 | 210.09 | 2 | STOP_LOSS 11, TAKE_PROFIT 41 | CALL 26 / 392.09, PUT 26 / 376.02 |
| E017 | 79 | 0 | 1556.12 | 0.823 | 42.12 | -84.39 | 19.70 | 2.317 | 178.18 | 2 | STOP_LOSS 14, TAKE_PROFIT 65 | CALL 35 / 704.16, PUT 44 / 851.96 |

Decomposition by class (removal = minus v3's original trades; addition = E017's trades):

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 16 | -14.33 | 568.06 | 553.73 |
| later, other side | 1 | -38.02 | 30.26 | -7.75 |
| added | 10 | 0.00 | 189.70 | 189.70 |

Earlier entries by side (description only; the criteria are unchanged):

| Group | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier, same side | 9 | 32.58 | 387.36 | 419.95 |
| earlier, other side | 7 | -46.91 | 180.69 | 133.78 |

## Added trades (base cell)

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

## Changed days (base cell)

| Date | Class | Side | v3 entry | remove-only entry | E017 entry | v3 exit | E017 exit | v3 P&L | E017 P&L |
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

## Path guards (base cell): events / observable / missing

| Guard | v3 | E017 |
|---|---|---|
| near the short strike at 60 min (<= 0.5 EM) | 13/69 (missing 0) | 12/79 (missing 0) |
| in the money at the close | 5/69 (missing 0) | 5/79 (missing 0) |

## Criteria (development, fixed before the run)

| # | Pass | Detail |
|---|---|---|
| 1 | yes | net P&L E017 -159.68 vs v3 -475.14 |
| 2 | yes | E017 not below v3 in 4 resolved cell(s) of 4 |
| 3 | yes | profit factor E017 0.931 vs v3 0.793 |
| 4 | yes | max drawdown E017 540.07 vs v3 1058.46 |
| 5 | yes | expectancy (resolved trades) E017 -2.02 vs v3 -6.89 |
| 6 | yes | trades E017 79 vs v3 69 (band 80-120 %) |
| 7 | yes | changed days 27: better 16, worse 11, ties 0 |
| 8 | yes | near at 60 min: E017 12/79 (missing 0) vs v3 13/69 (missing 0) |

Verdict: **PENDING_VALIDATION**

