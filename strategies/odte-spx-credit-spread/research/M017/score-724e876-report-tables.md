# M017 scoring: report tables (A031)

Source: `score-724e876.json` sha256 `df2a6303d70b7fdd7c3dcd38186c95d7e37dafed0adcb6e3a8170fd7eb191d89`; actual strikes from the four pinned run files. No replay and no re-scoring. Continuation value = v3 net - A net (positive: holding past 15:00 earned more than leaving at 15:00).

## A/B consistency

PASSED. A and B: same executed trades, same exit times, identical net P&L per trade (so identical exit fills: same entry fill, fees and fill model), A's net equals the 15:00 estimated net (A's exit fill is the 15:00 estimated exit fill), identical metrics, paired daily differences, benefit/cost, early exits and populations in every cell and period; B - A = 0 with interval [0, 0] everywhere.

## Groups (denominator: all 111 trades of the cell)

| cell | CLOSED_BEFORE_1500 | ENTRY_1500 | V3_EXIT_AT_1500 | HELD_PAST_1500 | total |
|---|---|---|---|---|---|
| 1-1 | 107 (96.4%) | 0 (0.0%) | 0 (0.0%) | 4 (3.6%) | 111 |
| 0.6-0.6 | 107 (96.4%) | 0 (0.0%) | 0 (0.0%) | 4 (3.6%) | 111 |
| 0.6-1.0 | 111 (100.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 111 |
| 1.0-0.6 | 108 (97.3%) | 0 (0.0%) | 0 (0.0%) | 3 (2.7%) | 111 |

A and B statistics below use the cell's HELD_PAST_1500 trades as the conditional denominator.

## Affected trades, one row per cell

| date | period | cell | side | entry | entry fill | short / long | SPX 15:00 | VIX 15:00 | mark 15:00 | est. net 15:00 | P&L group | raw signed dist. | EMrem | D3 | remaining profit potential | v3 exit | v3 reason | v3 net | A net | B net | continuation |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-04-15 | dev | 1-1 | CALL | 10:00 | 0.7068 | 7030 / 7040 | 7020.39 | 17.96 | 1.2537 | -59.69 | LOSS | 9.61 | 31.15 | 0.308 | 125.37 | 15:45 | TAKE_PROFIT | 58.62 | -59.69 | -59.69 | 118.31 |
| 2026-07-23 | dev | 1-1 | PUT | 12:30 | 0.5683 | 7370 / 7360 | 7394.46 | 19.58 | 0.4541 | 6.42 | BREAKEVEN | 24.46 | 35.77 | 0.684 | 45.41 | 15:25 | TAKE_PROFIT | 44.07 | 6.42 | 6.42 | 37.65 |
| 2026-08-04 | dev | 1-1 | CALL | 14:10 | 0.4710 | 7765 / 7775 | 7744.90 | 16.38 | 0.1767 | 24.44 | PROFIT | 20.10 | 31.35 | 0.641 | 17.67 | 15:30 | TAKE_PROFIT | 38.34 | 24.44 | 24.44 | 13.90 |
| 2026-10-07 | ref | 1-1 | CALL | 10:00 | 0.7169 | 7820 / 7830 | 7803.89 | 15.12 | 0.2907 | 37.62 | PROFIT | 16.11 | 29.15 | 0.553 | 29.07 | 15:05 | TAKE_PROFIT | 56.17 | 37.62 | 37.62 | 18.55 |
| 2026-04-15 | dev | 0.6-0.6 | CALL | 10:00 | 0.4041 | 7030 / 7040 | 7020.39 | 17.96 | 0.7522 | -39.82 | LOSS | 9.61 | 31.15 | 0.308 | 75.22 | 15:10 | STOP_LOSS | -45.93 | -39.82 | -39.82 | -6.11 |
| 2026-07-23 | dev | 0.6-0.6 | PUT | 12:30 | 0.3210 | 7370 / 7360 | 7394.46 | 19.58 | 0.2725 | -0.15 | BREAKEVEN | 24.46 | 35.77 | 0.684 | 27.25 | 15:25 | TAKE_PROFIT | 22.44 | -0.15 | -0.15 | 22.59 |
| 2026-08-04 | dev | 0.6-0.6 | CALL | 14:10 | 0.2626 | 7765 / 7775 | 7744.90 | 16.38 | 0.1060 | 10.66 | PROFIT | 20.10 | 31.35 | 0.641 | 10.60 | 15:30 | TAKE_PROFIT | 19.01 | 10.66 | 10.66 | 8.34 |
| 2026-10-07 | ref | 0.6-0.6 | CALL | 10:00 | 0.4101 | 7820 / 7830 | 7803.89 | 15.12 | 0.1744 | 18.57 | PROFIT | 16.11 | 29.15 | 0.553 | 17.44 | 15:05 | TAKE_PROFIT | 29.70 | 18.57 | 18.57 | 11.13 |
| 2026-05-06 | dev | 1.0-0.6 | CALL | 12:55 | 0.4898 | 7365 / 7375 | 7352.57 | 17.13 | 0.4546 | -1.49 | BREAKEVEN | 12.43 | 31.12 | 0.399 | 45.46 | 15:15 | STOP_LOSS | -72.43 | -1.49 | -1.49 | -70.94 |
| 2026-07-23 | dev | 1.0-0.6 | PUT | 12:30 | 0.5683 | 7370 / 7360 | 7394.46 | 19.58 | 0.2725 | 24.58 | PROFIT | 24.46 | 35.77 | 0.684 | 27.25 | 15:25 | TAKE_PROFIT | 47.17 | 24.58 | 24.58 | 22.59 |
| 2026-08-11 | dev | 1.0-0.6 | PUT | 10:00 | 0.4993 | 7705 / 7695 | 7723.57 | 15.36 | 0.1741 | 27.52 | PROFIT | 18.57 | 29.31 | 0.634 | 17.41 | 15:15 | TAKE_PROFIT | 38.44 | 27.52 | 27.52 | 10.91 |

## Realized late-session risk proxy (original v3 path only, 15:00 to v3's exit)

| date | cell | minutes held after 15:00 | steps | max adverse mark (USD) | max favorable mark (USD) | max single-step adverse (USD) | max adverse SPX move (pts) | touched short strike | unvalued minutes | continuation |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-04-15 | 1-1 | 45 | 10 | 10.18 | 118.31 | 27.20 | 3.82 | False | 0 | 118.31 |
| 2026-07-23 | 1-1 | 25 | 6 | 3.22 | 37.65 | 3.22 | 4.25 | False | 0 | 37.65 |
| 2026-08-04 | 1-1 | 30 | 7 | 60.51 | 13.90 | 37.01 | 9.72 | False | 0 | 13.90 |
| 2026-10-07 | 1-1 | 5 | 2 | 0.00 | 18.55 | 0.00 | 0.00 | False | 0 | 18.55 |
| 2026-04-15 | 0.6-0.6 | 10 | 3 | 6.11 | 2.00 | 8.11 | 1.97 | False | 0 | -6.11 |
| 2026-07-23 | 0.6-0.6 | 25 | 6 | 1.93 | 22.59 | 1.93 | 4.25 | False | 0 | 22.59 |
| 2026-08-04 | 0.6-0.6 | 30 | 7 | 36.31 | 8.34 | 22.20 | 9.72 | False | 0 | 8.34 |
| 2026-10-07 | 0.6-0.6 | 5 | 2 | 0.00 | 11.13 | 0.00 | 0.00 | False | 0 | 11.13 |
| 2026-05-06 | 1.0-0.6 | 15 | 4 | 70.94 | 0.00 | 27.45 | 8.33 | False | 0 | -70.94 |
| 2026-07-23 | 1.0-0.6 | 25 | 6 | 1.93 | 22.59 | 1.93 | 4.25 | False | 0 | 22.59 |
| 2026-08-11 | 1.0-0.6 | 15 | 4 | 0.00 | 10.91 | 0.00 | 0.33 | False | 0 | 10.91 |

## Continuation value per cell: gains and losses of holding past 15:00

| cell | HELD_PAST_1500 | holding gained (count, USD) | holding lost (count, USD) | net continuation | v3 losers among them | profit at 15:00: remaining potential / realized continuation | loss at 15:00: est. loss / recovered | breakeven band at 15:00 |
|---|---|---|---|---|---|---|---|---|
| 1-1 | 4 | 4, 188.42 | 0, 0.00 | 188.42 | 0 | 2026-08-04: 17.67 / 13.90; 2026-10-07: 29.07 / 18.55 | 2026-04-15: -59.69 / 118.31 | 2026-07-23: est. 6.42, cont. 37.65 |
| 0.6-0.6 | 4 | 3, 42.07 | 1, -6.11 | 35.95 | 1 | 2026-08-04: 10.60 / 8.34; 2026-10-07: 17.44 / 11.13 | 2026-04-15: -39.82 / -6.11 | 2026-07-23: est. -0.15, cont. 22.59 |
| 0.6-1.0 | 0 | 0, 0.00 | 0, 0.00 | 0.00 | 0 | - | - | - |
| 1.0-0.6 | 3 | 2, 33.50 | 1, -70.94 | -37.43 | 1 | 2026-07-23: 27.25 / 22.59; 2026-08-11: 17.41 / 10.91 | - | 2026-05-06: est. -1.49, cont. -70.94 |

## Distinct original trades (one market observation each, whatever the number of cells)

| date | side | entry | cells held past 15:00 |
|---|---|---|---|
| 2026-04-15 | CALL | 10:00 | 1-1, 0.6-0.6 |
| 2026-05-06 | CALL | 12:55 | 1.0-0.6 |
| 2026-07-23 | PUT | 12:30 | 1-1, 0.6-0.6, 1.0-0.6 |
| 2026-08-04 | CALL | 14:10 | 1-1, 0.6-0.6 |
| 2026-08-11 | PUT | 10:00 | 1.0-0.6 |
| 2026-10-07 | CALL | 10:00 | 1-1, 0.6-0.6 |

6 distinct trades.

## Classification inputs (mean paired daily difference, USD per valid day; 95 % interval descriptive only)

| cell | period | days | D (A = B) - v3 | interval |
|---|---|---|---|---|
| 1-1 | development | 95 | -1.79 | -3.58 .. 1.10 |
| 1-1 | reference | 51 | -0.36 | -0.73 .. 0.36 |
| 1-1 | combined | 146 | -1.29 | -2.49 .. 0.59 |
| 0.6-0.6 | development | 95 | -0.26 | -0.65 .. 0.30 |
| 0.6-0.6 | reference | 51 | -0.22 | -0.44 .. 0.22 |
| 0.6-0.6 | combined | 146 | -0.25 | -0.53 .. 0.16 |
| 0.6-1.0 | development | 95 | 0.00 | 0.00 .. 0.00 |
| 0.6-1.0 | reference | 51 | 0.00 | 0.00 .. 0.00 |
| 0.6-1.0 | combined | 146 | 0.00 | 0.00 .. 0.00 |
| 1.0-0.6 | development | 95 | 0.39 | -1.45 .. 1.61 |
| 1.0-0.6 | reference | 51 | 0.00 | 0.00 .. 0.00 |
| 1.0-0.6 | combined | 146 | 0.26 | -0.87 .. 1.05 |

Classification: A NO ADVANTAGE; B NO ADVANTAGE; B vs A NO DYNAMIC VALUE (B - A combined {'0.6-0.6': 0.0, '0.6-1.0': 0.0, '1-1': 0.0, '1.0-0.6': 0.0}).
