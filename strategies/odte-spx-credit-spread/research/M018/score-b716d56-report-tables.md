# M018 scoring: report tables (A032)

Source: `score-b716d56.json` sha256 `922886c9f8ddad069066215db1b1c0be199f5453a0ae5a205c4a6dae59f90186`; strikes and identities from `coverage-b716d56.json` sha256 `17706267857822c40455e42947986d0500d05241d235801d3901405ae9f8af73`. No run file read, no replay, no re-scoring. Every check (pins, structure, identity against the coverage record and across the four cells, grouping, entry facts) passed before any value was read for display. The four pricing cells re-price the same two market trades: they are not four independent samples.

**Formal classification: MIXED** (R7 descriptive). Main limitation: INSUFFICIENT REACH.

| criterion | pass | detail |
|---|---|---|
| R2 base REMOVED net < 0 in every period | False | development True, reference False, combined True |
| R3 >= 3 of 4 cells, base included | True | improved: ['1-1', '0.6-0.6', '0.6-1.0', '1.0-0.6'] |
| R4 net without the largest loss < 0 | False | 38.34 |
| R5 candidate max DD <= v3 max DD | True | development 868.64 vs 1058.46; reference 199.13 vs 199.13; combined 868.64 vs 1058.46 |
| R6 >= 89 of 111 retained | True | 109 of 111 |
| R7 path risk | descriptive, not classified | see below |

## The REMOVED trades: entry facts (identical in all four cells, checked)

| date | period | side | entry | short / long | min. to 16:00 | min. to 15:45 | raw signed dist. (pts) | entryEmPts (remaining EM to 16:00) | dist. / entry EM | M017 EMrem | dist. / EMrem | EM agree |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-06-17 | development | CALL | 14:05 | 7485.0 / 7495.0 | 115 | 100 | 22.18 | 42.86 | 0.517 | 42.86 | 0.517 | yes |
| 2026-08-04 | development | CALL | 14:10 | 7765.0 / 7775.0 | 110 | 95 | 22.19 | 42.82 | 0.518 | 42.82 | 0.518 | yes |

entryEmPts and M017's EMrem are the same quantity (remaining expected move from the entry to the 16:00 close, from the entry SPX and VIX); where they agree they are one measure, not two independent risk indicators.

## Credit and cost, per trade and cell

Gross credit = the cell's entry fill + entry slippage (checked against min(width, a x model price)); net entry credit = the cell's entry fill. Round-trip cost = the uniform assumed burden from the configuration (uniform assumed round trip: 2 x slippage x 100 + 4 x commission (engine fill counts), USD per spread; not the fee actually charged on a settled close; descriptive, never deducted from net P&L again); it is never deducted from the recorded net P&L again.

| date | cell | credit verified | gross credit (USD) | net entry credit (USD) | gross / width | net / width | round-trip cost (USD) | cost / gross | cost / net | record belowMinCredit |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-06-17 | 1-1 | yes | 54.29 | 49.29 | 5.4 % | 4.9 % | 10.00 | 18.4 % | 20.3 % | yes |
| 2026-06-17 | 0.6-0.6 | yes | 32.57 | 27.57 | 3.3 % | 2.8 % | 10.00 | 30.7 % | 36.3 % | yes |
| 2026-06-17 | 0.6-1.0 | yes | 32.57 | 27.57 | 3.3 % | 2.8 % | 10.00 | 30.7 % | 36.3 % | yes |
| 2026-06-17 | 1.0-0.6 | yes | 54.29 | 49.29 | 5.4 % | 4.9 % | 10.00 | 18.4 % | 20.3 % | yes |
| 2026-08-04 | 1-1 | yes | 52.10 | 47.10 | 5.2 % | 4.7 % | 10.00 | 19.2 % | 21.2 % | yes |
| 2026-08-04 | 0.6-0.6 | yes | 31.26 | 26.26 | 3.1 % | 2.6 % | 10.00 | 32.0 % | 38.1 % | yes |
| 2026-08-04 | 0.6-1.0 | yes | 31.26 | 26.26 | 3.1 % | 2.6 % | 10.00 | 32.0 % | 38.1 % | yes |
| 2026-08-04 | 1.0-0.6 | yes | 52.10 | 47.10 | 5.2 % | 4.7 % | 10.00 | 19.2 % | 21.2 % | yes |

## Actual holding period (A), per trade and cell

Between the entry and the trade's actual exit. touched = the engine's `breached` field. The minimum distance is a record-derived proxy (raw distance - max move toward the short strike); it does not replace `breached`.

