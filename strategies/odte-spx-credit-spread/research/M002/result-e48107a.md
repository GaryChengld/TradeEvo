# M002 independent feature effectiveness

## Inputs

| Run | Run ID | File | Dev trace rows |
|---|---|---|---|
| control | 20261202-184054-98cce0f1 | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json | 6650 |

Raw files: C:/Workspaces/sharedData/ODTE-SPX/rawdata; mode: full; development dates only (..2026-08-31); signal at T, outcomes from T + 5

## Checks

| Check | Result | Detail |
|---|---|---|
| locked cells identical in the preview and the scoring | PASS | 168 locked cells; the dates each scoring cell used equal the dates re-locked from entry-time values |
| observability predicate agrees with the outcome functions | PASS | every locked day had its outcome |
| raw files read | PASS | 95 dates read, none after 2026-08-31 |

Checks: PASS

## Base sample per time (SPX and VIX VALID, SPX = the T - 5 bar's close, T bar valid)

| Time | Days by status |
|---|---|
| 10:30 | {'base sample': 91, 'spx or vix not VALID': 4} |
| 11:00 | {'base sample': 91, 'spx or vix not VALID': 4} |
| 12:00 | {'base sample': 91, 'spx or vix not VALID': 4} |
| 13:00 | {'base sample': 92, 'spx or vix not VALID': 3} |

| Time | base days with tick | base days with tickMean30 |
|---|---|---|
| 10:30 | 91 | 89 |
| 11:00 | 91 | 91 |
| 12:00 | 91 | 91 |
| 13:00 | 92 | 91 |

## Locked cells (common dates; locked = at least 60 and defined from feature and control values)

| Question | Feature | locked cells | common dates per cell (* = not locked) | other lock reasons |
|---|---|---|---|---|
| direction | vwap_dev | 8 | 91 91 91 91 91 91 92 92 | - |
| direction | spx_chg30_em | 8 | 91 91 91 91 91 91 92 92 | - |
| direction | spx_from_open | 8 | 91 91 91 91 91 91 92 92 | - |
| direction | spx_range_pos | 0 | 91* 91* 91* 91* 91* 91* 92* 92* | |rho| with vwap_dev >= 0.95 |
| direction | vix_from_open_neg | 8 | 91 91 91 91 91 91 92 92 | - |
| direction | vix_chg15_neg | 8 | 91 91 90 90 91 91 91 91 | - |
| direction | vix_chg30_neg | 8 | 90 90 90 90 90 90 92 92 | - |
| direction | add | 8 | 91 91 90 90 91 91 92 92 | - |
| direction | add_chg15 | 8 | 91 91 89 89 91 91 91 91 | - |
| direction | add_chg30 | 8 | 89 89 90 90 90 90 92 92 | - |
| direction | tick | 8 | 91 91 91 91 91 91 92 92 | - |
| direction | tick_mean30 | 8 | 89 89 91 91 91 91 91 91 | - |
| direction | wall_skew | 8 | 83 83 83 83 83 83 84 84 | - |
| risk | abs_spx_chg30_em | 8 | 91 90 91 90 91 90 91 91 | - |
| risk | trend_eff | 8 | 91 90 91 90 91 90 91 91 | - |
| risk | opening_range_em | 8 | 91 90 91 90 91 90 91 91 | - |
| risk | abs_vwap_dev | 8 | 91 90 91 90 91 90 91 91 | - |
| risk | vix | 8 | 91 90 91 90 91 90 91 91 | - |
| risk | abs_vix_chg30 | 8 | 90 89 90 89 90 89 91 91 | - |
| risk | abs_add | 8 | 91 90 90 89 91 90 91 91 | - |
| risk | abs_tick_mean30 | 8 | 89 88 91 90 91 90 90 90 | - |
| risk | nearest_wall | 8 | 83 82 83 82 83 82 83 83 | - |

Cells in order: 10:30/60, 10:30/exitBy, 11:00/60, 11:00/exitBy, 12:00/60, 12:00/exitBy, 13:00/60, 13:00/exitBy.

## Redundancy (|rho| >= 0.7 in at least 3 of 4 times; entry-time values)

| Question | Feature A | Feature B | times |
|---|---|---|---|
| direction | vwap_dev | spx_from_open | 4 |
| direction | vwap_dev | spx_range_pos | 4 |
| direction | spx_from_open | spx_range_pos | 4 |
| risk | abs_spx_chg30_em | trend_eff | 4 |

