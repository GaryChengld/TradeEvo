# M016 report tables (descriptive, from score-c922fa1.json)

- Score JSON sha256 `3802e616dd486d778d4db3f466f1dda535a9863ceb668ae9608af34425231f94`.
- No signal, mark or classification is recomputed; values are sums over the scored per-trade records.

## 1. Loss reduction and profit sacrifice (combined period)

| cell | signal | early exits | v3 losers / winners exited | loss reduction | winners' v3 profit | winners' early-exit P&L | P&L sacrifice | net | top-3 / top-5 loss reductions | per loser / per winner |
|---|---|---|---|---|---|---|---|---|---|---|
| 1-1 | A | 70 | 25 / 45 | 1550.29 | 1874.76 | -846.68 | 2721.44 | -1171.15 | 326.95 / 482.23 | 62.01 / 60.48 |
| 1-1 | B | 55 | 25 / 30 | 1396.25 | 1274.21 | -797.71 | 2071.93 | -675.67 | 296.34 / 443.65 | 55.85 / 69.06 |
| 1-1 | C | 47 | 22 / 25 | 1188.63 | 1068.19 | -714.43 | 1782.62 | -593.99 | 287.28 / 428.55 | 54.03 / 71.30 |
| 0.6-0.6 | A | 73 | 29 / 44 | 1018.63 | 954.31 | -626.59 | 1580.90 | -562.27 | 177.22 / 270.39 | 35.13 / 35.93 |
| 0.6-0.6 | B | 55 | 28 / 27 | 880.97 | 595.59 | -541.72 | 1137.31 | -256.34 | 165.22 / 253.61 | 31.46 / 42.12 |
| 0.6-0.6 | C | 47 | 24 / 23 | 694.62 | 509.03 | -485.83 | 994.86 | -300.24 | 140.55 / 222.46 | 28.94 / 43.25 |
| 0.6-1.0 | A | 30 | 23 / 7 | 472.20 | 150.27 | -117.69 | 267.96 | 204.24 | 155.39 / 214.16 | 20.53 / 38.28 |
| 0.6-1.0 | B | 6 | 6 / 0 | 120.02 | 0.00 | 0.00 | 0.00 | 120.02 | 98.36 / 117.07 | 20.00 / - |
| 0.6-1.0 | C | 4 | 4 / 0 | 94.69 | 0.00 | 0.00 | 0.00 | 94.69 | 86.96 / 94.69 | 23.67 / - |
| 1.0-0.6 | A | 37 | 15 / 22 | 1090.59 | 886.98 | -174.84 | 1061.82 | 28.76 | 319.33 / 509.16 | 72.71 / 48.26 |
| 1.0-0.6 | B | 38 | 16 / 22 | 1216.04 | 881.98 | -144.06 | 1026.04 | 190.00 | 392.70 / 584.34 | 76.00 / 46.64 |
| 1.0-0.6 | C | 32 | 13 / 19 | 924.75 | 764.94 | -131.98 | 896.92 | 27.83 | 300.91 / 462.44 | 71.13 / 47.21 |

## 2. By period (C, net = loss reduction − sacrifice)

| cell | period | C exits | losers / winners | loss reduction | sacrifice | net |
|---|---|---|---|---|---|---|
| 1-1 | development | 30 | 16 / 14 | 907.31 | 1034.87 | -127.56 |
| 1-1 | reference | 17 | 6 / 11 | 281.32 | 747.75 | -466.43 |
| 0.6-0.6 | development | 30 | 17 / 13 | 450.42 | 575.76 | -125.34 |
| 0.6-0.6 | reference | 17 | 7 / 10 | 244.20 | 419.10 | -174.90 |
| 0.6-1.0 | development | 3 | 3 / 0 | 86.96 | 0.00 | 86.96 |
| 0.6-1.0 | reference | 1 | 1 / 0 | 7.72 | 0.00 | 7.72 |
| 1.0-0.6 | development | 25 | 12 / 13 | 864.72 | 613.37 | 251.35 |
| 1.0-0.6 | reference | 7 | 1 / 6 | 60.03 | 283.56 | -223.52 |

## 3. What C adds to A and to B (base cell and each cell; trades by set)

