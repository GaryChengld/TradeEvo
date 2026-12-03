# E016 dynamic exhaustion vs v3 (development dates only)

## Checks

| Check | Result | Detail |
|---|---|---|
| runs: development period and dates, clean commit, hashes, configs | PASS | 8 runs |
| baseline development trace has no duplicate step | PASS | 6650 steps |
| both (1,1) traces aligned with the baseline by date and time (no missing or duplicate) | PASS | 6650 steps each |
| v3 step parity with the D015 baseline (decision, reason, side, candidate, candidates, scores, rule results) | PASS | 6650 steps |
| fact parity: the three facts in the v3 (1,1) trace equal the candle preview | PASS | 6650 steps |
| fact parity: the three facts in the E016 (1,1) trace equal the candle preview | PASS | 6410 of 6650 steps with facts |
| identities file equals the preview regenerated from the candles | PASS | identical |
| preview matches the expectation | PASS | 74 trades; 18 changed days; remove-only 4 |
| at most one trade per date in every run | PASS | 8 runs |
| v3 (1,1) entries equal the preview | PASS | 69 trades |
| E016 (1,1) entries equal the preview | PASS | 74 trades |
| every other cell's entries equal its own (1,1) run | PASS | 6 cell runs |
| E016 trace: new rule results agree with the facts; old rules absent | PASS | 6650 steps |
| control reproduces the D015 baseline's development trades (with P&L) | PASS | 69 trades |
| unchanged days equal in entry fill, exit time, exit reason and net P&L, every cell | PASS | 77 days x 4 cells |

Checks: PASS

## Preview counts

| Count | Value |
|---|---|
| development days | 95 |
| v3 trades | 69 |
| E016 trades | 74 |
| remove-only trades | 66 |
| earlier | 6 |
| later, same side | 4 |
| later, other side | 1 |
| same step, other side | 0 |
| same step, changed strikes | 0 |
| added | 6 |
| removed | 1 |
| remove-only changed | 4 |
| remove-only earlier | 0 |
| remove-only later, same side | 1 |
| remove-only later, other side | 0 |
| remove-only same step, other side | 0 |
| remove-only same step, changed strikes | 0 |
| remove-only added | 0 |
| remove-only removed | 3 |
| tie breaks | 0 |
| differs from remove-only | 17 |
| 10:00 steps | 95 |
| 10:00 steps with the facts | 91 |
| trace steps with the facts | 6410 |
| trace steps | 6650 |
| entry time shifts (min) | [-65, -25, -25, -20, -15, -15, 5, 5, 5, 10, 15] |

## Trend states over window steps (total / scoring)

| Trend | State | Steps | Scoring steps |
|---|---|---|---|
| up | not decelerating | 7 | 0 |
| up | deceleration | 8 | 3 |
| up | stall | 131 | 90 |
| up | reversal | 9 | 9 |
| down | not decelerating | 12 | 0 |
| down | deceleration | 10 | 0 |
| down | stall | 119 | 80 |
| down | reversal | 26 | 26 |

## Changed days: entry identities (v3, remove-only, E016)

| Date | Class | Side | v3 | remove-only | E016 | E016 vs remove-only |
|---|---|---|---|---|---|---|
| 2026-04-15 | later, same side | - | ['10:00:00', 'CALL', 7030.0, 7040.0] | ['10:00:00', 'CALL', 7030.0, 7040.0] | ['10:05:00', 'CALL', 7025.0, 7035.0] | differs |
| 2026-05-15 | added | - | None | None | ['14:45:00', 'PUT', 7410.0, 7400.0] | differs |
| 2026-05-18 | later, same side | - | ['12:25:00', 'PUT', 7340.0, 7330.0] | None | ['12:40:00', 'PUT', 7330.0, 7320.0] | differs |
| 2026-05-21 | earlier | - | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:05:00', 'CALL', 7470.0, 7480.0] | differs |
| 2026-05-26 | earlier | - | ['11:05:00', 'CALL', 7570.0, 7580.0] | ['11:05:00', 'CALL', 7570.0, 7580.0] | ['10:00:00', 'CALL', 7575.0, 7585.0] | differs |
| 2026-06-05 | later, same side | - | ['10:00:00', 'CALL', 7545.0, 7555.0] | ['10:00:00', 'CALL', 7545.0, 7555.0] | ['10:05:00', 'CALL', 7550.0, 7560.0] | differs |
| 2026-06-08 | added | - | None | None | ['10:20:00', 'CALL', 7485.0, 7495.0] | differs |
| 2026-06-09 | earlier | - | ['11:15:00', 'PUT', 7330.0, 7320.0] | ['14:10:00', 'PUT', 7310.0, 7300.0] | ['11:00:00', 'PUT', 7330.0, 7320.0] | differs |
| 2026-06-11 | added | - | None | None | ['10:25:00', 'PUT', 7225.0, 7215.0] | differs |
| 2026-06-12 | added | - | None | None | ['10:55:00', 'PUT', 7365.0, 7355.0] | differs |
| 2026-06-24 | added | - | None | None | ['10:05:00', 'CALL', 7445.0, 7455.0] | differs |
| 2026-06-30 | earlier | side switch | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:10:00', 'CALL', 7515.0, 7525.0] | differs |
| 2026-07-02 | later, same side | - | ['10:00:00', 'PUT', 7485.0, 7475.0] | ['10:00:00', 'PUT', 7485.0, 7475.0] | ['10:05:00', 'PUT', 7485.0, 7475.0] | differs |
| 2026-07-15 | later, other side | side switch | ['10:00:00', 'CALL', 7615.0, 7625.0] | ['10:00:00', 'CALL', 7615.0, 7625.0] | ['10:10:00', 'PUT', 7525.0, 7515.0] | differs |
| 2026-07-27 | added | - | None | None | ['11:10:00', 'CALL', 7470.0, 7480.0] | differs |
| 2026-07-29 | earlier | side switch | ['13:05:00', 'PUT', 7335.0, 7325.0] | None | ['12:40:00', 'CALL', 7405.0, 7415.0] | differs |
| 2026-08-03 | earlier | side switch | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:10:00', 'CALL', 7605.0, 7615.0] | differs |
| 2026-08-04 | removed | - | ['14:10:00', 'CALL', 7765.0, 7775.0] | None | None | same |

