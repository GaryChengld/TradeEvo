# E004 pricing scenarios

Output of `python scripts/e004-pricing-scenarios.py <control> <16 cells>` on the official runs from clean commit
`758b993` (2026-12-01), unedited below this note. Control `20261201-050911-69d12919`; cells (a, b):
0.6/0.6 `050921-3ee80650`, 0.6/0.8 `050928-27e51e71`, 0.6/1.0 `050935-8e6c24e9`, 0.6/1.2 `050943-6721e4f8`,
0.8/0.6 `050950-6092d94f`, 0.8/0.8 `050956-eda19222`, 0.8/1.0 `051003-5eec2873`, 0.8/1.2 `051010-6f04c64c`,
1.0/0.6 `051017-0492009c`, 1.0/0.8 `051025-9c36a2c5`, 1.0/1.0 `051032-ffb61615`, 1.0/1.2 `051038-1b3f2334`,
1.2/0.6 `051046-be03e132`, 1.2/0.8 `051053-a8a61556`, 1.2/1.0 `051102-ec87c733`, 1.2/1.2 `051109-d05bd7db`
(all prefixed `20261201-`, in `C:\Workspaces\sharedData\ODTE-SPX\backtest-results`).

## Acceptance checks

| Check | Result | Detail |
|---|---|---|
| same engine commit in all runs | PASS |  |
| all runs from a clean tree | PASS |  |
| same data hash in all runs | PASS |  |
| same pricing hash in all runs | PASS |  |
| control has no priceScenario | PASS |  |
| exactly the 16 grid cells, no duplicates | PASS | 16 cell files, 0 duplicated |
| same strategy config | PASS | ignoring settings.trace and settings.priceScenario |
| every trade has netPnl and closeDistancePts | PASS |  |
| entries equal the control in every cell | PASS | differing cells: [] |
| (1.0, 1.0) cell equals the control trade for trade | PASS |  |
| hold-to-close at a = 0.6 is 7.05 | PASS | (0.6, 0.6): 7.05, (0.6, 0.8): 7.05, (0.6, 1.0): 7.05, (0.6, 1.2): 7.05 |
| hold-to-close equal across b for each a | PASS | a=0.6: [7.05], a=0.8: [1431.07], a=1.0: [2855.09], a=1.2: [4279.1] |
| SETTLED_AT_CLOSE exits equal the close intrinsic | PASS | [] |

Acceptance checks: PASS

## C1 reported values (not tested)

| Cell | Trades | Net P&L | Expectancy | Per valid day | Profit factor | Max drawdown | Net / DD | Stops | All-trade hold-to-close |
|---|---|---|---|---|---|---|---|---|---|
| control | 111 | +286.18 | +2.58 | +1.96 | 1.10 | 1058.5 | +0.270 | 34 | +2855.09 |
| a=0.6 b=0.6 | 111 | -437.13 | -3.94 | -2.99 | 0.79 | 774.7 | -0.564 | 38 | +7.05 |
| a=0.6 b=0.8 | 111 | -1827.44 | -16.46 | -12.52 | 0.39 | 1891.9 | -0.966 | 57 | +7.05 |
| a=0.6 b=1.0 | 111 | -3611.86 | -32.54 | -24.74 | 0.15 | 3632.4 | -0.994 | 81 | +7.05 |
| a=0.6 b=1.2 | 111 | -5065.81 | -45.64 | -34.70 | 0.07 | 5065.8 | -1.000 | 94 | +7.05 |
| a=0.8 b=0.6 | 111 | +1270.56 | +11.45 | +8.70 | 1.81 | 559.6 | +2.271 | 23 | +1431.07 |
| a=0.8 b=0.8 | 111 | -11.99 | -0.11 | -0.08 | 1.00 | 887.1 | -0.014 | 35 | +1431.07 |
| a=0.8 b=1.0 | 111 | -1304.88 | -11.76 | -8.94 | 0.61 | 1639.6 | -0.796 | 48 | +1431.07 |
| a=0.8 b=1.2 | 111 | -3382.60 | -30.47 | -23.17 | 0.30 | 3412.0 | -0.991 | 67 | +1431.07 |
| a=1.0 b=0.6 | 111 | +2201.83 | +19.84 | +15.08 | 2.34 | 482.2 | +4.566 | 19 | +2855.09 |
| a=1.0 b=0.8 | 111 | +1684.52 | +15.18 | +11.54 | 1.84 | 784.9 | +2.146 | 24 | +2855.09 |
| a=1.0 b=1.0 | 111 | +286.18 | +2.58 | +1.96 | 1.10 | 1058.5 | +0.270 | 34 | +2855.09 |
| a=1.0 b=1.2 | 111 | -1176.85 | -10.60 | -8.06 | 0.71 | 1648.3 | -0.714 | 43 | +2855.09 |
| a=1.2 b=0.6 | 111 | +3269.73 | +29.46 | +22.40 | 2.83 | 642.5 | +5.089 | 13 | +4279.10 |
| a=1.2 b=0.8 | 111 | +2872.64 | +25.88 | +19.68 | 2.47 | 565.2 | +5.083 | 19 | +4279.10 |
| a=1.2 b=1.0 | 111 | +2075.55 | +18.70 | +14.22 | 1.83 | 972.1 | +2.135 | 24 | +4279.10 |
| a=1.2 b=1.2 | 111 | +696.79 | +6.28 | +4.77 | 1.20 | 1294.2 | +0.538 | 32 | +4279.10 |