| cell | set | trades | v3 losers / winners | net improvement vs v3 |
|---|---|---|---|---|
| 1-1 | C | 47 | 22 / 25 | -593.99 |
| 1-1 | B not C | 8 | 3 / 5 | -132.92 |
| 1-1 | A not C | 23 | 3 / 20 | -983.17 |
| 1-1 | C later than A / B on the same trade | 47 | 26 / 5 | - |
| 0.6-0.6 | C | 47 | 24 / 23 | -300.24 |
| 0.6-0.6 | B not C | 8 | 4 / 4 | 13.16 |
| 0.6-0.6 | A not C | 26 | 5 / 21 | -535.74 |
| 0.6-0.6 | C later than A / B on the same trade | 47 | 30 / 5 | - |
| 0.6-1.0 | C | 4 | 4 / 0 | 94.69 |
| 0.6-1.0 | B not C | 2 | 2 / 0 | 25.33 |
| 0.6-1.0 | A not C | 26 | 19 / 7 | 70.89 |
| 0.6-1.0 | C later than A / B on the same trade | 4 | 3 / 0 | - |
| 1.0-0.6 | C | 32 | 13 / 19 | 27.83 |
| 1.0-0.6 | B not C | 6 | 3 / 3 | 103.85 |
| 1.0-0.6 | A not C | 5 | 2 / 3 | -54.45 |
| 1.0-0.6 | C later than A / B on the same trade | 32 | 6 / 2 | - |

## 4. Cross-cell consistency of C's triggered trades

| pair | both | only first | only second |
|---|---|---|---|
| 1-1 vs 0.6-0.6 | 46 | 1 | 1 |
| 1-1 vs 0.6-1.0 | 4 | 43 | 0 |
| 1-1 vs 1.0-0.6 | 27 | 20 | 5 |
| 0.6-0.6 vs 0.6-1.0 | 4 | 43 | 0 |
| 0.6-0.6 vs 1.0-0.6 | 26 | 21 | 6 |
| 0.6-1.0 vs 1.0-0.6 | 1 | 3 | 31 |

## 5. Path at the triggers (SPX direction over the same 10 minutes; VIX change co-observed)

| cell | signal | triggers | TOWARD / UNCHANGED / AWAY / UNKNOWN | VIX rose | VIX rose and TOWARD | median SPX move toward (pts) | median VIX change |
|---|---|---|---|---|---|---|---|
| 1-1 | A | 70 | 39 / 0 / 3 / 28 | 16 | 14 | 8.65 | -0.01 |
| 1-1 | B | 55 | 55 / 0 / 0 / 0 | 25 | 25 | 9.72 | -0.01 |
| 1-1 | C | 47 | 47 / 0 / 0 / 0 | 21 | 21 | 9.72 | -0.01 |
| 0.6-0.6 | A | 73 | 41 / 0 / 4 / 28 | 14 | 12 | 8.46 | -0.03 |
| 0.6-0.6 | B | 55 | 55 / 0 / 0 / 0 | 26 | 26 | 9.49 | 0.00 |
| 0.6-0.6 | C | 47 | 47 / 0 / 0 / 0 | 22 | 22 | 9.49 | 0.00 |
| 0.6-1.0 | A | 30 | 15 / 0 / 4 / 11 | 6 | 5 | 5.21 | -0.04 |
| 0.6-1.0 | B | 6 | 6 / 0 / 0 / 0 | 3 | 3 | 12.14 | 0.06 |
| 0.6-1.0 | C | 4 | 4 / 0 / 0 / 0 | 2 | 2 | 13.94 | 0.06 |
| 1.0-0.6 | A | 37 | 33 / 0 / 1 / 3 | 14 | 13 | 10.21 | 0.00 |
| 1.0-0.6 | B | 38 | 38 / 0 / 0 / 0 | 23 | 23 | 10.71 | 0.02 |
| 1.0-0.6 | C | 32 | 32 / 0 / 0 / 0 | 16 | 16 | 10.71 | 0.01 |

## 6. Held-side conditions at the trigger (base cell)

### A (70 triggers)