## Direction (R = signed move from T + 5, EM and percent scales; partial over the continuous VWAP deviation)

| Feature | cells | rho EM [90% CI] | same sign | partial EM | rho % | partial % | discarded | undefined cells | Result | Detail |
|---|---|---|---|---|---|---|---|---|---|---|
| vwap_dev (benchmark) | 8 | 0.036 [-0.056, 0.132] | 5 | - | 0.032 | - | 0 | - | NONE | same sign in 5 locked cells |
| spx_chg30_em | 8 | 0.038 [-0.041, 0.111] | 6 | -0.009 | 0.034 | -0.010 | 0 | - | WEAK | same sign in 6 locked cells, below the strength |
| spx_from_open | 8 | 0.063 [-0.050, 0.180] | 7 | 0.065 | 0.056 | 0.059 | 0 | - | WEAK | same sign in 7 locked cells, below the strength |
| spx_range_pos | 0 | - [-, -] | 0 | - | - | - | 0 | - | INSUFFICIENT | locked cells 0, undefined 0, discarded resamples 0 of 2000 |
| vix_from_open_neg | 8 | -0.025 [-0.136, 0.086] | 4 | -0.038 | -0.032 | -0.044 | 0 | - | NONE | same sign in 4 locked cells |
| vix_chg15_neg | 8 | 0.008 [-0.059, 0.074] | 4 | -0.008 | 0.004 | -0.011 | 0 | - | NONE | same sign in 4 locked cells |
| vix_chg30_neg | 8 | -0.002 [-0.068, 0.070] | 4 | -0.022 | -0.006 | -0.024 | 0 | - | NONE | same sign in 4 locked cells |
| add | 8 | 0.000 [-0.115, 0.117] | 5 | -0.014 | -0.003 | -0.016 | 0 | - | NONE | same sign in 5 locked cells |
| add_chg15 | 8 | 0.089 [0.017, 0.155] | 6 | 0.076 | 0.089 | 0.078 | 0 | - | WEAK | same sign in 6 locked cells, below the strength |
| add_chg30 | 8 | 0.053 [-0.025, 0.128] | 5 | 0.041 | 0.050 | 0.039 | 0 | - | NONE | same sign in 5 locked cells |
| tick | 8 | 0.044 [-0.036, 0.119] | 5 | 0.031 | 0.047 | 0.036 | 0 | - | NONE | same sign in 5 locked cells |
| tick_mean30 | 8 | 0.094 [0.006, 0.177] | 6 | 0.092 | 0.094 | 0.095 | 0 | - | WEAK | same sign in 6 locked cells, below the strength |
| wall_skew | 8 | -0.029 [-0.147, 0.090] | 6 | -0.018 | -0.033 | -0.023 | 0 | - | WEAK | same sign in 6 locked cells, below the strength |

Per-cell rho (EM), cells in order 10:30/60, 10:30/exitBy, 11:00/60, 11:00/exitBy, 12:00/60, 12:00/exitBy, 13:00/60, 13:00/exitBy:

| Feature | rho per locked cell (n) |
|---|---|
| vwap_dev | 10:30/60:0.16(91) 10:30/exitBy:0.12(91) 11:00/60:0.10(91) 11:00/exitBy:0.08(91) 12:00/60:0.04(91) 12:00/exitBy:-0.01(91) 13:00/60:-0.18(92) 13:00/exitBy:-0.01(92) |
| spx_chg30_em | 10:30/60:0.18(91) 10:30/exitBy:-0.03(91) 11:00/60:0.01(91) 11:00/exitBy:0.03(91) 12:00/60:0.13(91) 12:00/exitBy:0.02(91) 13:00/60:-0.06(92) 13:00/exitBy:0.02(92) |
| spx_from_open | 10:30/60:0.18(91) 10:30/exitBy:0.14(91) 11:00/60:0.15(91) 11:00/exitBy:0.11(91) 12:00/60:0.04(91) 12:00/exitBy:0.05(91) 13:00/60:-0.20(92) 13:00/exitBy:0.03(92) |
| spx_range_pos |  |
| vix_from_open_neg | 10:30/60:0.02(91) 10:30/exitBy:-0.02(91) 11:00/60:0.01(91) 11:00/exitBy:0.01(91) 12:00/60:0.06(91) 12:00/exitBy:-0.02(91) 13:00/60:-0.18(92) 13:00/exitBy:-0.09(92) |
| vix_chg15_neg | 10:30/60:0.15(91) 10:30/exitBy:-0.06(91) 11:00/60:-0.10(90) 11:00/exitBy:-0.05(90) 12:00/60:0.10(91) 12:00/exitBy:0.06(91) 13:00/60:0.02(91) 13:00/exitBy:-0.04(91) |
| vix_chg30_neg | 10:30/60:0.10(90) 10:30/exitBy:0.09(90) 11:00/60:-0.06(90) 11:00/exitBy:0.00(90) 12:00/60:-0.01(90) 12:00/exitBy:-0.05(90) 13:00/60:0.03(92) 13:00/exitBy:-0.13(92) |
| add | 10:30/60:0.14(91) 10:30/exitBy:0.01(91) 11:00/60:0.05(90) 11:00/exitBy:-0.00(90) 12:00/60:-0.16(91) 12:00/exitBy:0.00(91) 13:00/60:-0.16(92) 13:00/exitBy:0.12(92) |
| add_chg15 | 10:30/60:0.08(91) 10:30/exitBy:0.16(91) 11:00/60:-0.00(89) 11:00/exitBy:-0.03(89) 12:00/60:0.25(91) 12:00/exitBy:0.06(91) 13:00/60:0.05(91) 13:00/exitBy:0.14(91) |
| add_chg30 | 10:30/60:-0.01(89) 10:30/exitBy:0.18(89) 11:00/60:-0.05(90) 11:00/exitBy:0.05(90) 12:00/60:0.28(90) 12:00/exitBy:0.05(90) 13:00/60:-0.11(92) 13:00/exitBy:0.04(92) |
| tick | 10:30/60:0.17(91) 10:30/exitBy:0.16(91) 11:00/60:-0.10(91) 11:00/exitBy:0.07(91) 12:00/60:0.12(91) 12:00/exitBy:0.01(91) 13:00/60:-0.05(92) 13:00/exitBy:-0.02(92) |
| tick_mean30 | 10:30/60:0.22(89) 10:30/exitBy:0.18(89) 11:00/60:0.08(91) 11:00/exitBy:0.12(91) 12:00/60:0.13(91) 12:00/exitBy:-0.01(91) 13:00/60:-0.04(91) 13:00/exitBy:0.08(91) |
| wall_skew | 10:30/60:-0.04(83) 10:30/exitBy:-0.03(83) 11:00/60:0.00(83) 11:00/exitBy:-0.06(83) 12:00/60:0.24(83) 12:00/exitBy:-0.02(83) 13:00/60:-0.03(84) 13:00/exitBy:-0.29(84) |

Hit rate per locked cell: share of days where sign(feature) = sign(R) (zeros left out):

