# D010 result

Output of `python scripts/d010-realized-volatility.py` from clean commit `8a9da0c` (2026-12-01), run with
`PYTHONIOENCODING=utf-8`, default 2,000 bootstrap draws, exit code 0. The output appears below the line, unedited.
`git status --porcelain` was empty before and after the run. No backtest was run. Inputs:

- version 3 official run `20261201-032900-a25a579d` in `C:\Workspaces\sharedData\ODTE-SPX\backtest-results`
- raw candles in `C:\Workspaces\sharedData\ODTE-SPX\rawdata`, 2026-04-01 to 2026-11-24 only (the script's read
  guard confirms that no later date was read)

---

# D010 realized volatility and later adverse moves

## Inputs

| Run | Run ID | File | Trades | Trace rows |
|---|---|---|---|---|
| control | 20261201-032900-a25a579d | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json | 111 | 10220 |

Raw candles: C:/Workspaces/sharedData/ODTE-SPX/rawdata; bootstrap draws: 2000

## Checks

| Check | Result | Detail |
|---|---|---|
| data range | PASS | last data date 2026-11-24 <= 2026-11-24 |
| parity trades (20261201-032900-a25a579d) | PASS | 111 trades, the port reproduces the horizon fields |
| parity realized volatility (20261201-032900-a25a579d) | PASS | 9719 trace rows, the port reproduces realizedVol30m and realizedVsImplied30m |
| replay without condition = version 3 entries | PASS | 111 entries reproduced |
| replay outcomes available | PASS | 111 originals and their replacements |
| candle files read | PASS | 143 dates read, none after 2026-11-24 |

Checks: PASS

## Method notes

- Units. S2 is the main sample: at 10:30, 11:00, 12:00 and 13:00 on every date, each side's candidate of the control trace row (with P1 and both candidates) is a hypothetical spread. Hypothetical spreads are price paths only: no price, credit or profit is used, and they are not trades the strategy wanted.
- Complete units only for O1 and O2 (horizonComplete: every expected 5-minute bar valid); the MAE and the point distance of O2 use the same units. The fixed-horizon outcomes (-d30, -d60, -d120, -close) use their own nulls and all units. Incomplete units are counted by slot, side, period and tercile.
- All outcomes are signed so that positive = worse: -minimum distance, MAE, -distance. A positive rho with P1 is the hypothesis.
- Per cell, Spearman rho (average ranks) is undefined with fewer than 10 units or a constant variable. R-bar is the equal-weight mean of the defined cells of the 8 (slot, side) cells.
- Terciles: cut points per clock time from the development P1 values (statistics.quantiles, n=3, inclusive); bottom = P1 <= lower cut, top = P1 > upper cut; applied unchanged to the reference. An empty tercile (no complete unit in a band, pooled over slots and sides) is read as empty, not as a zero rate.
- Robustness S3 of the classification (not the P3 sample): a side mean is undefined, and fails, if any of its 4 slot cells is undefined; an undefined slot counts as not positive (at most one of the 4 slots may fail); an undefined VIX-half R-bar fails.
- Bootstrap: the dates are resampled with replacement (a drawn date brings all its slots and sides), seed 20261201, 2000 draws; the 5th percentile is taken over the defined draws, statistics.quantiles(n=20, inclusive)[0]; draws whose R-bar is undefined are counted and reported as undefined draws.
- Only S2 with P1, O2 and the breach rate are classified. P2, P3, MAE, the fixed horizons, the VIX comparison and analysis D are described. P3 is descriptive only: it is never part of the classification or the replay condition.
- A tercile cut is unavailable when fewer than 2 values exist (statistics.quantiles needs 2); a time with an unavailable cut is not evaluable (fail-open).
- P3 (9:30-9:55 at the 10:00 step) never coincides with the engine's 30-minute window, so P3 has no separate parity check; it uses the same rv_ratio code that passes parity at 30 minutes on every trace row with realizedVsImplied30m.
- Bottom-zero rule: with 0 breaches in the bottom tercile, the breach ratio counts as met only when the top tercile has at least 5 breaches.
- Replay (analysis D, descriptive): a blocked entry has P1 > c(t), the development upper-tercile cut of that clock time. Fail-open policy: a missing P1 or an unavailable cut (10:00) is not evaluable and does not block, for originals and replacements alike. A replacement is the first later eligible row (e003 eligible_entry, nothing ablated) that is not blocked; fail-open replacements are counted separately and a blocked day without such a row is removed. Every replacement is hypothetical; originals and replacements take their outcomes from the ports with that row's spx, vix and candidate.

