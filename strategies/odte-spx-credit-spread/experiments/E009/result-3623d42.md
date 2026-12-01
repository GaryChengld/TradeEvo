# E009 result

Output of `python scripts/e009-entry-persistence.py` (12 runs) on the official runs from clean commit `3623d42` (2026-12-01), unedited below the line. `git status --porcelain` was empty before and after the build. The version 3 identity run matches the archived run `20261201-032900-a25a579d` (`scripts/compare-diagnostic-runs.py`: all differences 0, Regression Result PASS). Runs in `C:\Workspaces\sharedData\ODTE-SPX\backtest-results`:

- v3: `20261201-171032-f1672c39`
- v5: `20261201-171044-0d40a6d8`
- v6: `20261201-171056-15d55131`
- v3-a0.6: `20261201-171108-bd3f0dbf`
- v5-a0.6: `20261201-171117-0db78199`
- v6-a0.6: `20261201-171128-a1553c5f`
- v3-a0.8: `20261201-171137-5da01f70`
- v5-a0.8: `20261201-171152-dbba0b3c`
- v6-a0.8: `20261201-171213-791508b9`
- v3-a1.2: `20261201-171225-002a13f5`
- v5-a1.2: `20261201-171234-891ca8a0`
- v6-a1.2: `20261201-171245-8c8d5921`

---


Prerequisite: compare the control with the archived version 3 run using scripts/compare-diagnostic-runs.py

## Checks

| Check | Result | Detail |
|---|---|---|
| same engine commit in all runs | PASS |  |
| all runs from a clean tree | PASS |  |
| same data hash in all runs | PASS |  |
| same pricing hash in all runs | PASS |  |
| run matrix: version 3, 9a and 9b, each at identity pricing and in the three cells, exactly once | PASS | 12 runs |
| strategy configs equal except version, entryConfirmationSteps, entryConfirmationPreWindow, trace, priceScenario | PASS |  |
| control without confirmation settings (version 3), 9a = (2, true) (version 5), 9b = (2, false) (version 6) | PASS |  |
| same valid dates in all runs (from the day summaries) | PASS |  |
| every run covers the full backtest period 2026-04-01..2026-11-24 and the control has 95 development and 51 reference valid days | PASS |  |
| every valid day is in the development or reference period | PASS |  |
| day summaries agree with the trades in every run | PASS |  |
| every trade has netPnl | PASS |  |
| at most one trade per date in every run | PASS |  |
| candidate has no trade on a version 3 no-trade date (same pricing cell) | PASS |  |
| candidate entry not earlier than version 3's on matched dates (same pricing cell) | PASS |  |
| 9b has no 10:00 entry | PASS |  |
| confirmation trace (9a and 9b identity runs): every entry step is CONFIRMED and its previous step is eligible on the same side, 5 minutes earlier | PASS |  |
| every pricing run matches its identity run on entry date, time, side and strikes | PASS |  |
| 9a / 9b consistency: on days 9a does not open at entryStart, same trade or both flat, per cell | PASS |  |

Checks: PASS

# Candidate 9a

Confirmation outcomes (all entry-side trace steps of the identity run)

| Status | Reset reason | Steps |
|---|---|---|
| CONFIRMED |  | 109 |
| NOT_ELIGIBLE |  | 8188 |
| PENDING |  | 156 |
| RESET | BELOW_THRESHOLD | 44 |
| RESET | DATA_INSUFFICIENT | 1 |
| RESET | OUTSIDE_ENTRY_WINDOW | 1 |
| RESET | SIDE_CHANGED | 10 |
| RESET | TIED_SCORES | 1 |

### Development period, 9a

| Day class | Days |
|---|---|
| matched (both trade) | 68 |
| removed (version 3 only) | 1 |
| added (candidate only, must be 0) | 0 |
| no trade | 26 |

Confirmation delay of matched trades (minutes): 0: 19, 5: 26, 10: 1, 15: 5, 20: 5, 25: 4, 30: 2, 35: 2, 50: 1, 60: 1, 135: 1, 160: 1; median 5.0
Matched trades, same / changed side: 64 / 4; median initial-distance difference 0.000 EM

|  | version 3 | 9a |
|---|---|---|
| trades | 69 | 68 |
| days with a trade | 69 | 68 |
| trades per valid day | 0.726 | 0.716 |
| near-strike trades per valid day | 0.137 | 0.189 |
| median initial distance EM | 0.693 | 0.684 |
| median initial distance points | 51.9 | 50.1 |