| Feature | hit rate per locked cell |
|---|---|
| vwap_dev | 10:30/60:0.54 10:30/exitBy:0.48 11:00/60:0.49 11:00/exitBy:0.52 12:00/60:0.51 12:00/exitBy:0.44 13:00/60:0.41 13:00/exitBy:0.52 |
| spx_chg30_em | 10:30/60:0.57 10:30/exitBy:0.45 11:00/60:0.56 11:00/exitBy:0.56 12:00/60:0.57 12:00/exitBy:0.46 13:00/60:0.43 13:00/exitBy:0.52 |
| spx_from_open | 10:30/60:0.63 10:30/exitBy:0.51 11:00/60:0.56 11:00/exitBy:0.49 12:00/60:0.53 12:00/exitBy:0.51 13:00/60:0.41 13:00/exitBy:0.52 |
| spx_range_pos | - |
| vix_from_open_neg | 10:30/60:0.52 10:30/exitBy:0.51 11:00/60:0.58 11:00/exitBy:0.44 12:00/60:0.49 12:00/exitBy:0.49 13:00/60:0.42 13:00/exitBy:0.51 |
| vix_chg15_neg | 10:30/60:0.58 10:30/exitBy:0.49 11:00/60:0.43 11:00/exitBy:0.49 12:00/60:0.51 12:00/exitBy:0.45 13:00/60:0.52 13:00/exitBy:0.47 |
| vix_chg30_neg | 10:30/60:0.57 10:30/exitBy:0.55 11:00/60:0.45 11:00/exitBy:0.52 12:00/60:0.47 12:00/exitBy:0.48 13:00/60:0.52 13:00/exitBy:0.51 |
| add | 10:30/60:0.56 10:30/exitBy:0.53 11:00/60:0.56 11:00/exitBy:0.50 12:00/60:0.42 12:00/exitBy:0.48 13:00/60:0.43 13:00/exitBy:0.57 |
| add_chg15 | 10:30/60:0.51 10:30/exitBy:0.57 11:00/60:0.53 11:00/exitBy:0.51 12:00/60:0.60 12:00/exitBy:0.54 13:00/60:0.47 13:00/exitBy:0.56 |
| add_chg30 | 10:30/60:0.56 10:30/exitBy:0.58 11:00/60:0.52 11:00/exitBy:0.55 12:00/60:0.63 12:00/exitBy:0.50 13:00/60:0.42 13:00/exitBy:0.49 |
| tick | 10:30/60:0.52 10:30/exitBy:0.53 11:00/60:0.40 11:00/exitBy:0.59 12:00/60:0.57 12:00/exitBy:0.48 13:00/60:0.48 13:00/exitBy:0.50 |
| tick_mean30 | 10:30/60:0.57 10:30/exitBy:0.56 11:00/60:0.54 11:00/exitBy:0.56 12:00/60:0.55 12:00/exitBy:0.48 13:00/60:0.44 13:00/exitBy:0.59 |
| wall_skew | 10:30/60:0.43 10:30/exitBy:0.48 11:00/60:0.47 11:00/exitBy:0.52 12:00/60:0.55 12:00/exitBy:0.47 13:00/60:0.48 13:00/exitBy:0.39 |

## Adverse move (X = two-sided max excursion from T + 5; partial over realized/implied (EM) and realized vol (percent))

| Feature | cells | rho EM [90% CI] | same sign | partial EM | rho % | partial % | discarded | undefined cells | Result | Detail |
|---|---|---|---|---|---|---|---|---|---|---|
| abs_spx_chg30_em | 8 | 0.200 [0.119, 0.277] | 8 | 0.096 | 0.213 | 0.084 | 0 | - | CANDIDATE | S, P and E hold |
| trend_eff | 8 | 0.015 [-0.058, 0.085] | 4 | 0.058 | 0.018 | 0.069 | 0 | - | NONE | same sign in 4 locked cells |
| opening_range_em | 8 | 0.347 [0.229, 0.459] | 8 | 0.272 | 0.378 | 0.281 | 0 | - | CANDIDATE | S, P and E hold |
| abs_vwap_dev | 8 | 0.121 [0.019, 0.225] | 7 | 0.069 | 0.136 | 0.068 | 0 | - | CANDIDATE | S, P and E hold |
| vix | 8 | 0.224 [0.105, 0.340] | 8 | 0.178 | 0.387 | 0.287 | 0 | - | CANDIDATE | S, P and E hold |
| abs_vix_chg30 | 8 | 0.200 [0.109, 0.285] | 8 | 0.100 | 0.248 | 0.110 | 0 | - | CANDIDATE | S, P and E hold |
| abs_add | 8 | 0.121 [0.028, 0.209] | 8 | 0.090 | 0.130 | 0.094 | 0 | - | CANDIDATE | S, P and E hold |
| abs_tick_mean30 | 8 | 0.006 [-0.088, 0.100] | 4 | -0.040 | 0.046 | -0.020 | 0 | - | NONE | same sign in 4 locked cells |
| nearest_wall | 8 | -0.003 [-0.119, 0.112] | 4 | -0.067 | -0.004 | -0.078 | 0 | - | NONE | same sign in 4 locked cells |

Per-cell rho (EM), cells in order 10:30/60, 10:30/exitBy, 11:00/60, 11:00/exitBy, 12:00/60, 12:00/exitBy, 13:00/60, 13:00/exitBy:

| Feature | rho per locked cell (n) |
|---|---|
| abs_spx_chg30_em | 10:30/60:0.21(91) 10:30/exitBy:0.17(90) 11:00/60:0.31(91) 11:00/exitBy:0.18(90) 12:00/60:0.23(91) 12:00/exitBy:0.04(90) 13:00/60:0.19(91) 13:00/exitBy:0.26(91) |
| trend_eff | 10:30/60:-0.03(91) 10:30/exitBy:-0.03(90) 11:00/60:0.12(91) 11:00/exitBy:0.04(90) 12:00/60:-0.04(91) 12:00/exitBy:-0.19(90) 13:00/60:0.12(91) 13:00/exitBy:0.11(91) |
| opening_range_em | 10:30/60:0.28(91) 10:30/exitBy:0.31(90) 11:00/60:0.33(91) 11:00/exitBy:0.35(90) 12:00/60:0.39(91) 12:00/exitBy:0.43(90) 13:00/60:0.21(91) 13:00/exitBy:0.47(91) |
| abs_vwap_dev | 10:30/60:0.12(91) 10:30/exitBy:0.10(90) 11:00/60:0.21(91) 11:00/exitBy:0.23(90) 12:00/60:0.19(91) 12:00/exitBy:-0.02(90) 13:00/60:0.02(91) 13:00/exitBy:0.11(91) |
| vix | 10:30/60:0.16(91) 10:30/exitBy:0.19(90) 11:00/60:0.24(91) 11:00/exitBy:0.19(90) 12:00/60:0.21(91) 12:00/exitBy:0.18(90) 13:00/60:0.26(91) 13:00/exitBy:0.36(91) |
| abs_vix_chg30 | 10:30/60:0.15(90) 10:30/exitBy:0.21(89) 11:00/60:0.29(90) 11:00/exitBy:0.35(89) 12:00/60:0.16(90) 12:00/exitBy:0.10(89) 13:00/60:0.06(91) 13:00/exitBy:0.27(91) |
| abs_add | 10:30/60:0.12(91) 10:30/exitBy:0.12(90) 11:00/60:0.13(90) 11:00/exitBy:0.06(89) 12:00/60:0.21(91) 12:00/exitBy:0.12(90) 13:00/60:0.14(91) 13:00/exitBy:0.07(91) |
| abs_tick_mean30 | 10:30/60:0.06(89) 10:30/exitBy:-0.11(88) 11:00/60:-0.04(91) 11:00/exitBy:-0.06(90) 12:00/60:0.06(91) 12:00/exitBy:-0.03(90) 13:00/60:0.11(90) 13:00/exitBy:0.06(90) |
| nearest_wall | 10:30/60:-0.09(83) 10:30/exitBy:-0.08(82) 11:00/60:-0.14(83) 11:00/exitBy:-0.10(82) 12:00/60:0.19(83) 12:00/exitBy:0.08(82) 13:00/60:0.03(83) 13:00/exitBy:0.08(83) |

Terciles per locked cell: median X in the bottom and top feature terciles (EM bottom/top; percent bottom/top):