## Predictor coverage and exclusions

Exclusions (rows):

| Sample | Reason | Slot | Period | rows |
|---|---|---|---|---|
| S2 | no P1 | 10:30 | Development | 4 |
| S2 | no P1 | 11:00 | Development | 4 |
| S2 | no P1 | 12:00 | Development | 4 |
| S2 | no P1 | 13:00 | Development | 3 |
| S3 | candidate missing | 10:00 | Development | 5 |
| S1 | no P1 | 10:00 | Development | 31 |
| S1 | no P1 | 10:00 | Reference | 28 |
| S1 | no P1 | 10:05 | Development | 3 |
| S1 | no P1 | 10:05 | Reference | 3 |

S2 hypothetical spreads by slot, side, period and P1 tercile (units / incomplete units per tercile, terciles from the development cuts):

### Development

| Slot | Side | units | complete | incomplete | median P1 | bottom (units/incomplete) | middle | top |
|---|---|---|---|---|---|---|---|---|
| 10:30 | CALL | 91 | 90 | 1 | 0.536 | 31/1 | 30/0 | 30/0 |
| 10:30 | PUT | 91 | 90 | 1 | 0.536 | 31/1 | 30/0 | 30/0 |
| 11:00 | CALL | 91 | 90 | 1 | 0.544 | 31/1 | 30/0 | 30/0 |
| 11:00 | PUT | 91 | 90 | 1 | 0.544 | 31/1 | 30/0 | 30/0 |
| 12:00 | CALL | 91 | 90 | 1 | 0.417 | 31/1 | 30/0 | 30/0 |
| 12:00 | PUT | 91 | 90 | 1 | 0.417 | 31/1 | 30/0 | 30/0 |
| 13:00 | CALL | 92 | 91 | 1 | 0.339 | 31/0 | 30/1 | 31/0 |
| 13:00 | PUT | 92 | 91 | 1 | 0.339 | 31/0 | 30/1 | 31/0 |

### Reference

| Slot | Side | units | complete | incomplete | median P1 | bottom (units/incomplete) | middle | top |
|---|---|---|---|---|---|---|---|---|
| 10:30 | CALL | 51 | 51 | 0 | 0.517 | 16/0 | 18/0 | 17/0 |
| 10:30 | PUT | 51 | 51 | 0 | 0.517 | 16/0 | 18/0 | 17/0 |
| 11:00 | CALL | 51 | 51 | 0 | 0.487 | 17/0 | 20/0 | 14/0 |
| 11:00 | PUT | 51 | 51 | 0 | 0.487 | 17/0 | 20/0 | 14/0 |
| 12:00 | CALL | 51 | 51 | 0 | 0.382 | 21/0 | 14/0 | 16/0 |
| 12:00 | PUT | 51 | 51 | 0 | 0.382 | 21/0 | 14/0 | 16/0 |
| 13:00 | CALL | 51 | 51 | 0 | 0.401 | 9/0 | 16/0 | 26/0 |
| 13:00 | PUT | 51 | 51 | 0 | 0.401 | 9/0 | 16/0 | 26/0 |

## S1 version 3 trades (described)

Version 3 trades that carry P1, pooled over entry times (not within slot): this re-computes A005's calculation and is not new evidence. rho is Spearman, undefined below 10 units.

### Development: 35 trades with P1

| Outcome | n | rho(P1, outcome) | rho(P2, outcome) |
|---|---|---|---|
| O2 EM | 35 | 0.371 | 0.390 |
| O2 points | 35 | 0.301 | 0.310 |
| MAE EM | 35 | 0.404 | 0.455 |
| -d30 | 35 | 0.080 | 0.086 |
| -d60 | 35 | 0.094 | 0.065 |
| -d120 | 33 | 0.059 | 0.053 |
| -close | 35 | -0.112 | -0.102 |