- Items lost at the trigger (TRUE at entry, FALSE now): {'put-above-vwap': 28, 'call-below-vwap': 20, 'call-vix-rising': 12, 'put-vix-falling': 7, 'call-add-weak': 5, 'put-add-strong': 4, 'call-up-exhaustion': 1, 'put-down-exhaustion': 1}.
- Items newly TRUE at the trigger: {'put-vix-falling': 4, 'put-add-strong': 1, 'call-vix-rising': 1}.
- Items kept: {'positive-gamma': 46, 'put-short-below-wall': 24, 'call-short-above-wall': 22, 'put-vix-falling': 21, 'put-add-strong': 19, 'call-vix-rising': 13, 'call-add-weak': 11, 'put-above-vwap': 9, 'call-below-vwap': 7, 'put-down-exhaustion': 2, 'call-up-exhaustion': 1}.
- Triggers with at least one new item: 6; with no item lost (score < 5 from points never TRUE at entry is impossible, so 0 expected): 0.
- CLR at the trigger: n 70, min 0.20, median 0.40, max 0.60.
- Triggers at entry + 5 min: 28 (v3 outcome {'TAKE_PROFIT': 18, 'STOP_LOSS': 10}).
- Thesis after its first invalidation, over v3's held steps: {'not recovered / v3 STOP_LOSS': 14, 'recovered to HOLDS / v3 TAKE_PROFIT': 39, 'not recovered / v3 TAKE_PROFIT': 6, 'recovered to HOLDS / v3 STOP_LOSS': 11}.

### C (47 triggers)

- Items lost at the trigger (TRUE at entry, FALSE now): {'put-above-vwap': 20, 'call-below-vwap': 19, 'call-vix-rising': 7, 'call-add-weak': 4, 'put-add-strong': 3, 'put-vix-falling': 2, 'call-up-exhaustion': 1}.
- Items newly TRUE at the trigger: {'put-vix-falling': 1, 'put-add-strong': 1}.
- Items kept: {'positive-gamma': 34, 'put-vix-falling': 17, 'call-short-above-wall': 16, 'put-short-below-wall': 13, 'call-vix-rising': 12, 'put-add-strong': 12, 'call-add-weak': 9, 'put-above-vwap': 3, 'call-up-exhaustion': 1}.
- Triggers with at least one new item: 2; with no item lost (score < 5 from points never TRUE at entry is impossible, so 0 expected): 0.
- CLR at the trigger: n 47, min 0.20, median 0.40, max 0.80.
- Triggers at entry + 5 min: 0 (v3 outcome {}).
- Thesis after its first invalidation, over v3's held steps: {'not recovered / v3 STOP_LOSS': 13, 'recovered to HOLDS / v3 TAKE_PROFIT': 22, 'not recovered / v3 TAKE_PROFIT': 3, 'recovered to HOLDS / v3 STOP_LOSS': 9}.

- All 74 trades with an INVALIDATED held step: {'not recovered / v3 STOP_LOSS': 14, 'recovered / v3 TAKE_PROFIT': 43, 'not recovered / v3 TAKE_PROFIT': 6, 'recovered / v3 STOP_LOSS': 11}.

## 7. v3's worst trades and the signals (each cell)

### 1-1

| # | date | side | entry | score | entry fill | first INVALIDATED | first worsening loss | first C | first BROKEN-TOWARD | v3 exit | v3 net | A net (min earlier) | B net (min earlier) | C net (min earlier) | C loss reduced | C path | why no C before the stop |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-06-17 | CALL | 14:05 | 5 | 0.493 | - | - | - | - | 14:10 STOP_LOSS | -189.82 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 2 | 2026-06-01 | CALL | 10:00 | 5 | 0.579 | 10:05 | 10:10 | 10:10 | 11:35 | 13:45 STOP_LOSS | -171.30 | -13.18 (220) | -43.28 (215) | -43.28 (215) | 128.03 | TOWARD |  |
| 3 | 2026-06-09 | PUT | 11:15 | 5 | 0.575 | - | - | - | 11:20 | 11:25 STOP_LOSS | -150.27 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 4 | 2026-07-02 | PUT | 10:00 | 5 | 0.620 | - | 10:25 | - | - | 10:30 STOP_LOSS | -123.87 | - | -38.40 (5) | - | - | - | held-side score never < 5 on a held step (score ≥ 5 to the stop) |
| 5 | 2026-09-28 | CALL | 10:55 | 5 | 0.626 | - | 11:05 | - | - | 11:10 STOP_LOSS | -106.88 | - | -40.80 (5) | - | - | - | held-side score never < 5 on a held step (score ≥ 5 to the stop) |
| 6 | 2026-07-09 | PUT | 10:00 | 5 | 0.565 | 10:10 | 10:15 | 10:15 | - | 10:20 STOP_LOSS | -103.12 | -23.71 (10) | -36.97 (5) | -36.97 (5) | 66.15 | TOWARD |  |
| 7 | 2026-04-09 | CALL | 10:10 | 5 | 0.708 | 10:50 | 11:20 | 11:20 | 11:20 | 11:55 STOP_LOSS | -100.88 | -18.03 (35) | -18.03 (35) | -18.03 (35) | 82.85 | TOWARD |  |
| 8 | 2026-10-08 | PUT | 10:00 | 6 | 0.593 | 10:50 | 12:50 | 12:50 | 11:20 | 13:05 STOP_LOSS | -90.77 | -4.80 (110) | -14.37 (15) | -14.37 (15) | 76.40 | TOWARD |  |
| 9 | 2026-05-18 | PUT | 12:25 | 5 | 0.538 | - | - | - | - | 12:30 STOP_LOSS | -90.59 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 10 | 2026-06-22 | PUT | 10:00 | 5 | 0.622 | 10:20 | 10:20 | 10:20 | - | 10:25 STOP_LOSS | -90.20 | -45.41 (5) | -45.41 (5) | -45.41 (5) | 44.79 | TOWARD |  |

