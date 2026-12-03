# E015 cross-market non-confirmation veto vs v3 (development dates only)

## Checks

| Check | Result | Detail |
|---|---|---|
| runs: development period, clean commit, hashes, configs | PASS | 8 runs |
| both (1,1) runs carry a trace | PASS | v3 and E015 traced |
| identities file equals the preview regenerated from the baseline | PASS | identical |
| preview matches the spec's trace expectation | PASS | 69 trades; changed days delayed [5, 5, 5, 10, 10, 10, 20] minutes; no tie break |
| at most one trade per date in every run | PASS | 8 runs |
| v3 (1,1) entries equal the preview, trade by trade | PASS | 69 trades |
| E015 (1,1) entries equal the preview, trade by trade | PASS | 69 trades |
| every other cell's entries equal its own (1,1) run | PASS | 6 cell runs |
| traced E015 veto steps: rule TRUE and the side below the threshold | PASS | every veto step |
| vetoed v3 entries are exactly the changed days (no tie break) | PASS | 7 days |
| control reproduces the D015 baseline's development trades (with P&L) | PASS | 69 trades |
| unchanged days: v3 and E015 equal in entry fill, exit time, exit reason and net P&L, in every cell | PASS | 88 unchanged days x 4 cells |

Checks: PASS

## Changed days (entry identity)

| Date | v3 | E015 | Class |
|---|---|---|---|
| 2026-04-20 | ['10:20:00', 'CALL', 7170.0, 7180.0] | ['10:30:00', 'CALL', 7170.0, 7180.0] | later, same side |
| 2026-05-21 | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:30:00', 'CALL', 7450.0, 7460.0] | later, same side |
| 2026-06-01 | ['10:00:00', 'CALL', 7620.0, 7630.0] | ['10:20:00', 'CALL', 7620.0, 7630.0] | later, same side |
| 2026-07-15 | ['10:00:00', 'CALL', 7615.0, 7625.0] | ['10:10:00', 'PUT', 7525.0, 7515.0] | later, other side |
| 2026-07-16 | ['10:00:00', 'PUT', 7490.0, 7480.0] | ['10:05:00', 'PUT', 7500.0, 7490.0] | later, same side |
| 2026-07-24 | ['10:10:00', 'PUT', 7350.0, 7340.0] | ['10:15:00', 'PUT', 7350.0, 7340.0] | later, same side |
| 2026-08-05 | ['10:05:00', 'CALL', 7835.0, 7845.0] | ['10:10:00', 'PUT', 7730.0, 7720.0] | later, other side |

## Tie breaks (veto turned a v3 tie into an entry)

None.

Vetoed v3 entries (removed in 'v3 - vetoed'): 2026-04-20, 2026-05-21, 2026-06-01, 2026-07-15, 2026-07-16, 2026-07-24, 2026-08-05

## Pricing cell (entry, mark) = (1.0, 1.0) (base)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -475.14 | 0.623 | 42.23 | -88.11 | -6.89 | 0.793 | 1058.46 | 4 | STOP_LOSS 26, TAKE_PROFIT 43 | CALL 34 / -242.88, PUT 35 / -232.26 |
| v3 - vetoed | 62 | 0 | -560.26 | 0.597 | 42.14 | -84.78 | -9.04 | 0.736 | 948.92 | 4 | STOP_LOSS 25, TAKE_PROFIT 37 | CALL 29 / -246.69, PUT 33 / -313.57 |
| E015 | 69 | 0 | -709.78 | 0.594 | 42.08 | -86.96 | -10.29 | 0.709 | 1120.01 | 4 | STOP_LOSS 28, TAKE_PROFIT 41 | CALL 32 / -325.09, PUT 37 / -384.69 |

## Pricing cell (entry, mark) = (0.6, 0.6)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -600.12 | 0.594 | 21.71 | -53.22 | -8.70 | 0.597 | 774.74 | 4 | STOP_LOSS 28, TAKE_PROFIT 41 | CALL 34 / -328.83, PUT 35 / -271.29 |
| v3 - vetoed | 62 | 0 | -596.71 | 0.581 | 21.66 | -52.94 | -9.62 | 0.567 | 690.86 | 4 | STOP_LOSS 26, TAKE_PROFIT 36 | CALL 29 / -284.63, PUT 33 / -312.07 |
| E015 | 69 | 0 | -702.10 | 0.580 | 21.59 | -54.00 | -10.18 | 0.552 | 779.25 | 4 | STOP_LOSS 29, TAKE_PROFIT 40 | CALL 32 / -343.26, PUT 37 / -358.84 |