| Feature | per locked cell |
|---|---|
| abs_spx_chg30_em | 10:30/60:0.57/0.77;0.243/0.319 10:30/exitBy:0.47/0.48;0.440/0.470 11:00/60:0.49/0.68;0.197/0.277 11:00/exitBy:0.44/0.50;0.386/0.479 12:00/60:0.38/0.48;0.164/0.213 12:00/exitBy:0.40/0.41;0.322/0.328 13:00/60:0.38/0.44;0.154/0.192 13:00/exitBy:0.34/0.55;0.256/0.377 |
| trend_eff | 10:30/60:0.58/0.64;0.249/0.275 10:30/exitBy:0.48/0.45;0.487/0.414 11:00/60:0.49/0.58;0.191/0.257 11:00/exitBy:0.44/0.42;0.369/0.417 12:00/60:0.48/0.42;0.197/0.173 12:00/exitBy:0.42/0.39;0.352/0.318 13:00/60:0.39/0.38;0.166/0.165 13:00/exitBy:0.37/0.45;0.262/0.305 |
| opening_range_em | 10:30/60:0.54/0.70;0.228/0.314 10:30/exitBy:0.45/0.60;0.416/0.600 11:00/60:0.49/0.65;0.199/0.264 11:00/exitBy:0.33/0.59;0.307/0.527 12:00/60:0.34/0.54;0.137/0.252 12:00/exitBy:0.33/0.60;0.267/0.538 13:00/60:0.36/0.40;0.144/0.175 13:00/exitBy:0.28/0.51;0.183/0.356 |
| abs_vwap_dev | 10:30/60:0.57/0.70;0.235/0.307 10:30/exitBy:0.48/0.56;0.440/0.524 11:00/60:0.51/0.58;0.212/0.262 11:00/exitBy:0.36/0.51;0.345/0.456 12:00/60:0.46/0.51;0.190/0.222 12:00/exitBy:0.43/0.41;0.352/0.321 13:00/60:0.38/0.42;0.154/0.190 13:00/exitBy:0.32/0.40;0.226/0.298 |
| vix | 10:30/60:0.52/0.70;0.205/0.323 10:30/exitBy:0.46/0.56;0.399/0.582 11:00/60:0.45/0.62;0.176/0.301 11:00/exitBy:0.35/0.50;0.295/0.519 12:00/60:0.36/0.51;0.136/0.250 12:00/exitBy:0.40/0.50;0.285/0.446 13:00/60:0.32/0.42;0.124/0.195 13:00/exitBy:0.29/0.47;0.180/0.354 |
| abs_vix_chg30 | 10:30/60:0.56/0.67;0.233/0.302 10:30/exitBy:0.43/0.50;0.411/0.504 11:00/60:0.49/0.61;0.191/0.263 11:00/exitBy:0.31/0.57;0.290/0.532 12:00/60:0.42/0.50;0.161/0.220 12:00/exitBy:0.39/0.40;0.307/0.348 13:00/60:0.36/0.37;0.147/0.174 13:00/exitBy:0.30/0.55;0.196/0.395 |
| abs_add | 10:30/60:0.68/0.69;0.300/0.297 10:30/exitBy:0.45/0.47;0.434/0.470 11:00/60:0.55/0.59;0.224/0.262 11:00/exitBy:0.45/0.46;0.420/0.412 12:00/60:0.42/0.51;0.171/0.218 12:00/exitBy:0.40/0.42;0.315/0.322 13:00/60:0.33/0.39;0.136/0.188 13:00/exitBy:0.38/0.39;0.267/0.268 |
| abs_tick_mean30 | 10:30/60:0.59/0.59;0.239/0.276 10:30/exitBy:0.45/0.45;0.461/0.429 11:00/60:0.54/0.56;0.236/0.240 11:00/exitBy:0.49/0.40;0.432/0.364 12:00/60:0.41/0.46;0.169/0.211 12:00/exitBy:0.41/0.36;0.317/0.301 13:00/60:0.34/0.38;0.147/0.167 13:00/exitBy:0.39/0.37;0.281/0.278 |
| nearest_wall | 10:30/60:0.61/0.53;0.243/0.212 10:30/exitBy:0.47/0.49;0.481/0.481 11:00/60:0.65/0.52;0.263/0.205 11:00/exitBy:0.47/0.43;0.431/0.366 12:00/60:0.40/0.51;0.166/0.224 12:00/exitBy:0.42/0.40;0.318/0.310 13:00/60:0.39/0.38;0.159/0.146 13:00/exitBy:0.31/0.39;0.212/0.265 |

## Ranking (CANDIDATE, then WEAK; by |rho EM| within each)

| Question | Feature | Result | rho EM |
|---|---|---|---|
| direction | tick_mean30 | WEAK | 0.094 |
| direction | add_chg15 | WEAK | 0.089 |
| direction | spx_from_open | WEAK | 0.063 |
| direction | spx_chg30_em | WEAK | 0.038 |
| direction | wall_skew | WEAK | -0.029 |
| risk | opening_range_em | CANDIDATE | 0.347 |
| risk | vix | CANDIDATE | 0.224 |
| risk | abs_spx_chg30_em | CANDIDATE | 0.200 |
| risk | abs_vix_chg30 | CANDIDATE | 0.200 |
| risk | abs_vwap_dev | CANDIDATE | 0.121 |
| risk | abs_add | CANDIDATE | 0.121 |

## Gamma regime (descriptive): median X (EM) by regime

| Cell | positive (n, median) | other (n, median) |
|---|---|---|
| 10:30/60 | 60, 0.535 | 23, 0.753 |
| 10:30/exitBy | 59, 0.463 | 23, 0.604 |
| 11:00/60 | 60, 0.510 | 23, 0.703 |
| 11:00/exitBy | 59, 0.425 | 23, 0.516 |
| 12:00/60 | 60, 0.446 | 23, 0.525 |
| 12:00/exitBy | 59, 0.391 | 23, 0.578 |
| 13:00/60 | 60, 0.361 | 23, 0.387 |
| 13:00/exitBy | 60, 0.337 | 23, 0.460 |