### 0.6-0.6

| # | date | side | entry | score | entry fill | first INVALIDATED | first worsening loss | first C | first BROKEN-TOWARD | v3 exit | v3 net | A net (min earlier) | B net (min earlier) | C net (min earlier) | C loss reduced | C path | why no C before the stop |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-06-17 | CALL | 14:05 | 5 | 0.276 | - | - | - | - | 14:10 STOP_LOSS | -117.89 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 2 | 2026-06-09 | PUT | 11:15 | 5 | 0.325 | - | - | - | 11:20 | 11:25 STOP_LOSS | -94.16 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 3 | 2026-07-02 | PUT | 10:00 | 5 | 0.352 | - | 10:25 | - | - | 10:30 STOP_LOSS | -78.32 | - | -27.04 (5) | - | - | - | held-side score never < 5 on a held step (score ≥ 5 to the stop) |
| 4 | 2026-05-21 | CALL | 10:20 | 6 | 0.331 | 11:00 | 10:35 | - | 13:15 | 13:20 STOP_LOSS | -75.87 | -17.99 (140) | -14.09 (165) | - | - | - | both appeared (invalidated 11:00, worsening 10:35) but never on the same held step |
| 5 | 2026-09-28 | CALL | 10:55 | 5 | 0.356 | - | 11:05 | - | - | 11:10 STOP_LOSS | -68.13 | - | -28.48 (5) | - | - | - | held-side score never < 5 on a held step (score ≥ 5 to the stop) |
| 6 | 2026-11-02 | PUT | 10:00 | 5 | 0.317 | 11:00 | 12:45 | 12:45 | 12:35 | 14:25 STOP_LOSS | -67.13 | -3.85 (110) | -14.96 (100) | -14.96 (100) | 52.17 | TOWARD |  |
| 7 | 2026-07-09 | PUT | 10:00 | 5 | 0.319 | 10:10 | 10:15 | 10:15 | - | 10:20 STOP_LOSS | -65.87 | -18.23 (10) | -26.18 (5) | -26.18 (5) | 39.69 | TOWARD |  |
| 8 | 2026-10-08 | PUT | 10:00 | 6 | 0.336 | 10:50 | 12:50 | 12:50 | 11:20 | 13:05 STOP_LOSS | -58.46 | -2.40 (130) | -12.62 (15) | -12.62 (15) | 45.84 | TOWARD |  |
| 9 | 2026-05-18 | PUT | 12:25 | 5 | 0.303 | - | - | - | - | 12:30 STOP_LOSS | -58.35 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 10 | 2026-06-22 | PUT | 10:00 | 5 | 0.353 | 10:20 | 10:20 | 10:20 | - | 10:25 STOP_LOSS | -58.12 | -31.25 (5) | -31.25 (5) | -31.25 (5) | 26.87 | TOWARD |  |

### 0.6-1.0