### Reference: 11 trades with P1

| Outcome | n | rho(P1, outcome) | rho(P2, outcome) |
|---|---|---|---|
| O2 EM | 11 | -0.082 | -0.164 |
| O2 points | 11 | -0.382 | -0.509 |
| MAE EM | 11 | 0.073 | 0.128 |
| -d30 | 11 | -0.100 | -0.245 |
| -d60 | 11 | -0.291 | -0.273 |
| -d120 | 11 | -0.027 | -0.018 |
| -close | 11 | -0.073 | -0.055 |

## A. Association within time (S2, hypothetical spreads)

Per-cell rho between P1 and each outcome (positive = worse), R-bar over the defined cells and the date bootstrap 5th percentile of R-bar. The two periods are never combined. O2 points is the point-distance robustness; -d30, -d60, -d120 and -close are the swing-against-drift outcomes (analysis C).

### Development: Per-cell rho, R-bar and bootstrap 5th percentile (730 hypothetical units, 722 complete)

| Outcome | 10:30 C | 10:30 P | 11:00 C | 11:00 P | 12:00 C | 12:00 P | 13:00 C | 13:00 P | R-bar | cells defined | bootstrap 5th percentile | undefined draws |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| O2 EM | 0.130 | 0.232 | -0.219 | 0.323 | 0.012 | 0.257 | 0.115 | 0.174 | 0.128 | 8/8 | 0.087 | 0 |
| O2 points | 0.118 | 0.181 | -0.238 | 0.293 | -0.009 | 0.221 | 0.076 | 0.142 | 0.098 | 8/8 | 0.052 | 0 |
| MAE EM | 0.122 | 0.250 | -0.199 | 0.409 | 0.030 | 0.297 | 0.136 | 0.191 | 0.154 | 8/8 | 0.111 | 0 |
| -d30 | -0.004 | -0.009 | -0.210 | 0.165 | -0.167 | 0.070 | 0.039 | -0.080 | -0.024 | 8/8 | -0.060 | 0 |
| -d60 | -0.042 | -0.001 | -0.341 | 0.273 | -0.149 | 0.046 | 0.062 | -0.099 | -0.031 | 8/8 | -0.063 | 0 |
| -d120 | -0.170 | 0.115 | -0.298 | 0.223 | -0.025 | -0.024 | -0.015 | 0.023 | -0.022 | 8/8 | -0.043 | 0 |
| -close | -0.082 | 0.061 | -0.230 | 0.172 | -0.104 | 0.078 | 0.004 | -0.001 | -0.013 | 8/8 | -0.028 | 0 |

### Development: P2 (realizedVol30m) as predictor, R-bar (described)

| Outcome | R-bar | cells defined |
|---|---|---|
| O2 EM | 0.110 | 8/8 |
| O2 points | 0.059 | 8/8 |
| MAE EM | 0.173 | 8/8 |
| -d30 | -0.073 | 8/8 |
| -d60 | -0.069 | 8/8 |
| -d120 | -0.049 | 8/8 |
| -close | -0.033 | 8/8 |

### Reference: Per-cell rho, R-bar and bootstrap 5th percentile (408 hypothetical units, 408 complete)