Entries by time (version 3 vs candidate): 10:00: 31 vs 19, 10:05: 10 vs 5, 10:10: 2 vs 6, 10:15: 1 vs 2, 10:20: 5 vs 2, 10:25: 1 vs 4, 10:30: 4 vs 3, 10:35: 1 vs 6, 10:40: 1 vs 1, 10:45: 1 vs 2, 10:50: 0 vs 3, 11:00: 0 vs 1, 11:05: 1 vs 1, 11:15: 2 vs 0, 11:20: 0 vs 3, 12:05: 1 vs 0, 12:20: 1 vs 1, 12:25: 1 vs 1, 12:30: 1 vs 1, 12:35: 0 vs 1, 12:40: 1 vs 1, 12:45: 0 vs 1, 12:55: 1 vs 0, 13:00: 0 vs 1, 13:05: 1 vs 0, 13:35: 0 vs 1, 14:05: 1 vs 0, 14:10: 1 vs 1, 14:15: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 69/69 | 0.722 | 52.8 | 68/68 | 0.694 | 49.8 |
| 60 min | 69/69 | 0.699 | 47.9 | 68/68 | 0.688 | 50.1 |
| 120 min | 67/69 | 0.694 | 50.3 | 66/68 | 0.711 | 49.6 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 13/69 (18.8 %), candidate 18/68 (26.5 %)
In the money at the close: version 3 5/69 (7.2 %), candidate 5/68 (7.4 %)

Matched trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 68 | 24 | 25 | 19 | 0.000 | 0.0 |
| 60 min | 68 | 21 | 28 | 19 | 0.000 | 0.0 |
| 120 min | 66 | 18 | 29 | 19 | 0.000 | 0.0 |
| close distance | 68 | 24 | 25 | 19 | 0.000 | 0.0 |
| close in the money | 68 | 0 | 1 | 67 | n/a | n/a |

Removed against kept trades (version 3 outcomes)

| Group | trades | near-strike at 60 min | in the money at close | median 60-min EM | near-strike trades per valid day |
|---|---|---|---|---|---|
| removed | 1 | 1/1 (100.0 %) | 1/1 (100.0 %) | 0.390 | 0.011 |
| kept | 68 | 12/68 (17.6 %) | 4/68 (5.9 %) | 0.706 | 0.126 |

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|
| version 3 | 11/69 (15.9 %) | 0.326 | 0.346 | 0.0 |
| 9a | 14/68 (20.6 %) | 0.308 | 0.363 | 0.0 |

Simulated P&L, Development period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops |
|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 69 | -600.12 | -8.70 | 0.60 | 774.7 | 28 |
| a=b=0.6 | 9a | 68 | -521.46 | -7.67 | 0.62 | 760.6 | 27 |
| a=b=0.8 | version 3 | 69 | -472.08 | -6.84 | 0.75 | 887.1 | 26 |
| a=b=0.8 | 9a | 68 | -486.70 | -7.16 | 0.72 | 943.9 | 26 |
| a=b=1.0 | version 3 | 69 | -475.14 | -6.89 | 0.79 | 1058.5 | 26 |
| a=b=1.0 | 9a | 68 | -434.10 | -6.38 | 0.80 | 1119.7 | 25 |
| a=b=1.2 | version 3 | 69 | -424.61 | -6.15 | 0.84 | 1294.2 | 25 |
| a=b=1.2 | 9a | 68 | -313.69 | -4.61 | 0.88 | 1283.9 | 23 |

### Reference period, 9a

| Day class | Days |
|---|---|
| matched (both trade) | 41 |
| removed (version 3 only) | 1 |
| added (candidate only, must be 0) | 0 |
| no trade | 9 |

Confirmation delay of matched trades (minutes): 0: 18, 5: 19, 15: 2, 35: 1, 55: 1; median 5.0
Matched trades, same / changed side: 41 / 0; median initial-distance difference 0.000 EM

|  | version 3 | 9a |
|---|---|---|
| trades | 42 | 41 |
| days with a trade | 42 | 41 |
| trades per valid day | 0.824 | 0.804 |
| near-strike trades per valid day | 0.059 | 0.059 |
| median initial distance EM | 0.717 | 0.723 |
| median initial distance points | 52.2 | 53.4 |

Entries by time (version 3 vs candidate): 10:00: 28 vs 18, 10:05: 4 vs 8, 10:10: 1 vs 4, 10:15: 2 vs 2, 10:20: 0 vs 1, 10:25: 1 vs 0, 10:30: 0 vs 2, 10:35: 0 vs 1, 10:40: 2 vs 0, 10:45: 1 vs 2, 10:55: 1 vs 0, 11:00: 0 vs 1, 11:05: 1 vs 0, 11:10: 0 vs 1, 12:30: 1 vs 0, 13:25: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 42/42 | 0.750 | 54.7 | 41/41 | 0.738 | 52.6 |
| 60 min | 42/42 | 0.743 | 57.6 | 41/41 | 0.741 | 57.5 |
| 120 min | 42/42 | 0.896 | 67.9 | 41/41 | 0.809 | 59.1 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 3/42 (7.1 %), candidate 3/41 (7.3 %)
In the money at the close: version 3 2/42 (4.8 %), candidate 2/41 (4.9 %)