| # | date | side | entry | score | entry fill | first INVALIDATED | first worsening loss | first C | first BROKEN-TOWARD | v3 exit | v3 net | A net (min earlier) | B net (min earlier) | C net (min earlier) | C loss reduced | C path | why no C before the stop |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-06-17 | CALL | 14:05 | 5 | 0.276 | - | - | - | - | 14:10 STOP_LOSS | -211.54 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 2 | 2026-05-18 | PUT | 12:25 | 5 | 0.303 | - | - | - | - | 12:30 STOP_LOSS | -114.10 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 3 | 2026-09-25 | PUT | 10:00 | 6 | 0.288 | - | - | - | - | 10:05 STOP_LOSS | -110.33 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 4 | 2026-08-28 | CALL | 10:00 | 6 | 0.340 | 10:35 | 10:40 | 10:40 | - | 10:45 STOP_LOSS | -98.21 | -26.00 (10) | -37.06 (5) | -37.06 (5) | 61.14 | TOWARD |  |
| 5 | 2026-06-09 | PUT | 11:15 | 5 | 0.325 | - | - | - | - | 11:20 STOP_LOSS | -74.64 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 6 | 2026-05-14 | CALL | 10:00 | 6 | 0.368 | - | - | - | - | 10:05 STOP_LOSS | -74.41 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 7 | 2026-05-07 | CALL | 12:20 | 5 | 0.261 | - | - | - | - | 12:25 STOP_LOSS | -72.60 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 8 | 2026-05-13 | CALL | 10:05 | 5 | 0.368 | - | - | - | - | 10:25 STOP_LOSS | -70.36 | - | - | - | - | - | held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 9 | 2026-06-03 | CALL | 10:00 | 5 | 0.394 | - | - | - | - | 10:05 STOP_LOSS | -68.70 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 10 | 2026-11-23 | CALL | 11:05 | 5 | 0.450 | - | - | - | - | 11:10 STOP_LOSS | -68.38 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |

### 1.0-0.6

| # | date | side | entry | score | entry fill | first INVALIDATED | first worsening loss | first C | first BROKEN-TOWARD | v3 exit | v3 net | A net (min earlier) | B net (min earlier) | C net (min earlier) | C loss reduced | C path | why no C before the stop |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-09-28 | CALL | 10:55 | 5 | 0.626 | 12:20 | 11:05 | - | - | 12:25 STOP_LOSS | -165.28 | -65.10 (5) | -1.44 (80) | - | - | - | both appeared (invalidated 12:20, worsening 11:05) but never on the same held step |
| 2 | 2026-06-22 | PUT | 10:00 | 5 | 0.622 | 10:20 | 10:20 | 10:20 | 10:25 | 10:35 STOP_LOSS | -120.71 | -4.39 (15) | -4.39 (15) | -4.39 (15) | 116.32 | TOWARD |  |
| 3 | 2026-07-02 | PUT | 10:00 | 5 | 0.620 | 10:30 | 10:25 | 10:30 | - | 10:45 STOP_LOSS | -112.79 | -51.52 (15) | -0.25 (20) | -51.52 (15) | 61.27 | TOWARD |  |
| 4 | 2026-05-13 | CALL | 10:05 | 5 | 0.646 | 10:40 | 10:55 | 11:35 | 10:25 | 12:25 STOP_LOSS | -105.46 | -2.64 (85) | -6.25 (90) | -13.30 (50) | 92.16 | TOWARD |  |
| 5 | 2026-05-19 | CALL | 10:20 | 5 | 0.672 | 10:25 | 12:35 | 12:35 | - | 13:05 STOP_LOSS | -101.43 | -9.00 (30) | -9.00 (30) | -9.00 (30) | 92.43 | TOWARD |  |
| 6 | 2026-04-09 | CALL | 10:10 | 5 | 0.708 | 10:50 | 11:50 | 11:50 | 11:20 | 12:05 STOP_LOSS | -100.23 | -2.82 (30) | -15.51 (15) | -15.51 (15) | 84.72 | TOWARD |  |
| 7 | 2026-06-17 | CALL | 14:05 | 5 | 0.493 | - | - | - | - | 14:10 STOP_LOSS | -96.18 | - | - | - | - | - | held ≤ 10 min (no worsening step possible before the stop); loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step); held-side score never < 5 on a held step (score ≥ 5 to the stop); no persistent worsening with a loss before the stop |
| 8 | 2026-06-01 | CALL | 10:00 | 5 | 0.579 | 10:05 | 10:10 | 10:10 | 11:35 | 13:45 STOP_LOSS | -81.64 | -4.83 (215) | -4.83 (215) | -4.83 (215) | 76.82 | TOWARD |  |
| 9 | 2026-07-13 | PUT | 10:00 | 5 | 0.593 | 10:05 | 10:45 | 10:45 | 10:20 | 12:35 STOP_LOSS | -77.00 | -19.29 (135) | -21.41 (110) | -21.41 (110) | 55.59 | TOWARD |  |
| 10 | 2026-05-04 | PUT | 10:20 | 5 | 0.508 | 10:25 | 11:20 | 11:20 | 11:20 | 11:25 STOP_LOSS | -75.74 | -32.45 (5) | -32.45 (5) | -32.45 (5) | 43.29 | TOWARD |  |