| Outcome | 10:30 C | 10:30 P | 11:00 C | 11:00 P | 12:00 C | 12:00 P | 13:00 C | 13:00 P | R-bar | cells defined | bootstrap 5th percentile | undefined draws |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| O2 EM | -0.094 | -0.191 | -0.143 | 0.083 | -0.096 | -0.078 | -0.345 | 0.221 | -0.080 | 8/8 | -0.190 | 0 |
| O2 points | -0.153 | -0.277 | -0.205 | 0.026 | -0.148 | -0.149 | -0.447 | 0.119 | -0.154 | 8/8 | -0.278 | 0 |
| MAE EM | 0.040 | -0.034 | -0.025 | 0.273 | 0.003 | 0.031 | -0.189 | 0.421 | 0.065 | 8/8 | -0.004 | 0 |
| -d30 | -0.215 | -0.132 | -0.140 | -0.157 | -0.049 | -0.242 | -0.311 | -0.103 | -0.169 | 8/8 | -0.284 | 0 |
| -d60 | -0.078 | -0.281 | -0.229 | -0.168 | -0.088 | -0.096 | -0.339 | 0.065 | -0.152 | 8/8 | -0.260 | 0 |
| -d120 | -0.035 | -0.184 | -0.225 | 0.025 | -0.130 | -0.119 | -0.410 | 0.204 | -0.109 | 8/8 | -0.203 | 0 |
| -close | -0.021 | -0.129 | -0.285 | 0.143 | -0.158 | 0.012 | -0.220 | -0.056 | -0.089 | 8/8 | -0.173 | 0 |

### Reference: P2 (realizedVol30m) as predictor, R-bar (described)

| Outcome | R-bar | cells defined |
|---|---|---|
| O2 EM | -0.103 | 8/8 |
| O2 points | -0.212 | 8/8 |
| MAE EM | 0.084 | 8/8 |
| -d30 | -0.218 | 8/8 |
| -d60 | -0.200 | 8/8 |
| -d120 | -0.142 | 8/8 |
| -close | -0.121 | 8/8 |

### Breach, near-60 and minimum distance by P1 tercile (pooled over slots and sides; hypothetical spreads)

Development:

| Tercile | units | complete | breach rate (complete) | near-strike at 60 min | median min distance EM | median min distance pts |
|---|---|---|---|---|---|---|
| bottom | 248 | 242 | 13/242 (0.054) | 54/248 (0.218) | 0.465 | 28.07 |
| middle | 240 | 238 | 24/238 (0.101) | 56/240 (0.233) | 0.429 | 26.93 |
| top | 242 | 242 | 34/242 (0.140) | 53/242 (0.219) | 0.402 | 25.53 |

Ratio top rate ÷ bottom rate: 2.62

Reference:

| Tercile | units | complete | breach rate (complete) | near-strike at 60 min | median min distance EM | median min distance pts |
|---|---|---|---|---|---|---|
| bottom | 126 | 126 | 14/126 (0.111) | 28/126 (0.222) | 0.426 | 27.39 |
| middle | 136 | 136 | 7/136 (0.051) | 30/136 (0.221) | 0.454 | 27.89 |
| top | 146 | 146 | 21/146 (0.144) | 33/146 (0.226) | 0.475 | 31.97 |

Ratio top rate ÷ bottom rate: 1.29

## B. Beyond VIX

### VIX halves (per slot, split at the development median VIX of the slot)

Development:

| Half | units | R-bar O2 EM | cells defined | R-bar O2 points | R-bar MAE EM |
|---|---|---|---|---|---|
| low VIX | 368 | 0.091 | 8/8 | 0.091 | 0.090 |
| high VIX | 362 | 0.167 | 8/8 | 0.147 | 0.170 |

Reference:

| Half | units | R-bar O2 EM | cells defined | R-bar O2 points | R-bar MAE EM |
|---|---|---|---|---|---|
| low VIX | 250 | -0.006 | 8/8 | -0.027 | 0.001 |
| high VIX | 158 | -0.154 | 8/8 | -0.270 | 0.139 |

### VIX as a predictor (R-bar of VIX with the same outcomes, with its bootstrap 5th percentile)

Development:

| Outcome | 10:30 C | 10:30 P | 11:00 C | 11:00 P | 12:00 C | 12:00 P | 13:00 C | 13:00 P | R-bar | cells defined | bootstrap 5th percentile | undefined draws |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| O2 EM | 0.080 | -0.156 | 0.089 | -0.190 | 0.049 | -0.174 | 0.076 | -0.098 | -0.041 | 8/8 | -0.120 | 0 |
| O2 points | 0.003 | -0.279 | -0.023 | -0.294 | -0.073 | -0.289 | -0.064 | -0.205 | -0.153 | 8/8 | -0.235 | 0 |
| MAE EM | 0.206 | 0.052 | 0.242 | 0.020 | 0.203 | 0.041 | 0.271 | 0.076 | 0.139 | 8/8 | 0.078 | 0 |
| -d30 | -0.228 | -0.237 | -0.216 | -0.292 | -0.131 | -0.391 | 0.023 | -0.426 | -0.237 | 8/8 | -0.287 | 0 |
| -d60 | -0.184 | -0.206 | -0.043 | -0.312 | -0.151 | -0.251 | 0.034 | -0.376 | -0.186 | 8/8 | -0.228 | 0 |
| -d120 | -0.006 | -0.320 | 0.005 | -0.319 | 0.084 | -0.344 | -0.037 | -0.177 | -0.139 | 8/8 | -0.174 | 0 |
| -close | 0.072 | -0.271 | 0.095 | -0.291 | 0.058 | -0.270 | 0.039 | -0.216 | -0.098 | 8/8 | -0.129 | 0 |

Reference:

| Outcome | 10:30 C | 10:30 P | 11:00 C | 11:00 P | 12:00 C | 12:00 P | 13:00 C | 13:00 P | R-bar | cells defined | bootstrap 5th percentile | undefined draws |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| O2 EM | -0.139 | -0.121 | -0.229 | -0.023 | -0.367 | 0.081 | -0.324 | -0.046 | -0.146 | 8/8 | -0.263 | 0 |
| O2 points | -0.311 | -0.264 | -0.422 | -0.185 | -0.505 | -0.095 | -0.546 | -0.263 | -0.324 | 8/8 | -0.457 | 0 |
| MAE EM | 0.075 | 0.148 | -0.065 | 0.265 | -0.169 | 0.267 | -0.062 | 0.313 | 0.096 | 8/8 | 0.026 | 0 |
| -d30 | -0.086 | -0.389 | -0.217 | -0.354 | -0.305 | -0.224 | -0.311 | -0.381 | -0.284 | 8/8 | -0.396 | 0 |
| -d60 | -0.154 | -0.413 | -0.232 | -0.339 | -0.346 | -0.027 | -0.404 | -0.160 | -0.259 | 8/8 | -0.365 | 0 |
| -d120 | -0.118 | -0.256 | -0.265 | -0.109 | -0.373 | -0.004 | -0.454 | 0.077 | -0.188 | 8/8 | -0.282 | 0 |
| -close | -0.241 | -0.062 | -0.352 | 0.033 | -0.396 | 0.114 | -0.481 | -0.006 | -0.174 | 8/8 | -0.258 | 0 |

### rho(P1, VIX) per slot (one value per date)

Development:

| Slot | dates | rho(P1, VIX) |
|---|---|---|
| 10:30 | 91 | 0.132 |
| 11:00 | 91 | 0.164 |
| 12:00 | 91 | 0.242 |
| 13:00 | 92 | 0.239 |

Reference:

| Slot | dates | rho(P1, VIX) |
|---|---|---|
| 10:30 | 51 | 0.396 |
| 11:00 | 51 | 0.333 |
| 12:00 | 51 | 0.386 |
| 13:00 | 51 | 0.414 |

## S3 (P3, described)

P3 is the since-open realized volatility at the 10:00 step, over the same hypothetical construction and over version 3's own 10:00 trades. Descriptive only.

### Development

Hypothetical spreads at 10:00, CALL: 90 units

| Outcome | n | rho(P3, outcome) |
|---|---|---|
| O2 EM | 42 | 0.199 |
| O2 points | 42 | 0.169 |
| MAE EM | 42 | 0.229 |
| -d30 | 43 | -0.052 |
| -d60 | 43 | -0.030 |
| -d120 | 43 | -0.109 |
| -close | 43 | 0.061 |

Hypothetical spreads at 10:00, PUT: 90 units

| Outcome | n | rho(P3, outcome) |
|---|---|---|
| O2 EM | 42 | 0.044 |
| O2 points | 42 | 0.014 |
| MAE EM | 42 | 0.161 |
| -d30 | 43 | -0.117 |
| -d60 | 43 | -0.053 |
| -d120 | 43 | -0.013 |
| -close | 43 | -0.131 |

Version 3 trades at 10:00: 31