## C1  net P&L > 0

Baseline (control): PASS, net +286.18

Classification: **REVERSED** (pass 8, fail 8, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | FAIL (net -437.13) | FAIL (net -1827.44) | FAIL (net -3611.86) | FAIL (net -5065.81) |
| 0.8 | PASS (net +1270.56) | FAIL (net -11.99) | FAIL (net -1304.88) | FAIL (net -3382.60) |
| 1.0 | PASS (net +2201.83) | PASS (net +1684.52) | PASS (net +286.18) | FAIL (net -1176.85) |
| 1.2 | PASS (net +3269.73) | PASS (net +2872.64) | PASS (net +2075.55) | PASS (net +696.79) |

## C2  unconfirmed stops are > 50 % of losses

Baseline (control): PASS, 22 of 34 losses = 64.7 %

Classification: **SENSITIVE** (pass 13, fail 3, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (24 of 38 losses = 63.2 %) | PASS (42 of 57 losses = 73.7 %) | PASS (65 of 81 losses = 80.2 %) | PASS (78 of 94 losses = 83.0 %) |
| 0.8 | PASS (12 of 23 losses = 52.2 %) | PASS (23 of 35 losses = 65.7 %) | PASS (34 of 48 losses = 70.8 %) | PASS (52 of 67 losses = 77.6 %) |
| 1.0 | FAIL (8 of 19 losses = 42.1 %) | PASS (13 of 24 losses = 54.2 %) | PASS (22 of 34 losses = 64.7 %) | PASS (29 of 43 losses = 67.4 %) |
| 1.2 | FAIL (4 of 13 losses = 30.8 %) | FAIL (8 of 19 losses = 42.1 %) | PASS (13 of 24 losses = 54.2 %) | PASS (20 of 32 losses = 62.5 %) |

## C3  holding stopped trades beats stopping them

Baseline (control): PASS, 34 stops, held +579.2 vs actual -2983.2, diff +3562.4

Classification: **ROBUST** (pass 16, fail 0, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (38 stops, held -1142.3 vs actual -2041.0, diff +898.8) | PASS (57 stops, held -819.4 vs actual -3014.2, diff +2194.8) | PASS (81 stops, held -1005.4 vs actual -4259.1, diff +3253.8) | PASS (94 stops, held -577.8 vs actual -5446.3, diff +4868.5) |
| 0.8 | PASS (23 stops, held -350.2 vs actual -1563.4, diff +1213.2) | PASS (35 stops, held +192.0 vs actual -2469.7, diff +2661.8) | PASS (48 stops, held -208.8 vs actual -3377.2, diff +3168.5) | PASS (67 stops, held +383.9 vs actual -4800.2, diff +5184.1) |
| 1.0 | PASS (19 stops, held -278.8 vs actual -1640.6, diff +1361.8) | PASS (24 stops, held -7.4 vs actual -2014.3, diff +2006.9) | PASS (34 stops, held +579.2 vs actual -2983.2, diff +3562.4) | PASS (43 stops, held +124.0 vs actual -4079.1, diff +4203.1) |
| 1.2 | PASS (13 stops, held +542.3 vs actual -1787.3, diff +2329.6) | PASS (19 stops, held -37.3 vs actual -1957.6, diff +1920.2) | PASS (24 stops, held +293.3 vs actual -2511.7, diff +2805.0) | PASS (32 stops, held +867.4 vs actual -3447.1, diff +4314.5) |

## C4  development period < 0 and reference period > 0

Baseline (control): PASS, -475 / +761

Classification: **SENSITIVE** (pass 6, fail 10, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (-600 / +163) | FAIL (-1504 / -323) | FAIL (-2785 / -827) | FAIL (-3345 / -1721) |
| 0.8 | FAIL (+270 / +1001) | PASS (-472 / +460) | PASS (-1440 / +136) | FAIL (-2599 / -784) |
| 1.0 | FAIL (+820 / +1381) | FAIL (+374 / +1311) | PASS (-475 / +761) | PASS (-1334 / +157) |
| 1.2 | FAIL (+1402 / +1867) | FAIL (+1030 / +1842) | FAIL (+455 / +1620) | PASS (-425 / +1121) |

## C5  10:00 expectancy < 10:05-10:55 expectancy

Baseline (control): PASS, +0.50 vs +15.35

Classification: **SENSITIVE** (pass 13, fail 3, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (-5.78 vs +3.38) | PASS (-20.96 vs -0.25) | PASS (-32.52 vs -21.88) | PASS (-43.16 vs -36.74) |
| 0.8 | PASS (+12.50 vs +15.15) | PASS (-2.53 vs +10.44) | PASS (-17.68 vs +7.70) | PASS (-35.69 vs -11.29) |
| 1.0 | FAIL (+23.41 vs +18.65) | PASS (+16.57 vs +22.94) | PASS (+0.50 vs +15.35) | PASS (-18.48 vs +9.23) |
| 1.2 | FAIL (+36.43 vs +35.43) | FAIL (+29.34 vs +26.68) | PASS (+20.15 vs +28.92) | PASS (+6.08 vs +19.99) |

## C6  PUT expectancy > CALL expectancy

Baseline (control): PASS, +3.49 vs +1.43

Classification: **REVERSED** (pass 13, fail 3, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (-3.85 vs -4.05) | PASS (-13.72 vs -19.93) | PASS (-27.40 vs -39.05) | PASS (-44.65 vs -46.89) |
| 0.8 | PASS (+13.33 vs +9.06) | FAIL (-0.18 vs -0.01) | FAIL (-11.97 vs -11.48) | PASS (-24.12 vs -38.51) |
| 1.0 | PASS (+23.96 vs +14.62) | PASS (+16.79 vs +13.13) | PASS (+3.49 vs +1.43) | PASS (-9.53 vs -11.96) |
| 1.2 | FAIL (+26.06 vs +33.75) | PASS (+29.50 vs +21.30) | PASS (+20.70 vs +16.17) | PASS (+9.96 vs +1.62) |

## C7a  wall TRUE vs not TRUE, dev period

Baseline (control): PASS, diff +37.52 (baseline sign +1)

Classification: **SENSITIVE** (pass 15, fail 1, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (diff +16.89 (baseline sign +1)) | PASS (diff +17.49 (baseline sign +1)) | PASS (diff +7.96 (baseline sign +1)) | PASS (diff +12.74 (baseline sign +1)) |
| 0.8 | PASS (diff +19.09 (baseline sign +1)) | PASS (diff +31.17 (baseline sign +1)) | PASS (diff +37.20 (baseline sign +1)) | PASS (diff +23.98 (baseline sign +1)) |
| 1.0 | PASS (diff +19.14 (baseline sign +1)) | PASS (diff +28.77 (baseline sign +1)) | PASS (diff +37.52 (baseline sign +1)) | PASS (diff +40.41 (baseline sign +1)) |
| 1.2 | FAIL (diff -5.02 (baseline sign +1)) | PASS (diff +22.29 (baseline sign +1)) | PASS (diff +36.31 (baseline sign +1)) | PASS (diff +51.47 (baseline sign +1)) |

## C7b  wall TRUE vs not TRUE, ref period

Baseline (control): PASS, diff -9.02 (baseline sign -1)

Classification: **SENSITIVE** (pass 9, fail 7, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (diff -9.01 (baseline sign -1)) | PASS (diff -2.64 (baseline sign -1)) | PASS (diff -16.24 (baseline sign -1)) | PASS (diff -36.89 (baseline sign -1)) |
| 0.8 | FAIL (diff +1.67 (baseline sign -1)) | PASS (diff -9.07 (baseline sign -1)) | PASS (diff -5.27 (baseline sign -1)) | PASS (diff -13.11 (baseline sign -1)) |
| 1.0 | FAIL (diff +22.74 (baseline sign -1)) | FAIL (diff +3.04 (baseline sign -1)) | PASS (diff -9.02 (baseline sign -1)) | FAIL (diff +3.70 (baseline sign -1)) |
| 1.2 | FAIL (diff +22.26 (baseline sign -1)) | FAIL (diff +8.27 (baseline sign -1)) | FAIL (diff +3.26 (baseline sign -1)) | PASS (diff -6.59 (baseline sign -1)) |

## C7c  score 5 vs >= 6, dev period

Baseline (control): PASS, diff -25.08 (baseline sign -1)

Classification: **ROBUST** (pass 16, fail 0, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (diff -10.79 (baseline sign -1)) | PASS (diff -19.00 (baseline sign -1)) | PASS (diff -18.24 (baseline sign -1)) | PASS (diff -19.93 (baseline sign -1)) |
| 0.8 | PASS (diff -19.40 (baseline sign -1)) | PASS (diff -21.44 (baseline sign -1)) | PASS (diff -26.34 (baseline sign -1)) | PASS (diff -35.22 (baseline sign -1)) |
| 1.0 | PASS (diff -14.73 (baseline sign -1)) | PASS (diff -26.18 (baseline sign -1)) | PASS (diff -25.08 (baseline sign -1)) | PASS (diff -24.00 (baseline sign -1)) |
| 1.2 | PASS (diff -21.67 (baseline sign -1)) | PASS (diff -19.43 (baseline sign -1)) | PASS (diff -32.12 (baseline sign -1)) | PASS (diff -38.30 (baseline sign -1)) |

## C7d  score 5 vs >= 6, ref period

Baseline (control): PASS, diff +24.42 (baseline sign +1)

Classification: **SENSITIVE** (pass 14, fail 2, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (diff +14.63 (baseline sign +1)) | PASS (diff +4.27 (baseline sign +1)) | FAIL (diff -1.19 (baseline sign +1)) | FAIL (diff -0.35 (baseline sign +1)) |
| 0.8 | PASS (diff +14.71 (baseline sign +1)) | PASS (diff +24.39 (baseline sign +1)) | PASS (diff +22.22 (baseline sign +1)) | PASS (diff +2.33 (baseline sign +1)) |
| 1.0 | PASS (diff +5.35 (baseline sign +1)) | PASS (diff +18.69 (baseline sign +1)) | PASS (diff +24.42 (baseline sign +1)) | PASS (diff +27.15 (baseline sign +1)) |
| 1.2 | PASS (diff +1.08 (baseline sign +1)) | PASS (diff +13.43 (baseline sign +1)) | PASS (diff +23.79 (baseline sign +1)) | PASS (diff +34.25 (baseline sign +1)) |

## C7e  gamma TRUE vs not TRUE, dev period

Baseline (control): PASS, diff -19.65 (baseline sign -1)

Classification: **SENSITIVE** (pass 12, fail 4, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (diff -15.32 (baseline sign -1)) | PASS (diff -11.46 (baseline sign -1)) | FAIL (diff +4.69 (baseline sign -1)) | FAIL (diff +4.82 (baseline sign -1)) |
| 0.8 | PASS (diff -2.97 (baseline sign -1)) | PASS (diff -16.14 (baseline sign -1)) | PASS (diff -22.37 (baseline sign -1)) | PASS (diff -14.62 (baseline sign -1)) |
| 1.0 | PASS (diff -3.63 (baseline sign -1)) | PASS (diff -10.13 (baseline sign -1)) | PASS (diff -19.65 (baseline sign -1)) | PASS (diff -31.13 (baseline sign -1)) |
| 1.2 | FAIL (diff +35.85 (baseline sign -1)) | FAIL (diff +0.02 (baseline sign -1)) | PASS (diff -12.26 (baseline sign -1)) | PASS (diff -23.45 (baseline sign -1)) |

## C7f  gamma TRUE vs not TRUE, ref period

Baseline (control): PASS, diff -24.57 (baseline sign -1)

Classification: **SENSITIVE** (pass 15, fail 1, not testable 0)

| a \ b | 0.6 | 0.8 | 1.0 | 1.2 |
|---|---|---|---|---|
| 0.6 | PASS (diff -13.75 (baseline sign -1)) | PASS (diff -11.28 (baseline sign -1)) | PASS (diff -0.46 (baseline sign -1)) | FAIL (diff +13.09 (baseline sign -1)) |
| 0.8 | PASS (diff -6.36 (baseline sign -1)) | PASS (diff -23.75 (baseline sign -1)) | PASS (diff -30.64 (baseline sign -1)) | PASS (diff -9.99 (baseline sign -1)) |
| 1.0 | PASS (diff -9.28 (baseline sign -1)) | PASS (diff -8.04 (baseline sign -1)) | PASS (diff -24.57 (baseline sign -1)) | PASS (diff -38.89 (baseline sign -1)) |
| 1.2 | PASS (diff -1.30 (baseline sign -1)) | PASS (diff -5.77 (baseline sign -1)) | PASS (diff -10.18 (baseline sign -1)) | PASS (diff -35.78 (baseline sign -1)) |