## 8. Why C gave no exit before each v3 stop (all stops, each cell)

- 1-1: 34 stops, C before the stop on 22; reasons on the other 12 (a trade can have several): {'held-side score never < 5 on a held step (score ≥ 5 to the stop)': 9, 'no persistent worsening with a loss before the stop': 9, 'held ≤ 10 min (no worsening step possible before the stop)': 6, 'loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step)': 4}.
- 0.6-0.6: 38 stops, C before the stop on 24; reasons on the other 14 (a trade can have several): {'no persistent worsening with a loss before the stop': 10, 'held-side score never < 5 on a held step (score ≥ 5 to the stop)': 9, 'held ≤ 10 min (no worsening step possible before the stop)': 7, 'loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step)': 4, 'both appeared': 1}.
- 0.6-1.0: 81 stops, C before the stop on 4; reasons on the other 77 (a trade can have several): {'no persistent worsening with a loss before the stop': 75, 'held-side score never < 5 on a held step (score ≥ 5 to the stop)': 58, 'held ≤ 10 min (no worsening step possible before the stop)': 52, 'loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step)': 44}.
- 1.0-0.6: 19 stops, C before the stop on 13; reasons on the other 6 (a trade can have several): {'held-side score never < 5 on a held step (score ≥ 5 to the stop)': 3, 'no persistent worsening with a loss before the stop': 3, 'held ≤ 10 min (no worsening step possible before the stop)': 2, 'both appeared': 2, 'loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step)': 1}.

## 9. Each scheme's own worst trades (combined period)

### 1-1

| scheme | worst 5 (date entry: net, changed from v3?) | worst-5 sum | worst-10 sum |
|---|---|---|---|
| v3 | 2026-06-17 14:05: -189.82, 2026-06-01 10:00: -171.30, 2026-06-09 11:15: -150.27, 2026-07-02 10:00: -123.87, 2026-09-28 10:55: -106.88 | -742.13 | -1217.69 |
| A | 2026-06-17 14:05: -189.82 (v3), 2026-06-09 11:15: -150.27 (v3), 2026-07-02 10:00: -123.87 (v3), 2026-09-28 10:55: -106.88 (v3), 2026-05-18 12:25: -90.59 (v3) | -661.42 | -977.83 |
| B | 2026-06-17 14:05: -189.82 (v3), 2026-06-09 11:15: -150.27 (v3), 2026-05-18 12:25: -90.59 (v3), 2026-09-25 10:00: -87.78 (v3), 2026-05-14 10:00: -73.80 (v3) | -592.25 | -908.53 |
| C | 2026-06-17 14:05: -189.82 (v3), 2026-06-09 11:15: -150.27 (v3), 2026-07-02 10:00: -123.87 (v3), 2026-09-28 10:55: -106.88 (v3), 2026-05-18 12:25: -90.59 (v3) | -661.42 | -1025.93 |

### 0.6-0.6