Entries at 10:00: v3 31, E016 28; 10:00 steps where each new rule is TRUE (E016 trace): call-up-momentum-exhaustion 5, put-down-momentum-exhaustion 6

## Trend states from the traced E016 run (total / scoring)

| Trend | State | Steps | Scoring steps |
|---|---|---|---|
| up | not decelerating | 7 | 0 |
| up | deceleration | 8 | 3 |
| up | stall | 131 | 90 |
| up | reversal | 9 | 9 |
| down | not decelerating | 12 | 0 |
| down | deceleration | 10 | 0 |
| down | stall | 119 | 80 |
| down | reversal | 26 | 26 |

## Unresolved trades (every run and cell)

None.

## Pricing cell (entry, mark) = (1.0, 1.0) (base)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -475.14 | 0.623 | 42.23 | -88.11 | -6.89 | 0.793 | 1058.46 | 4 | STOP_LOSS 26, TAKE_PROFIT 43 | CALL 34 / -242.88, PUT 35 / -232.26 |
| v3 - changed | 57 | 0 | -276.42 | 0.632 | 42.19 | -85.48 | -4.85 | 0.846 | 682.52 | 3 | STOP_LOSS 21, TAKE_PROFIT 36 | CALL 28 / -391.50, PUT 29 / 115.08 |
| E016 | 74 | 0 | -1206.18 | 0.554 | 41.70 | -88.37 | -16.30 | 0.586 | 1385.08 | 6 | STOP_LOSS 33, TAKE_PROFIT 41 | CALL 38 / -857.06, PUT 36 / -349.12 |

Decomposition by class (removal = minus v3's original trades; addition = E016's trades):

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | 59.96 | -342.59 | -282.63 |
| later, same side | 4 | 225.43 | -236.92 | -11.49 |
| later, other side | 1 | -48.33 | -74.22 | -122.55 |
| added | 6 | 0.00 | -276.03 | -276.03 |
| removed | 1 | -38.34 | 0.00 | -38.34 |

## Pricing cell (entry, mark) = (0.6, 0.6)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -600.12 | 0.594 | 21.71 | -53.22 | -8.70 | 0.597 | 774.74 | 4 | STOP_LOSS 28, TAKE_PROFIT 41 | CALL 34 / -328.83, PUT 35 / -271.29 |
| v3 - changed | 57 | 0 | -262.73 | 0.632 | 21.89 | -50.04 | -4.61 | 0.750 | 403.53 | 3 | STOP_LOSS 21, TAKE_PROFIT 36 | CALL 28 / -223.84, PUT 29 / -38.88 |
| E016 | 74 | 0 | -847.48 | 0.541 | 21.81 | -50.58 | -11.45 | 0.507 | 912.55 | 6 | STOP_LOSS 33, TAKE_PROFIT 40, TIME 1 | CALL 38 / -502.70, PUT 36 / -344.79 |

Decomposition by class (removal = minus v3's original trades; addition = E016's trades):

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | 153.04 | -189.07 | -36.03 |
| later, same side | 4 | 228.36 | -158.15 | 70.20 |
| later, other side | 1 | -25.00 | -36.63 | -61.63 |
| added | 6 | 0.00 | -200.90 | -200.90 |
| removed | 1 | -19.01 | 0.00 | -19.01 |