| Outcome | n | rho(P3, outcome) |
|---|---|---|
| O2 EM | 15 | 0.086 |
| O2 points | 15 | -0.004 |
| MAE EM | 15 | 0.046 |
| -d30 | 15 | 0.143 |
| -d60 | 15 | -0.004 |
| -d120 | 15 | 0.236 |
| -close | 15 | 0.361 |

### Reference

Hypothetical spreads at 10:00, CALL: 51 units

| Outcome | n | rho(P3, outcome) |
|---|---|---|
| O2 EM | 25 | -0.052 |
| O2 points | 25 | -0.082 |
| MAE EM | 25 | 0.065 |
| -d30 | 25 | -0.222 |
| -d60 | 25 | 0.030 |
| -d120 | 25 | 0.040 |
| -close | 25 | -0.089 |

Hypothetical spreads at 10:00, PUT: 51 units

| Outcome | n | rho(P3, outcome) |
|---|---|---|
| O2 EM | 25 | 0.011 |
| O2 points | 25 | -0.042 |
| MAE EM | 25 | 0.203 |
| -d30 | 25 | -0.077 |
| -d60 | 25 | -0.236 |
| -d120 | 25 | -0.184 |
| -close | 25 | -0.085 |

Version 3 trades at 10:00: 28

| Outcome | n | rho(P3, outcome) |
|---|---|---|
| O2 EM | 15 | -0.343 |
| O2 points | 15 | -0.504 |
| MAE EM | 15 | -0.275 |
| -d30 | 15 | -0.371 |
| -d60 | 15 | -0.350 |
| -d120 | 15 | -0.375 |
| -close | 15 | -0.279 |

## Per-month unit counts

Hypothetical S2 units.

Development:

| Month | units | complete units | dates |
|---|---|---|---|
| 2026-04 | 112 | 112 | 14 |
| 2026-05 | 130 | 130 | 17 |
| 2026-06 | 168 | 168 | 21 |
| 2026-07 | 152 | 152 | 19 |
| 2026-08 | 168 | 160 | 21 |

Reference:

| Month | units | complete units | dates |
|---|---|---|---|
| 2026-09 | 168 | 168 | 21 |
| 2026-10 | 176 | 176 | 22 |
| 2026-11 | 64 | 64 | 8 |

## D. Replay of a P1 condition on version 3

Descriptive frozen replay, not a strategy test. A condition blocks an entry when P1 is above the development upper-tercile cut c(t) of its clock time; a missing P1 or an unavailable cut does not block (fail-open).

### Cut table c(t)

