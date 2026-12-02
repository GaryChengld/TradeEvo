# M001 strategy edge validation - result at script commit e15fcdf

- Script: `scripts/m001-strategy-edge.py` at commit `e15fcdf` (design:
  [M001](../M001-strategy-edge-validation.md), revision 2; plan `docs/superpowers/plans/2026-12-02-m001-strategy-edge.md`).
- Control run: `20261202-184054-98cce0f1` (the v3 diagnostic baseline, D015). Development dates only
  (2026-04-01..2026-08-31); every read was at or before 2026-08-31.
- Command: `python scripts/m001-strategy-edge.py --control <control run> --raw-dir <rawdata>`; exit 0, all checks
  PASS. Scored once; the preview had been run before (entry conditions and candle validity only).
- Output below is unedited. The reading, including a confound in B found after the run, is in analysis A015.

---

# M001 strategy edge validation

## Inputs

| Run | Run ID | File | Dev trades | Dev trace rows |
|---|---|---|---|---|
| control | 20261202-184054-98cce0f1 | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json | 69 | 6650 |

Raw files: C:/Workspaces/sharedData/ODTE-SPX/rawdata; mode: full; development dates only (2026-04-01..2026-08-31)

## Checks

| Check | Result | Detail |
|---|---|---|
| v3 entries reconciled one to one (date, time, side, strikes) | PASS | 69 OPEN rows matched to trades |
| entry-time counts | PASS | {'eligibleDays': 84, 'eligibleSteps': 5092, 'entries': 69, 'vwapAgree': 62, 'vwapDiffer': 7, 'vwapNone': 0} |
| port parity: horizon (development trades) | PASS | 69 trades |
| port parity: measures (development trades) | PASS | 69 trades |
| observable sets agree across compared rules | PASS | agree |
| raw files read | PASS | 84 dates read, none after 2026-08-31 |

Checks: PASS

## Preview (entry conditions and candle validity only)

- Data-eligible: 84 days, 5092 steps; v3 entries 69.
- VWAP side at v3's entries: same 62, different 7, none 0.
- A sample (both sides tradable): 69; excluded for an untradable side: 0.
- v3 entries at the first data-eligible step: 32; at the earliest locked step: 32.
- B steps excluded because v3's side is untradable: 0.
- B day status: {'included': 69}; locked set sizes of included days: min 31, median 58, max 58.
- C day status (group, status): {('skipped', 'breach not observable'): 1, ('skipped', 'included'): 14, ('traded', '10:30 not data-eligible'): 1, ('traded', 'included'): 68}; VWAP side at 10:30: {'CALL': 35, 'PUT': 49}.
- D day status: {'eligible days': 84, 'v3 traded': 69, 'v3 not traded': 15}.

## A. Direction (v3's entry steps; both sides tradable; M = breach + near-60)

| Entries | M (v3) | random null median | p | Result |
|---|---|---|---|---|
| 69 | 24 | 23.0 | 1382/2001 (0.6907) | NO EDGE (this sample shows no edge) |

A2 (descriptive, v3 vs the VWAP side on entries with a VWAP side):

| Entries | M v3 | M VWAP | discordant | v3 better / equal / worse |
|---|---|---|---|---|
| 69 | 24 | 20 | 7 | 1 / 3 / 3 |

A3 (descriptive, v3 vs the opposite side):

| M v3 | M opposite | v3 better / equal / worse |
|---|---|---|
| 24 | 21 | 15 / 38 / 16 |

## B. Timing (v3's side; exact 60-minute observation; near = d60 <= 1.0 EM60)

| Days | near events (v3) | random null median | p | Result |
|---|---|---|---|---|
| 69 | 10 | 26.0 | 1/2001 (0.0005) | EDGE |

B2 (descriptive, v3 vs the earliest locked step, on days where they differ):

| Days | near v3 | near earliest | mean d60 v3 | mean d60 earliest |
|---|---|---|---|---|
| 37 | 6 | 4 | 1.582 | 1.784 |

## C. No-trade (VWAP side at 10:30 on every included day)

| Traded days | Skipped days | mean M traded | mean M skipped | skipped - traded | p | Result |
|---|---|---|---|---|---|---|
| 68 | 14 | 0.353 | 0.214 | -0.139 | 1745/2001 (0.8721) | NO EDGE (this sample shows no edge) |

C2 (descriptive, VWAP side at each day's first data-eligible step):

| Group | days | mean M |
|---|---|---|
| traded | 69 | 0.319 |
| skipped | 14 | 0.429 |

## D. Benchmark strategies (descriptive)

| Strategy | Sample | Day status | Trades | M per trade (n) | breach | near-60 | ITM at close |
|---|---|---|---|---|---|---|---|
| v3 | v3's 69 entries | {'traded': 69, 'not traded': 15, 'traded, breach missing': 0, 'traded, near-60 missing': 0} | 69 | 0.348 (69) | 11/69 (15.9%) | 13/69 (18.8%) | 5/69 (7.2%) |
| random direction at v3's entries (expected) | A sample: 69 entries with both sides tradable and M observable; each side weighted 1/2 (rate denominators count both sides) | {'traded': 69, 'traded, breach missing': 0, 'traded, near-60 missing': 0} | 69 | 0.326 (138) | 18/138 (13.0%) | 27/138 (19.6%) | 8/138 (5.8%) |
| VWAP side at v3's entries | v3's entries with a tradable VWAP side: 69 | {'traded': 69, 'no VWAP side': 0, 'VWAP side untradable': 0, 'traded, breach missing': 0, 'traded, near-60 missing': 0} | 69 | 0.290 (69) | 9/69 (13.0%) | 11/69 (15.9%) | 5/69 (7.2%) |
| VWAP side at the first data-eligible step, every day | 84 data-eligible days | {'traded': 84, 'no step': 0, 'no VWAP side': 0, 'VWAP side untradable': 0, 'traded, breach missing': 1, 'traded, near-60 missing': 0} | 84 | 0.337 (83) | 9/83 (10.8%) | 20/84 (23.8%) | 4/84 (4.8%) |
| VWAP side at 10:30, every day | 84 data-eligible days | {'traded': 83, 'no step': 1, 'no VWAP side': 0, 'VWAP side untradable': 0, 'traded, breach missing': 1, 'traded, near-60 missing': 0} | 83 | 0.329 (82) | 10/82 (12.2%) | 17/83 (20.5%) | 2/83 (2.4%) |