Matched trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 41 | 13 | 10 | 18 | 0.000 | 0.0 |
| 60 min | 41 | 9 | 14 | 18 | 0.000 | 0.0 |
| 120 min | 41 | 9 | 14 | 18 | 0.000 | 0.0 |
| close distance | 41 | 11 | 12 | 18 | 0.000 | 0.0 |
| close in the money | 41 | 0 | 0 | 41 | n/a | n/a |

Removed against kept trades (version 3 outcomes)

| Group | trades | near-strike at 60 min | in the money at close | median 60-min EM | near-strike trades per valid day |
|---|---|---|---|---|---|
| removed | 1 | 0/1 (0.0 %) | 0/1 (0.0 %) | 1.424 | 0.000 |
| kept | 41 | 3/41 (7.3 %) | 2/41 (4.9 %) | 0.741 | 0.059 |

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|
| version 3 | 4/42 (9.5 %) | 0.170 | 0.522 | 0.0 |
| 9a | 4/41 (9.8 %) | 0.202 | 0.503 | 0.0 |

Simulated P&L, Reference period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops |
|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 42 | +162.99 | +3.88 | 1.30 | 188.4 | 10 |
| a=b=0.6 | 9a | 41 | +152.50 | +3.72 | 1.29 | 173.2 | 10 |
| a=b=0.8 | version 3 | 42 | +460.08 | +10.95 | 1.75 | 221.7 | 9 |
| a=b=0.8 | 9a | 41 | +443.22 | +10.81 | 1.75 | 200.9 | 9 |
| a=b=1.0 | version 3 | 42 | +761.32 | +18.13 | 2.10 | 199.1 | 8 |
| a=b=1.0 | 9a | 41 | +741.45 | +18.08 | 2.12 | 173.1 | 8 |
| a=b=1.2 | version 3 | 42 | +1121.40 | +26.70 | 2.52 | 229.6 | 7 |
| a=b=1.2 | 9a | 41 | +1089.61 | +26.58 | 2.55 | 198.4 | 7 |

## Criteria

### Development period, 9a

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 18/68 vs 13/69 |
| 2 | WRONG DIRECTION | better 21, worse 28, tie 19, median EM 0.000, median points 0.0 |
| 3 | FAIL | in the money at close 5/68 vs 5/69 |
| 4 | PASS | 68 of 69 control trades |
| 5 | PASS | median initial distance 0.684 vs 0.693 EM |
| 6 | PASS | not testable: 1 removed trades with 1 observed (need 5); does not block |

### Reference (informational — the reference period can only downgrade (see verdict)) period, 9a

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 3/41 vs 3/42 |
| 2 | WRONG DIRECTION | better 9, worse 14, tie 18, median EM 0.000, median points 0.0 |
| 3 | FAIL | in the money at close 2/41 vs 2/42 |
| 4 | PASS | 41 of 42 control trades |
| 5 | PASS | median initial distance 0.723 vs 0.717 EM |
| 6 | PASS | not testable: 1 removed trades with 1 observed (need 5); does not block |

Downgrade condition 1, reference near-strike rate higher than version 3's (3/41 vs 3/42): downgrade: yes
Downgrade condition 2, reference 60-minute EM pairs worse more often than better (14 worse, 9 better): downgrade: yes

# Candidate 9b

Confirmation outcomes (all entry-side trace steps of the identity run)

| Status | Reset reason | Steps |
|---|---|---|
| CONFIRMED |  | 109 |
| NOT_ELIGIBLE |  | 8195 |
| PENDING |  | 153 |
| RESET | BELOW_THRESHOLD | 42 |
| RESET | OUTSIDE_ENTRY_WINDOW | 1 |
| RESET | SIDE_CHANGED | 8 |
| RESET | TIED_SCORES | 1 |

### Development period, 9b

| Day class | Days |
|---|---|
| matched (both trade) | 68 |
| removed (version 3 only) | 1 |
| added (candidate only, must be 0) | 0 |
| no trade | 26 |