| date | cell | exit reason | hold (min) | net P&L (USD) | MAE (USD) | MFE (USD) | max move toward short (pts) | (x entry EM) | proxy min. distance (pts) | touched short strike | proxy agrees with touched |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-06-17 | 1-1 | STOP_LOSS | 5 | -189.82 | 184.82 | 0.00 | 19.07 | 0.445 | 3.11 | no | yes |
| 2026-06-17 | 0.6-0.6 | STOP_LOSS | 5 | -117.89 | 112.89 | 0.00 | 19.07 | 0.445 | 3.11 | no | yes |
| 2026-06-17 | 0.6-1.0 | STOP_LOSS | 5 | -211.54 | 206.54 | 0.00 | 19.07 | 0.445 | 3.11 | no | yes |
| 2026-06-17 | 1.0-0.6 | STOP_LOSS | 5 | -96.18 | 91.18 | 0.00 | 19.07 | 0.445 | 3.11 | no | yes |
| 2026-08-04 | 1-1 | TAKE_PROFIT | 80 | 38.34 | 31.07 | 43.34 | 12.75 | 0.298 | 9.44 | no | yes |
| 2026-08-04 | 0.6-0.6 | TAKE_PROFIT | 80 | 19.01 | 20.64 | 24.01 | 12.75 | 0.298 | 9.44 | no | yes |
| 2026-08-04 | 0.6-1.0 | STOP_LOSS | 5 | -49.22 | 44.22 | 0.00 | 4.87 | 0.114 | 17.32 | no | yes |
| 2026-08-04 | 1.0-0.6 | TAKE_PROFIT | 35 | 31.07 | 0.00 | 36.07 | 6.01 | 0.140 | 16.18 | no | yes |

## Fixed horizon market path (B), per trade

The record's distance to the short strike 60 minutes after the entry, in entry EM; this market path may lie after the trade's exit and is not the trade's holding risk. Near = at most 0.5 EM (A021 C8 distance, descriptive).

| date | cell | distance at +60 min (x EM) | near strike at +60 min |
|---|---|---|---|
| 2026-06-17 | 1-1 | 0.304 | yes |
| 2026-06-17 | 0.6-0.6 | 0.304 | yes |
| 2026-06-17 | 0.6-1.0 | 0.304 | yes |
| 2026-06-17 | 1.0-0.6 | 0.304 | yes |
| 2026-08-04 | 1-1 | 0.242 | yes |
| 2026-08-04 | 0.6-0.6 | 0.242 | yes |
| 2026-08-04 | 0.6-1.0 | 0.242 | yes |
| 2026-08-04 | 1.0-0.6 | 0.242 | yes |

## Economic effect per cell and period

Candidate = v3 without the REMOVED trades (Remove-only). Difference = candidate - v3 = - REMOVED net. Interval: the scoring's descriptive bootstrap of the mean paired daily difference over all valid days.

| cell | period | days | v3 trades | cand. trades | v3 net | cand. net | difference | REMOVED (W/L) | REMOVED net | mean daily diff. | interval | v3 PF | cand. PF | v3 max DD | cand. max DD | DD change |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1-1 | development | 95 | 69 | 67 | -475.14 | -323.66 | 151.48 | 2 (1/1) | -151.48 | 1.59 | -2.81 .. 4.40 | 0.79 | 0.85 | 1058.46 | 868.64 | -189.82 |
| 1-1 | reference | 51 | 42 | 42 | 761.32 | 761.32 | 0.00 | 0 (0/0) | 0.00 | 0.00 | 0.00 .. 0.00 | 2.10 | 2.10 | 199.13 | 199.13 | 0.00 |
| 1-1 | combined | 146 | 111 | 109 | 286.18 | 437.66 | 151.48 | 2 (1/1) | -151.48 | 1.04 | -1.83 .. 2.86 | 1.10 | 1.16 | 1058.46 | 868.64 | -189.82 |
| 0.6-0.6 | development | 95 | 69 | 67 | -600.12 | -501.24 | 98.89 | 2 (1/1) | -98.89 | 1.04 | -1.64 .. 2.68 | 0.60 | 0.63 | 774.74 | 656.85 | -117.89 |
| 0.6-0.6 | reference | 51 | 42 | 42 | 162.99 | 162.99 | 0.00 | 0 (0/0) | 0.00 | 0.00 | 0.00 .. 0.00 | 1.30 | 1.30 | 188.43 | 188.43 | 0.00 |
| 0.6-0.6 | combined | 146 | 111 | 109 | -437.13 | -338.25 | 98.89 | 2 (1/1) | -98.89 | 0.68 | -1.07 .. 1.75 | 0.79 | 0.82 | 774.74 | 656.85 | -117.89 |
| 0.6-1.0 | development | 95 | 69 | 67 | -2785.36 | -2524.60 | 260.76 | 2 (0/2) | -260.76 | 2.74 | -2.23 .. 5.49 | 0.08 | 0.09 | 2807.69 | 2546.93 | -260.76 |
| 0.6-1.0 | reference | 51 | 42 | 42 | -826.50 | -826.50 | 0.00 | 0 (0/0) | 0.00 | 0.00 | 0.00 .. 0.00 | 0.32 | 0.32 | 890.16 | 890.16 | 0.00 |
| 0.6-1.0 | combined | 146 | 111 | 109 | -3611.86 | -3351.10 | 260.76 | 2 (0/2) | -260.76 | 1.79 | -1.45 .. 3.57 | 0.15 | 0.16 | 3632.35 | 3371.59 | -260.76 |
| 1.0-0.6 | development | 95 | 69 | 67 | 820.46 | 885.56 | 65.11 | 2 (1/1) | -65.11 | 0.69 | -1.67 .. 2.35 | 1.61 | 1.70 | 482.22 | 402.53 | -79.68 |
| 1.0-0.6 | reference | 51 | 42 | 42 | 1381.38 | 1381.38 | 0.00 | 0 (0/0) | 0.00 | 0.00 | 0.00 .. 0.00 | 5.84 | 5.84 | 223.20 | 223.20 | 0.00 |
| 1.0-0.6 | combined | 146 | 111 | 109 | 2201.83 | 2266.94 | 65.11 | 2 (1/1) | -65.11 | 0.45 | -1.08 .. 1.53 | 2.34 | 2.47 | 482.22 | 402.53 | -79.68 |