## Pricing cell (entry, mark) = (0.6, 1.0)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -2785.36 | 0.174 | 21.46 | -53.38 | -40.37 | 0.085 | 2807.69 | 23 | STOP_LOSS 57, TAKE_PROFIT 12 | CALL 34 / -1571.29, PUT 35 / -1214.07 |
| v3 - changed | 57 | 0 | -2179.21 | 0.193 | 21.78 | -52.58 | -38.23 | 0.099 | 2201.53 | 19 | STOP_LOSS 46, TAKE_PROFIT 11 | CALL 28 / -1271.70, PUT 29 / -907.51 |
| E016 | 74 | 0 | -2986.88 | 0.162 | 22.01 | -52.43 | -40.36 | 0.081 | 3009.20 | 24 | STOP_LOSS 62, TAKE_PROFIT 12 | CALL 38 / -1725.32, PUT 36 / -1261.56 |

Decomposition by class (removal = minus v3's original trades; addition = E016's trades):

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | 225.00 | -312.21 | -87.20 |
| later, same side | 4 | 276.08 | -218.45 | 57.64 |
| later, other side | 1 | 55.84 | -42.77 | 13.07 |
| added | 6 | 0.00 | -234.24 | -234.24 |
| removed | 1 | 49.22 | 0.00 | 49.22 |

## Pricing cell (entry, mark) = (1.0, 0.6)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | 820.46 | 0.768 | 41.05 | -84.69 | 11.89 | 1.605 | 482.22 | 3 | STOP_LOSS 16, TAKE_PROFIT 53 | CALL 34 / 220.72, PUT 35 / 599.73 |
| v3 - changed | 57 | 0 | 724.87 | 0.772 | 41.57 | -84.94 | 12.72 | 1.656 | 456.60 | 3 | STOP_LOSS 13, TAKE_PROFIT 44 | CALL 28 / 87.15, PUT 29 / 637.71 |
| E016 | 74 | 0 | 524.90 | 0.730 | 41.75 | -86.47 | 7.09 | 1.304 | 381.56 | 3 | STOP_LOSS 20, TAKE_PROFIT 54 | CALL 38 / 6.80, PUT 36 / 518.10 |

Decomposition by class (removal = minus v3's original trades; addition = E016's trades):

| Class | Days | Removal | Addition | Sum |
|---|---|---|---|---|
| earlier | 6 | -111.14 | -114.50 | -225.64 |
| later, same side | 4 | 94.13 | -138.00 | -43.86 |
| later, other side | 1 | -47.51 | -84.46 | -131.97 |
| added | 6 | 0.00 | 136.99 | 136.99 |
| removed | 1 | -31.07 | 0.00 | -31.07 |

## Added trades (base cell)

| Date | Entry | Side | Exit | P&L |
|---|---|---|---|---|
| 2026-05-15 | 14:45:00 | PUT | TAKE_PROFIT | 25.39 |
| 2026-06-08 | 10:20:00 | CALL | STOP_LOSS | -83.75 |
| 2026-06-11 | 10:25:00 | PUT | STOP_LOSS | -98.06 |
| 2026-06-12 | 10:55:00 | PUT | STOP_LOSS | -70.08 |
| 2026-06-24 | 10:05:00 | CALL | STOP_LOSS | -98.14 |
| 2026-07-27 | 11:10:00 | CALL | TAKE_PROFIT | 48.62 |

Added trades' contribution -276.03 of the total difference -731.04: share 0.378

## Changed days (base cell)