| Time | development rows | thin | lower cut | c(t) upper cut |
|---|---|---|---|---|
| 10:00:00 | 0 | thin | unavailable | unavailable |
| 10:05:00 | 44 |  | 0.588 | 0.836 |
| 10:10:00 | 91 |  | 0.490 | 0.775 |
| 10:15:00 | 91 |  | 0.528 | 0.763 |
| 10:20:00 | 91 |  | 0.475 | 0.751 |
| 10:25:00 | 91 |  | 0.475 | 0.736 |
| 10:30:00 | 91 |  | 0.428 | 0.680 |
| 10:35:00 | 91 |  | 0.450 | 0.641 |
| 10:40:00 | 91 |  | 0.448 | 0.715 |
| 10:45:00 | 91 |  | 0.455 | 0.670 |
| 10:50:00 | 91 |  | 0.443 | 0.652 |
| 10:55:00 | 91 |  | 0.431 | 0.628 |
| 11:00:00 | 91 |  | 0.417 | 0.641 |
| 11:05:00 | 91 |  | 0.412 | 0.612 |
| 11:10:00 | 91 |  | 0.424 | 0.580 |
| 11:15:00 | 91 |  | 0.405 | 0.581 |
| 11:20:00 | 91 |  | 0.374 | 0.572 |
| 11:25:00 | 91 |  | 0.367 | 0.542 |
| 11:30:00 | 91 |  | 0.367 | 0.510 |
| 11:35:00 | 91 |  | 0.357 | 0.525 |
| 11:40:00 | 91 |  | 0.358 | 0.507 |
| 11:45:00 | 91 |  | 0.343 | 0.515 |
| 11:50:00 | 91 |  | 0.348 | 0.485 |
| 11:55:00 | 91 |  | 0.342 | 0.509 |
| 12:00:00 | 91 |  | 0.329 | 0.480 |
| 12:05:00 | 91 |  | 0.317 | 0.501 |
| 12:10:00 | 91 |  | 0.309 | 0.482 |
| 12:15:00 | 92 |  | 0.290 | 0.464 |
| 12:20:00 | 92 |  | 0.282 | 0.465 |
| 12:25:00 | 92 |  | 0.281 | 0.436 |
| 12:30:00 | 92 |  | 0.290 | 0.432 |
| 12:35:00 | 92 |  | 0.297 | 0.421 |
| 12:40:00 | 91 |  | 0.297 | 0.444 |
| 12:45:00 | 91 |  | 0.295 | 0.438 |
| 12:50:00 | 91 |  | 0.305 | 0.438 |
| 12:55:00 | 91 |  | 0.294 | 0.418 |
| 13:00:00 | 92 |  | 0.268 | 0.398 |
| 13:05:00 | 92 |  | 0.275 | 0.414 |
| 13:10:00 | 92 |  | 0.264 | 0.417 |
| 13:15:00 | 92 |  | 0.274 | 0.411 |
| 13:20:00 | 92 |  | 0.300 | 0.406 |
| 13:25:00 | 91 |  | 0.301 | 0.409 |
| 13:30:00 | 91 |  | 0.282 | 0.404 |
| 13:35:00 | 91 |  | 0.272 | 0.390 |
| 13:40:00 | 91 |  | 0.267 | 0.393 |
| 13:45:00 | 91 |  | 0.268 | 0.379 |
| 13:50:00 | 91 |  | 0.239 | 0.377 |
| 13:55:00 | 92 |  | 0.222 | 0.359 |
| 14:00:00 | 92 |  | 0.225 | 0.361 |
| 14:05:00 | 92 |  | 0.258 | 0.380 |
| 14:10:00 | 92 |  | 0.249 | 0.365 |
| 14:15:00 | 92 |  | 0.241 | 0.360 |
| 14:20:00 | 92 |  | 0.247 | 0.388 |
| 14:25:00 | 92 |  | 0.231 | 0.376 |
| 14:30:00 | 92 |  | 0.230 | 0.365 |
| 14:35:00 | 92 |  | 0.242 | 0.334 |
| 14:40:00 | 92 |  | 0.238 | 0.346 |
| 14:45:00 | 92 |  | 0.228 | 0.343 |
| 14:50:00 | 91 |  | 0.227 | 0.356 |
| 14:55:00 | 91 |  | 0.229 | 0.371 |
| 15:00:00 | 91 |  | 0.236 | 0.369 |

### Counts

| Period | originals | blocked | passing | not evaluable | replacements found | fail-open replacements | removed days |
|---|---|---|---|---|---|---|---|
| Development | 69 | 12 | 23 | 34 | 8 | 0 | 4 |
| Reference | 42 | 6 | 5 | 31 | 3 | 0 | 3 |

### Filter view (version 3's original entries: blocked, passing, not evaluable)

Development:

| Group | spreads | with outcome | complete | breached (complete) | near-strike at 60 min | in the money at close | median min distance EM | median min distance pts | median distance at 60 min EM | median close distance EM |
|---|---|---|---|---|---|---|---|---|---|---|
| blocked | 12 | 12 | 12 | 5/12 (0.417) | 3/12 (0.250) | 1/12 (0.083) | 0.187 | 10.22 | 0.707 | 0.746 |
| passing | 23 | 23 | 23 | 1/23 (0.043) | 3/23 (0.130) | 1/23 (0.043) | 0.498 | 34.47 | 0.786 | 0.732 |
| not evaluable | 34 | 34 | 34 | 5/34 (0.147) | 7/34 (0.206) | 3/34 (0.088) | 0.295 | 21.90 | 0.609 | 0.570 |

Reference:

| Group | spreads | with outcome | complete | breached (complete) | near-strike at 60 min | in the money at close | median min distance EM | median min distance pts | median distance at 60 min EM | median close distance EM |
|---|---|---|---|---|---|---|---|---|---|---|
| blocked | 6 | 6 | 6 | 1/6 (0.167) | 1/6 (0.167) | 0/6 (0.000) | 0.634 | 48.19 | 1.035 | 1.069 |
| passing | 5 | 5 | 5 | 0/5 (0.000) | 1/5 (0.200) | 0/5 (0.000) | 0.728 | 53.37 | 1.004 | 0.940 |
| not evaluable | 31 | 31 | 31 | 3/31 (0.097) | 1/31 (0.032) | 2/31 (0.065) | 0.454 | 35.68 | 0.710 | 0.833 |

### Replacement view (each replacement, a hypothetical spread, against its own blocked original)

Development:

| Group | spreads | with outcome | complete | breached (complete) | near-strike at 60 min | in the money at close | median min distance EM | median min distance pts | median distance at 60 min EM | median close distance EM |
|---|---|---|---|---|---|---|---|---|---|---|
| blocked original | 8 | 8 | 8 | 2/8 (0.250) | 1/8 (0.125) | 0/8 (0.000) | 0.253 | 15.68 | 0.707 | 0.812 |
| replacement (hypothetical) | 8 | 8 | 8 | 2/8 (0.250) | 2/8 (0.250) | 0/8 (0.000) | 0.333 | 17.60 | 0.568 | 0.792 |

| Paired difference, replacement minus original (hypothetical) | pairs | median |
|---|---|---|
| minimum distance EM | 8 | 0.004 |
| distance at 60 min EM | 8 | -0.047 |
| close distance EM | 8 | 0.005 |

Reference:

| Group | spreads | with outcome | complete | breached (complete) | near-strike at 60 min | in the money at close | median min distance EM | median min distance pts | median distance at 60 min EM | median close distance EM |
|---|---|---|---|---|---|---|---|---|---|---|
| blocked original | 3 | 3 | 3 | 1/3 (0.333) | 1/3 (0.333) | 0/3 (0.000) | 0.479 | 35.99 | 0.746 | 0.556 |
| replacement (hypothetical) | 3 | 3 | 3 | 1/3 (0.333) | 1/3 (0.333) | 0/3 (0.000) | 0.491 | 35.99 | 0.680 | 0.569 |

| Paired difference, replacement minus original (hypothetical) | pairs | median |
|---|---|---|
| minimum distance EM | 3 | 0.055 |
| distance at 60 min EM | 3 | -0.066 |
| close distance EM | 3 | 0.013 |

## Classification

Development: 722 complete units, R-bar(O2) 0.128, bootstrap 5th percentile 0.087, 0 undefined draws. Reference: 408 complete units, R-bar(O2) -0.080.

| Result | Reason |
|---|---|
| INCONCLUSIVE | S1 strength: R-bar(O2) 0.12802121750582912 must be >= 0.15 and its bootstrap 5th percentile 0.08728991398043603 > 0 |

For information: the decision table is evaluated in order and the first matching row decides; S1–S5 decide only when steps 1 and 2 do not.

| Criterion | Met | Detail |
|---|---|---|
| S1 | no | S1 strength: R-bar(O2) 0.12802121750582912 must be >= 0.15 and its bootstrap 5th percentile 0.08728991398043603 > 0 |
| S2 | yes | S2 breach ratio: top (34, 242) must be >= 1.5 x bottom (13, 242) (a bottom of 0 needs 5 top breaches) |
| S3 | yes | S3 robustness: side means {'CALL': 0.009509449189468727, 'PUT': 0.24653298582218955} must both be > 0, slots with a positive mean 4 must be >= 3, R-bar(O2) in the VIX halves 0.09061264822134386 / 0.16705912034311665 must be > 0 |
| S4 | yes | S4 points: R-bar of the minimum distance in points 0.09798955499758545 must be > 0 |
| S5 | no | S5 reference: 408 complete units (>= 60), R-bar -0.08026018099547512 must be > 0, no empty tercile, top (21, 146) above bottom (14, 126) |