Confirmation delay of matched trades (minutes): 5: 41, 10: 2, 15: 6, 20: 5, 25: 5, 30: 2, 35: 2, 50: 1, 60: 1, 125: 1, 135: 1, 160: 1; median 5.0
Matched trades, same / changed side: 61 / 7; median initial-distance difference -0.008 EM

|  | version 3 | 9b |
|---|---|---|
| trades | 69 | 68 |
| days with a trade | 69 | 68 |
| trades per valid day | 0.726 | 0.716 |
| near-strike trades per valid day | 0.137 | 0.200 |
| median initial distance EM | 0.693 | 0.686 |
| median initial distance points | 51.9 | 49.9 |

Entries by time (version 3 vs candidate): 10:00: 31 vs 0, 10:05: 10 vs 20, 10:10: 2 vs 7, 10:15: 1 vs 3, 10:20: 5 vs 2, 10:25: 1 vs 5, 10:30: 4 vs 3, 10:35: 1 vs 6, 10:40: 1 vs 1, 10:45: 1 vs 2, 10:50: 0 vs 3, 11:00: 0 vs 1, 11:05: 1 vs 1, 11:15: 2 vs 0, 11:20: 0 vs 3, 12:05: 1 vs 1, 12:20: 1 vs 1, 12:25: 1 vs 1, 12:30: 1 vs 1, 12:35: 0 vs 1, 12:40: 1 vs 1, 12:45: 0 vs 1, 12:55: 1 vs 0, 13:00: 0 vs 1, 13:05: 1 vs 0, 13:35: 0 vs 1, 14:05: 1 vs 0, 14:10: 1 vs 1, 14:15: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 69/69 | 0.722 | 52.8 | 68/68 | 0.647 | 47.3 |
| 60 min | 69/69 | 0.699 | 47.9 | 68/68 | 0.641 | 46.6 |
| 120 min | 67/69 | 0.694 | 50.3 | 66/68 | 0.675 | 46.5 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 13/69 (18.8 %), candidate 19/68 (27.9 %)
In the money at the close: version 3 5/69 (7.2 %), candidate 4/68 (5.9 %)

Matched trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 68 | 29 | 39 | 0 | -0.024 | -2.7 |
| 60 min | 68 | 28 | 40 | 0 | -0.036 | -2.5 |
| 120 min | 66 | 25 | 41 | 0 | -0.033 | -3.0 |
| close distance | 68 | 34 | 34 | 0 | 0.000 | 0.0 |
| close in the money | 68 | 1 | 1 | 66 | n/a | n/a |

Removed against kept trades (version 3 outcomes)

| Group | trades | near-strike at 60 min | in the money at close | median 60-min EM | near-strike trades per valid day |
|---|---|---|---|---|---|
| removed | 1 | 1/1 (100.0 %) | 1/1 (100.0 %) | 0.390 | 0.011 |
| kept | 68 | 12/68 (17.6 %) | 4/68 (5.9 %) | 0.706 | 0.126 |

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|
| version 3 | 11/69 (15.9 %) | 0.326 | 0.346 | 0.0 |
| 9b | 15/68 (22.1 %) | 0.343 | 0.307 | 0.0 |

Simulated P&L, Development period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops |
|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 69 | -600.12 | -8.70 | 0.60 | 774.7 | 28 |
| a=b=0.6 | 9b | 68 | -775.87 | -11.41 | 0.50 | 898.8 | 31 |
| a=b=0.8 | version 3 | 69 | -472.08 | -6.84 | 0.75 | 887.1 | 26 |
| a=b=0.8 | 9b | 68 | -860.13 | -12.65 | 0.57 | 1054.4 | 30 |
| a=b=1.0 | version 3 | 69 | -475.14 | -6.89 | 0.79 | 1058.5 | 26 |
| a=b=1.0 | 9b | 68 | -793.21 | -11.66 | 0.67 | 1270.5 | 28 |
| a=b=1.2 | version 3 | 69 | -424.61 | -6.15 | 0.84 | 1294.2 | 25 |
| a=b=1.2 | 9b | 68 | -841.61 | -12.38 | 0.71 | 1434.0 | 27 |

### Reference period, 9b

| Day class | Days |
|---|---|
| matched (both trade) | 41 |
| removed (version 3 only) | 1 |
| added (candidate only, must be 0) | 0 |
| no trade | 9 |

Confirmation delay of matched trades (minutes): 5: 34, 10: 2, 15: 2, 35: 1, 50: 1, 55: 1; median 5.0
Matched trades, same / changed side: 39 / 2; median initial-distance difference 0.004 EM

|  | version 3 | 9b |
|---|---|---|
| trades | 42 | 41 |
| days with a trade | 42 | 41 |
| trades per valid day | 0.824 | 0.804 |
| near-strike trades per valid day | 0.059 | 0.118 |
| median initial distance EM | 0.717 | 0.712 |
| median initial distance points | 52.2 | 53.1 |