## Concentration and single-trade contribution (combined)

| cell | REMOVED net | largest loss | largest win | net without largest loss (R4 in the base cell) | net without largest win | top-1 share of absolute contribution |
|---|---|---|---|---|---|---|
| 1-1 | -151.48 | 2026-06-17 -189.82 | 2026-08-04 38.34 | 38.34 | -189.82 | 83.2 % |
| 0.6-0.6 | -98.89 | 2026-06-17 -117.89 | 2026-08-04 19.01 | 19.01 | -117.89 | 86.1 % |
| 0.6-1.0 | -260.76 | 2026-06-17 -211.54 | 2026-08-04 -49.22 | -49.22 | -211.54 | 81.1 % |
| 1.0-0.6 | -65.11 | 2026-06-17 -96.18 | 2026-08-04 31.07 | 31.07 | -96.18 | 75.6 % |

## R7 path risk (descriptive, base cell, combined)

Rates with their actual denominators; UNKNOWN is never counted as no risk. Fisher's exact test with 2 REMOVED trades has almost no power and is a description, not evidence.

| block | measure | REMOVED hits / known (unknown) | RETAINED hits / known (unknown) | Fisher p |
|---|---|---|---|---|
| fixedHorizonMarketPath | nearStrikeAt60m | 2 / 2 (0) | 14 / 109 (0) | 0.020 |
| holdingPeriod | stop | 1 / 2 (0) | 33 / 109 (0) | 0.521 |
| holdingPeriod | touch | 0 / 2 (0) | 1 / 109 (0) | 1.000 |

## RETAINED against REMOVED at entry (base cell, combined, descriptive)

| measure | RETAINED median (min .. max, valid / unknown) | REMOVED values |
|---|---|---|
| grossCreditUsd | 64.26 (49.68 .. 83.35, 109 / 0) | 54.29, 52.10 |
| netCreditUsd | 59.26 (44.68 .. 78.35, 109 / 0) | 49.29, 47.10 |
| grossCreditToWidth | 0.0643 (0.0497 .. 0.0834, 109 / 0) | 0.0543, 0.0521 |
| costToGrossCredit | 0.1556 (0.1200 .. 0.2013, 109 / 0) | 0.1842, 0.1919 |
| costToNetCredit | 0.1687 (0.1276 .. 0.2238, 109 / 0) | 0.2029, 0.2123 |
| minutesToExpiration | 360 (175 .. 360, 109 / 0) | 115, 110 |
| rawSignedDistancePts | 51.94 (31.91 .. 149.63, 109 / 0) | 22.18, 22.19 |
| entryEmPts | 74.20 (54.81 .. 116.05, 109 / 0) | 42.86, 42.82 |
| distanceToEntryEm | 0.698 (0.558 .. 1.289, 109 / 0) | 0.517, 0.518 |
| record belowMinCredit (true / false / unknown) | 103 / 6 / 0 | yes, yes |

Flags from the scoring: ['NO_REMOVED_TRADE_IN_REFERENCE (base cell)', "LARGEST_REMOVED_LOSS_DATES {'1-1': '2026-06-17', '0.6-0.6': '2026-06-17', '0.6-1.0': '2026-06-17', '1.0-0.6': '2026-06-17'}"]