| scheme | worst 5 (date entry: net, changed from v3?) | worst-5 sum | worst-10 sum |
|---|---|---|---|
| v3 | 2026-06-17 14:05: -117.89, 2026-06-09 11:15: -94.16, 2026-07-02 10:00: -78.32, 2026-05-21 10:20: -75.87, 2026-09-28 10:55: -68.13 | -434.36 | -742.30 |
| A | 2026-06-17 14:05: -117.89 (v3), 2026-06-09 11:15: -94.16 (v3), 2026-07-02 10:00: -78.32 (v3), 2026-09-28 10:55: -68.13 (v3), 2026-05-18 12:25: -58.35 (v3) | -416.85 | -626.70 |
| B | 2026-06-17 14:05: -117.89 (v3), 2026-06-09 11:15: -94.16 (v3), 2026-05-18 12:25: -58.35 (v3), 2026-09-25 10:00: -56.67 (v3), 2026-05-14 10:00: -48.28 (v3) | -375.35 | -585.12 |
| C | 2026-06-17 14:05: -117.89 (v3), 2026-06-09 11:15: -94.16 (v3), 2026-07-02 10:00: -78.32 (v3), 2026-05-21 10:20: -75.87 (v3), 2026-09-28 10:55: -68.13 (v3) | -434.36 | -688.41 |

### 0.6-1.0

| scheme | worst 5 (date entry: net, changed from v3?) | worst-5 sum | worst-10 sum |
|---|---|---|---|
| v3 | 2026-06-17 14:05: -211.54, 2026-05-18 12:25: -114.10, 2026-09-25 10:00: -110.33, 2026-08-28 10:00: -98.21, 2026-06-09 11:15: -74.64 | -608.81 | -963.27 |
| A | 2026-06-17 14:05: -211.54 (v3), 2026-05-18 12:25: -114.10 (v3), 2026-09-25 10:00: -110.33 (v3), 2026-06-09 11:15: -74.64 (v3), 2026-05-14 10:00: -74.41 (v3) | -585.02 | -931.89 |
| B | 2026-06-17 14:05: -211.54 (v3), 2026-05-18 12:25: -114.10 (v3), 2026-09-25 10:00: -110.33 (v3), 2026-06-09 11:15: -74.64 (v3), 2026-05-14 10:00: -74.41 (v3) | -585.02 | -931.89 |
| C | 2026-06-17 14:05: -211.54 (v3), 2026-05-18 12:25: -114.10 (v3), 2026-09-25 10:00: -110.33 (v3), 2026-06-09 11:15: -74.64 (v3), 2026-05-14 10:00: -74.41 (v3) | -585.02 | -931.89 |

### 1.0-0.6

| scheme | worst 5 (date entry: net, changed from v3?) | worst-5 sum | worst-10 sum |
|---|---|---|---|
| v3 | 2026-09-28 10:55: -165.28, 2026-06-22 10:00: -120.71, 2026-07-02 10:00: -112.79, 2026-05-13 10:05: -105.46, 2026-05-19 10:20: -101.43 | -605.67 | -1036.45 |
| A | 2026-06-17 14:05: -96.18 (v3), 2026-06-10 10:00: -74.76 (v3), 2026-06-09 11:15: -69.16 (v3), 2026-09-28 10:55: -65.10 (early), 2026-05-07 12:20: -56.61 (v3) | -361.81 | -549.37 |
| B | 2026-06-17 14:05: -96.18 (v3), 2026-06-09 11:15: -69.16 (v3), 2026-09-25 10:00: -57.93 (v3), 2026-05-07 12:20: -43.27 (early), 2026-05-27 12:40: -34.64 (early) | -301.18 | -412.77 |
| C | 2026-09-28 10:55: -165.28 (v3), 2026-06-17 14:05: -96.18 (v3), 2026-06-10 10:00: -74.76 (v3), 2026-06-09 11:15: -69.16 (v3), 2026-09-25 10:00: -57.93 (v3) | -463.30 | -659.94 |

## 10. BROKEN-TOWARD timing (base cell, descriptive)

- Trades with BROKEN-TOWARD on a held step: 29 (v3 {'STOP_LOSS': 14, 'TAKE_PROFIT': 15}).
- vs first INVALIDATED: {'after': 17, 'before': 5, 'same': 5, 'never': 2}.
- vs first worsening loss: {'same': 8, 'before': 7, 'after': 10, 'never': 4}.
- vs first C: {'same': 8, 'before': 7, 'after': 10, 'never': 4}.
- Stops among them: 14; minutes from first BROKEN-TOWARD to the stop: [5, 5, 5, 10, 20, 30, 35, 55, 60, 75, 80, 105, 115, 130].
- Recovered (ended during the trade): 19.