Entries by time (version 3 vs candidate): 10:00: 28 vs 0, 10:05: 4 vs 23, 10:10: 1 vs 6, 10:15: 2 vs 2, 10:20: 0 vs 1, 10:25: 1 vs 0, 10:30: 0 vs 2, 10:35: 0 vs 1, 10:40: 2 vs 0, 10:45: 1 vs 2, 10:50: 0 vs 1, 10:55: 1 vs 0, 11:00: 0 vs 1, 11:05: 1 vs 0, 11:10: 0 vs 1, 12:30: 1 vs 0, 13:25: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 42/42 | 0.750 | 54.7 | 41/41 | 0.712 | 50.8 |
| 60 min | 42/42 | 0.743 | 57.6 | 41/41 | 0.795 | 58.3 |
| 120 min | 42/42 | 0.896 | 67.9 | 41/41 | 0.786 | 59.1 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 3/42 (7.1 %), candidate 6/41 (14.6 %)
In the money at the close: version 3 2/42 (4.8 %), candidate 3/41 (7.3 %)

Matched trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 41 | 18 | 23 | 0 | -0.009 | -2.8 |
| 60 min | 41 | 19 | 22 | 0 | -0.012 | -1.2 |
| 120 min | 41 | 16 | 25 | 0 | -0.027 | -2.8 |
| close distance | 41 | 18 | 23 | 0 | -0.019 | -0.0 |
| close in the money | 41 | 0 | 1 | 40 | n/a | n/a |

Removed against kept trades (version 3 outcomes)

| Group | trades | near-strike at 60 min | in the money at close | median 60-min EM | near-strike trades per valid day |
|---|---|---|---|---|---|
| removed | 1 | 0/1 (0.0 %) | 0/1 (0.0 %) | 1.424 | 0.000 |
| kept | 41 | 3/41 (7.3 %) | 2/41 (4.9 %) | 0.741 | 0.059 |

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|
| version 3 | 4/42 (9.5 %) | 0.170 | 0.522 | 0.0 |
| 9b | 4/41 (9.8 %) | 0.193 | 0.523 | 0.0 |

Simulated P&L, Reference period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops |
|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 42 | +162.99 | +3.88 | 1.30 | 188.4 | 10 |
| a=b=0.6 | 9b | 41 | +42.40 | +1.03 | 1.07 | 273.5 | 11 |
| a=b=0.8 | version 3 | 42 | +460.08 | +10.95 | 1.75 | 221.7 | 9 |
| a=b=0.8 | 9b | 41 | +260.62 | +6.36 | 1.36 | 343.0 | 10 |
| a=b=1.0 | version 3 | 42 | +761.32 | +18.13 | 2.10 | 199.1 | 8 |
| a=b=1.0 | 9b | 41 | +407.81 | +9.95 | 1.46 | 409.0 | 10 |
| a=b=1.2 | version 3 | 42 | +1121.40 | +26.70 | 2.52 | 229.6 | 7 |
| a=b=1.2 | 9b | 41 | +562.36 | +13.72 | 1.54 | 472.7 | 10 |

## Criteria

### Development period, 9b

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 19/68 vs 13/69 |
| 2 | WRONG DIRECTION | better 28, worse 40, tie 0, median EM -0.036, median points -2.5 |
| 3 | PASS | in the money at close 4/68 vs 5/69 |
| 4 | PASS | 68 of 69 control trades |
| 5 | PASS | median initial distance 0.686 vs 0.693 EM |
| 6 | PASS | not testable: 1 removed trades with 1 observed (need 5); does not block |

### Reference (informational — the reference period can only downgrade (see verdict)) period, 9b

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 6/41 vs 3/42 |
| 2 | WRONG DIRECTION | better 19, worse 22, tie 0, median EM -0.012, median points -1.2 |
| 3 | FAIL | in the money at close 3/41 vs 2/42 |
| 4 | PASS | 41 of 42 control trades |
| 5 | PASS | median initial distance 0.712 vs 0.717 EM |
| 6 | PASS | not testable: 1 removed trades with 1 observed (need 5); does not block |

Downgrade condition 1, reference near-strike rate higher than version 3's (6/41 vs 3/42): downgrade: yes
Downgrade condition 2, reference 60-minute EM pairs worse more often than better (22 worse, 19 better): downgrade: yes

## Verdicts

Verdict 9a: REJECTED
9b: reported, not a downgrade: the reference median paired 60-minute difference in points is negative.
Verdict 9b: REJECTED