## Pricing cell (entry, mark) = (0.6, 1.0)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | -2785.36 | 0.174 | 21.46 | -53.38 | -40.37 | 0.085 | 2807.69 | 23 | STOP_LOSS 57, TAKE_PROFIT 12 | CALL 34 / -1571.29, PUT 35 / -1214.07 |
| v3 - vetoed | 62 | 0 | -2515.46 | 0.177 | 21.80 | -54.03 | -40.57 | 0.087 | 2537.79 | 21 | STOP_LOSS 51, TAKE_PROFIT 11 | CALL 29 / -1335.70, PUT 33 / -1179.76 |
| E015 | 69 | 0 | -2730.13 | 0.188 | 21.64 | -53.78 | -39.57 | 0.093 | 2752.46 | 18 | STOP_LOSS 56, TAKE_PROFIT 13 | CALL 32 / -1426.56, PUT 37 / -1303.58 |

## Pricing cell (entry, mark) = (1.0, 0.6)

| Arm | Trades | Unresolved | Net P&L | Win rate | Avg win | Avg loss | Expectancy | Profit factor | Max drawdown | Max losing streak | Exits | By side (trades / net) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 69 | 0 | 820.46 | 0.768 | 41.05 | -84.69 | 11.89 | 1.605 | 482.22 | 3 | STOP_LOSS 16, TAKE_PROFIT 53 | CALL 34 / 220.72, PUT 35 / 599.73 |
| v3 - vetoed | 62 | 0 | 640.81 | 0.758 | 40.73 | -84.89 | 10.34 | 1.503 | 441.48 | 3 | STOP_LOSS 15, TAKE_PROFIT 47 | CALL 29 / 126.25, PUT 33 / 514.56 |
| E015 | 69 | 0 | 577.90 | 0.739 | 40.89 | -83.76 | 8.38 | 1.383 | 469.54 | 3 | STOP_LOSS 18, TAKE_PROFIT 51 | CALL 32 / 139.07, PUT 37 / 438.83 |

## Changed days (base cell)

| Date | Class | v3 entry | E015 entry | v3 exit | E015 exit | v3 P&L | E015 P&L |
|---|---|---|---|---|---|---|---|
| 2026-04-20 | later, same side | ['10:20:00', 'CALL', 7170.0, 7180.0] | ['10:30:00', 'CALL', 7170.0, 7180.0] | TAKE_PROFIT | TAKE_PROFIT | 47.91 | 40.89 |
| 2026-05-21 | later, same side | ['10:20:00', 'CALL', 7450.0, 7460.0] | ['10:30:00', 'CALL', 7450.0, 7460.0] | TAKE_PROFIT | TAKE_PROFIT | 39.34 | 45.09 |
| 2026-06-01 | later, same side | ['10:00:00', 'CALL', 7620.0, 7630.0] | ['10:20:00', 'CALL', 7620.0, 7630.0] | STOP_LOSS | STOP_LOSS | -171.30 | -164.38 |
| 2026-07-15 | later, other side | ['10:00:00', 'CALL', 7615.0, 7625.0] | ['10:10:00', 'PUT', 7525.0, 7515.0] | TAKE_PROFIT | STOP_LOSS | 48.33 | -74.22 |
| 2026-07-16 | later, same side | ['10:00:00', 'PUT', 7490.0, 7480.0] | ['10:05:00', 'PUT', 7500.0, 7490.0] | TAKE_PROFIT | TAKE_PROFIT | 36.48 | 39.14 |
| 2026-07-24 | later, same side | ['10:10:00', 'PUT', 7350.0, 7340.0] | ['10:15:00', 'PUT', 7350.0, 7340.0] | TAKE_PROFIT | TAKE_PROFIT | 44.83 | 40.80 |
| 2026-08-05 | later, other side | ['10:05:00', 'CALL', 7835.0, 7845.0] | ['10:10:00', 'PUT', 7730.0, 7720.0] | TAKE_PROFIT | STOP_LOSS | 39.54 | -76.83 |

## Path guards (base cell): events / observable / missing

| Guard | v3 | E015 |
|---|---|---|
| near the short strike at 60 min (<= 0.5 EM) | 13/69 (missing 0) | 14/69 (missing 0) |
| in the money at the close | 5/69 (missing 0) | 6/69 (missing 0) |

Entries at 10:00: v3 31, E015 28; 10:00 steps where the veto fires: 38

## Criteria (development, fixed before the run)

| # | Pass | Detail |
|---|---|---|
| 1 | no | net P&L E015 -709.78 vs v3 -475.14 |
| 2 | no | E015 not below v3 in 1 of 4 cells |
| 3 | no | profit factor E015 0.71 vs v3 0.79 |
| 4 | no | max drawdown E015 1120.01 vs v3 1058.46 |
| 5 | yes | trades E015 69 vs v3 69 (floor 80 %) |
| 6 | no | changed days 7: better 3, worse 4, ties 0 |
| 7 | no | near at 60 min: E015 14/69 (missing 0) vs v3 13/69 (missing 0) |

Verdict: **REJECTED**