| Date | Class | Side | v3 entry | remove-only entry | E016 entry | v3 exit | E016 exit | v3 P&L | E016 P&L |
|---|---|---|---|---|---|---|---|---|---|
| 2026-04-15 | later, same side | - | ['10:00:00', 'CALL', 7030.0, 7040.0] | ['10:00:00', 'CALL', 7030.0, 7040.0] | ['10:05:00', 'CALL', 7025.0, 7035.0] | TAKE_PROFIT | STOP_LOSS | 58.62 | -74.57 |
| 2026-05-15 | added | - | None | None | ['14:45:00', 'PUT', 7410.0, 7400.0] | None | TAKE_PROFIT | 0.00 | 25.39 |
| 2026-05-18 | later, same side | - | ['12:25:00', 'PUT', 7340.0, 7330.0] | None | ['12:40:00', 'PUT', 7330.0, 7320.0] | STOP_LOSS | TAKE_PROFIT | -90.59 | 30.82 |
| 2026-05-21 | earlier | - | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:05:00', 'CALL', 7470.0, 7480.0] | TAKE_PROFIT | TAKE_PROFIT | 39.34 | 48.19 |
| 2026-05-26 | earlier | - | ['11:05:00', 'CALL', 7570.0, 7580.0] | ['11:05:00', 'CALL', 7570.0, 7580.0] | ['10:00:00', 'CALL', 7575.0, 7585.0] | TAKE_PROFIT | TAKE_PROFIT | 33.59 | 38.20 |
| 2026-06-05 | later, same side | - | ['10:00:00', 'CALL', 7545.0, 7555.0] | ['10:00:00', 'CALL', 7545.0, 7555.0] | ['10:05:00', 'CALL', 7550.0, 7560.0] | STOP_LOSS | STOP_LOSS | -69.60 | -64.19 |
| 2026-06-08 | added | - | None | None | ['10:20:00', 'CALL', 7485.0, 7495.0] | None | STOP_LOSS | 0.00 | -83.75 |
| 2026-06-09 | earlier | - | ['11:15:00', 'PUT', 7330.0, 7320.0] | ['14:10:00', 'PUT', 7310.0, 7300.0] | ['11:00:00', 'PUT', 7330.0, 7320.0] | STOP_LOSS | STOP_LOSS | -150.27 | -149.07 |
| 2026-06-11 | added | - | None | None | ['10:25:00', 'PUT', 7225.0, 7215.0] | None | STOP_LOSS | 0.00 | -98.06 |
| 2026-06-12 | added | - | None | None | ['10:55:00', 'PUT', 7365.0, 7355.0] | None | STOP_LOSS | 0.00 | -70.08 |
| 2026-06-24 | added | - | None | None | ['10:05:00', 'CALL', 7445.0, 7455.0] | None | STOP_LOSS | 0.00 | -98.14 |
| 2026-06-30 | earlier | side switch | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:35:00', 'PUT', 7425.0, 7415.0] | ['10:10:00', 'CALL', 7515.0, 7525.0] | STOP_LOSS | STOP_LOSS | -61.47 | -73.59 |
| 2026-07-02 | later, same side | - | ['10:00:00', 'PUT', 7485.0, 7475.0] | ['10:00:00', 'PUT', 7485.0, 7475.0] | ['10:05:00', 'PUT', 7485.0, 7475.0] | STOP_LOSS | STOP_LOSS | -123.87 | -128.97 |
| 2026-07-15 | later, other side | side switch | ['10:00:00', 'CALL', 7615.0, 7625.0] | ['10:00:00', 'CALL', 7615.0, 7625.0] | ['10:10:00', 'PUT', 7525.0, 7515.0] | TAKE_PROFIT | STOP_LOSS | 48.33 | -74.22 |
| 2026-07-27 | added | - | None | None | ['11:10:00', 'CALL', 7470.0, 7480.0] | None | TAKE_PROFIT | 0.00 | 48.62 |
| 2026-07-29 | earlier | side switch | ['13:05:00', 'PUT', 7335.0, 7325.0] | None | ['12:40:00', 'CALL', 7405.0, 7415.0] | TAKE_PROFIT | STOP_LOSS | 43.49 | -124.71 |
| 2026-08-03 | earlier | side switch | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:30:00', 'PUT', 7520.0, 7510.0] | ['10:10:00', 'CALL', 7605.0, 7615.0] | TAKE_PROFIT | STOP_LOSS | 35.35 | -81.61 |
| 2026-08-04 | removed | - | ['14:10:00', 'CALL', 7765.0, 7775.0] | None | None | TAKE_PROFIT | None | 38.34 | 0.00 |

## Path guards (base cell): events / observable / missing

| Guard | v3 | E016 |
|---|---|---|
| near the short strike at 60 min (<= 0.5 EM) | 13/69 (missing 0) | 17/74 (missing 0) |
| in the money at the close | 5/69 (missing 0) | 5/74 (missing 0) |

## Criteria (development, fixed before the run)

| # | Pass | Detail |
|---|---|---|
| 1 | no | net P&L E016 -1206.18 vs v3 -475.14 |
| 2 | no | E016 not below v3 in 0 resolved cell(s) of 4 |
| 3 | no | profit factor E016 0.586 vs v3 0.793 |
| 4 | no | max drawdown E016 1385.08 vs v3 1058.46 |
| 5 | no | expectancy (resolved trades) E016 -16.30 vs v3 -6.89 |
| 6 | yes | trades E016 74 vs v3 69 (band 80-120 %) |
| 7 | no | changed days 18: better 7, worse 11, ties 0 |
| 8 | no | near at 60 min: E016 17/74 (missing 0) vs v3 13/69 (missing 0) |

Verdict: **REJECTED**

