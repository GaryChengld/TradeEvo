# E003 result

Output of `python scripts/e003-rule-ablation.py` (12 runs) on the official runs from clean commit `ab01492` (2026-12-01), unedited below the line. `git status --porcelain` was empty before and after the build. The version 3 identity run matches the archived run `20261201-032900-a25a579d` (`scripts/compare-diagnostic-runs.py`: all differences 0, Regression Result PASS). Runs in `C:\Workspaces\sharedData\ODTE-SPX\backtest-results`:

- v3: `20261201-200452-927a4760`
- v7: `20261201-200503-8086435a`
- v8: `20261201-200516-1c0b8e5b`
- v3-a0.6: `20261201-200526-5d25914c`
- v7-a0.6: `20261201-200534-5727465a`
- v8-a0.6: `20261201-200543-389a99cd`
- v3-a0.8: `20261201-200551-fd7928ef`
- v7-a0.8: `20261201-200600-4c3d7a3a`
- v8-a0.8: `20261201-200608-097e260f`
- v3-a1.2: `20261201-200620-506dba73`
- v7-a1.2: `20261201-200629-6d88a2af`
- v8-a1.2: `20261201-200638-049affcb`

---


Prerequisite: compare the control with the archived version 3 run using scripts/compare-diagnostic-runs.py

## Checks

| Check | Result | Detail |
|---|---|---|
| same engine commit in all runs | PASS |  |
| all runs from a clean tree | PASS |  |
| same data hash in all runs | PASS |  |
| same pricing hash in all runs | PASS |  |
| run matrix: version 3, 3a and 3b, each at identity pricing and in the three cells, exactly once | PASS | 12 runs |
| strategy configs equal except version, the ablated weights, trace and priceScenario | PASS |  |
| version 3 (control), 3a = version 7 (positive-gamma 0), 3b = version 8 (both wall weights 0) | PASS |  |
| same valid dates in all runs (from the day summaries) | PASS |  |
| every run covers the full backtest period 2026-04-01..2026-11-24 and the control has 95 development and 51 reference valid days | PASS |  |
| every valid day is in the development or reference period | PASS |  |
| day summaries agree with the trades in every run | PASS |  |
| every trade has netPnl | PASS |  |
| at most one trade per date in every run | PASS |  |
| control trace: stored scores equal the weights applied to the stored rule results | PASS |  |
| replay with version 3's weights reproduces every version 3 trade (date, time, side, strikes) | PASS |  |
| 3a entries equal the replay of the control trace on every day | PASS |  |
| 3a score check: stored scores equal the expected scores at every common timestamp | PASS |  |
| 3a: the ablated rules are still evaluated (in every trace row's ruleResults) and earn 0 | PASS |  |
| 3b entries equal the replay of the control trace on every day | PASS |  |
| 3b score check: stored scores equal the expected scores at every common timestamp | PASS |  |
| 3b: the ablated rules are still evaluated (in every trace row's ruleResults) and earn 0 | PASS |  |
| 3a has no trade on a version 3 no-trade date (same pricing cell) | PASS |  |
| 3a entry not earlier than version 3's on matched dates (same pricing cell) | PASS |  |
| 3a: every version 3 trade without positive-gamma TRUE at its entry step is identical in 3a | PASS |  |
| 3b: every version 3 trade without a wall rule TRUE at its entry step is kept, earlier or at the same time as the same trade (side and strikes) | PASS |  |
| every pricing run matches its identity run on entry date, time, side and strikes | PASS |  |

Checks: PASS

# Candidate 3a

### Development period, 3a

| Day class | Days |
|---|---|
| identical | 28 |
| changed | 11 |
| removed (version 3 only) | 30 |
| added (candidate only, must be 0) | 0 |
| no trade | 26 |

Removed against identical trades (version 3 outcomes)

| Group | trades | with a 60-min distance | near-strike at 60 min | in the money at close | median 60-min EM |
|---|---|---|---|---|---|
| removed | 30 | 30 | 4/30 (13.3 %) | 0/30 (0.0 %) | 0.681 |
| identical | 28 | 28 | 5/28 (17.9 %) | 3/28 (10.7 %) | 0.797 |
| added (candidate outcomes) | 0 | 0 | 0/0 | 0/0 | n/a |

Removed trades against identical ones: safer (reversal (removed trades safer): removed near-strike 4/30 vs identical 5/28)

Entry delay of changed trades (minutes, candidate - version 3): 5: 2, 15: 2, 20: 2, 30: 1, 60: 2, 120: 1, 140: 1; median 20.0
Changed trades, same / other side: 7 / 4

Changed trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 11 | 4 | 7 | 0 | -0.023 | -5.1 |
| 60 min | 11 | 3 | 8 | 0 | -0.081 | -7.0 |
| 120 min | 10 | 3 | 7 | 0 | -0.057 | -5.6 |
| close distance | 11 | 6 | 5 | 0 | 0.014 | -3.6 |
| close in the money | 11 | 2 | 0 | 9 | n/a | n/a |

Replacement trades: near-strike on changed days candidate 4 vs version 3 4, added trades 0: difference +0
Removed trades: version 3 near-strike 4. Candidate-wide near-strike count difference -4 = replacement +0 - removed 4 (identical trades are equal in both)

Rule binding (version 3 entry step of each removed or changed trade)

| Date | Class | v3 entry | v3 side | call score | put score | positive-gamma TRUE | candidate entry |
|---|---|---|---|---|---|---|---|
| 2026-04-15 | changed | 10:00:00 | CALL | 5 | 3 | yes | 10:05:00 CALL |
| 2026-04-16 | removed | 10:40:00 | CALL | 5 | 1 | yes | none |
| 2026-04-22 | removed | 10:30:00 | PUT | 1 | 5 | yes | none |
| 2026-04-27 | removed | 10:00:00 | PUT | 1 | 5 | yes | none |
| 2026-04-29 | removed | 11:15:00 | CALL | 5 | 1 | yes | none |
| 2026-05-01 | removed | 10:00:00 | PUT | 3 | 5 | yes | none |
| 2026-05-04 | removed | 10:20:00 | PUT | 1 | 5 | yes | none |
| 2026-05-07 | removed | 12:20:00 | CALL | 5 | 1 | yes | none |
| 2026-05-11 | changed | 10:00:00 | CALL | 5 | 3 | yes | 10:30:00 CALL |
| 2026-05-13 | changed | 10:05:00 | CALL | 5 | 3 | yes | 12:05:00 CALL |
| 2026-05-18 | removed | 12:25:00 | PUT | 3 | 5 | yes | none |
| 2026-05-19 | removed | 10:20:00 | CALL | 5 | 3 | yes | none |
| 2026-05-20 | removed | 10:00:00 | PUT | 1 | 5 | yes | none |
| 2026-05-27 | removed | 12:40:00 | PUT | 1 | 5 | yes | none |
| 2026-06-01 | removed | 10:00:00 | CALL | 5 | 1 | yes | none |
| 2026-06-03 | removed | 10:00:00 | CALL | 5 | 1 | yes | none |
| 2026-06-05 | removed | 10:00:00 | CALL | 5 | 3 | yes | none |
| 2026-06-15 | changed | 10:05:00 | PUT | 3 | 5 | yes | 12:25:00 CALL |
| 2026-06-16 | removed | 10:05:00 | CALL | 5 | 3 | yes | none |
| 2026-06-17 | changed | 14:05:00 | CALL | 5 | 1 | yes | 14:20:00 CALL |
| 2026-06-22 | changed | 10:00:00 | PUT | 3 | 5 | yes | 10:20:00 CALL |
| 2026-06-30 | changed | 10:35:00 | PUT | 3 | 5 | yes | 10:55:00 CALL |
| 2026-07-01 | removed | 10:05:00 | PUT | 1 | 5 | yes | none |
| 2026-07-02 | changed | 10:00:00 | PUT | 3 | 5 | yes | 11:00:00 CALL |
| 2026-07-06 | removed | 10:00:00 | CALL | 5 | 3 | yes | none |
| 2026-07-07 | removed | 10:05:00 | CALL | 5 | 1 | yes | none |
| 2026-07-08 | removed | 10:30:00 | CALL | 5 | 1 | yes | none |
| 2026-07-09 | removed | 10:00:00 | PUT | 3 | 5 | yes | none |
| 2026-07-13 | removed | 10:00:00 | PUT | 3 | 5 | yes | none |
| 2026-07-15 | changed | 10:00:00 | CALL | 5 | 3 | yes | 11:00:00 CALL |
| 2026-07-20 | removed | 10:15:00 | CALL | 5 | 1 | yes | none |
| 2026-07-21 | removed | 10:00:00 | CALL | 5 | 1 | yes | none |
| 2026-08-03 | removed | 10:30:00 | PUT | 3 | 5 | yes | none |
| 2026-08-06 | removed | 10:00:00 | PUT | 1 | 5 | yes | none |
| 2026-08-07 | removed | 10:20:00 | PUT | 1 | 5 | yes | none |
| 2026-08-11 | removed | 10:00:00 | PUT | 3 | 5 | yes | none |
| 2026-08-12 | removed | 10:25:00 | PUT | 1 | 5 | yes | none |
| 2026-08-13 | changed | 10:45:00 | CALL | 5 | 3 | yes | 10:50:00 CALL |
| 2026-08-17 | removed | 12:05:00 | CALL | 5 | 1 | yes | none |
| 2026-08-18 | changed | 10:05:00 | PUT | 3 | 5 | yes | 10:20:00 PUT |
| 2026-08-31 | removed | 10:00:00 | CALL | 5 | 1 | yes | none |

Direction and strikes

|  | version 3 | 3a |
|---|---|---|
| call / put trades | 34 / 35 | 23 / 16 |
| side changes on changed days |  | 4 of 11 |
| median initial distance EM | 0.693 | 0.685 |
| median initial distance points | 51.9 | 50.8 |
| median short delta | 0.0903 | 0.0894 |

Frequency

|  | version 3 | 3a |
|---|---|---|
| trades | 69 | 39 |
| days with a trade | 69 | 39 |
| trades per valid day | 0.726 | 0.411 |
| near-strike trades per valid day | 0.137 | 0.095 |

Entries by time (version 3 vs candidate): 10:00: 31 vs 13, 10:05: 10 vs 5, 10:10: 2 vs 2, 10:15: 1 vs 0, 10:20: 5 vs 4, 10:25: 1 vs 0, 10:30: 4 vs 2, 10:35: 1 vs 0, 10:40: 1 vs 0, 10:45: 1 vs 0, 10:50: 0 vs 1, 10:55: 0 vs 1, 11:00: 0 vs 2, 11:05: 1 vs 1, 11:15: 2 vs 1, 12:05: 1 vs 1, 12:20: 1 vs 0, 12:25: 1 vs 1, 12:30: 1 vs 1, 12:40: 1 vs 0, 12:55: 1 vs 1, 13:05: 1 vs 1, 14:05: 1 vs 0, 14:10: 1 vs 1, 14:20: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 69/69 | 0.722 | 52.8 | 39/39 | 0.720 | 52.8 |
| 60 min | 69/69 | 0.699 | 47.9 | 39/39 | 0.734 | 54.5 |
| 120 min | 67/69 | 0.694 | 50.3 | 37/39 | 0.751 | 52.0 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 13/69 (18.8 %), candidate 9/39 (23.1 %)
In the money at the close: version 3 5/69 (7.2 %), candidate 3/39 (7.7 %)
Median close distance EM: version 3 0.708, candidate 0.665

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median MFE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|---|
| version 3 | 11/69 (15.9 %) | 0.326 | 0.289 | 0.346 | 0.0 |
| 3a | 6/39 (15.4 %) | 0.297 | 0.347 | 0.397 | 0.0 |

Simulated P&L, Development period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops | Expectancy per valid day |
|---|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 69 | -600.12 | -8.70 | 0.60 | 774.7 | 28 | -6.32 |
| a=b=0.6 | 3a | 39 | +30.43 | +0.78 | 1.05 | 237.7 | 11 | +0.32 |
| a=b=0.8 | version 3 | 69 | -472.08 | -6.84 | 0.75 | 887.1 | 26 | -4.97 |
| a=b=0.8 | 3a | 39 | +250.20 | +6.42 | 1.37 | 177.8 | 10 | +2.63 |
| a=b=1.0 | version 3 | 69 | -475.14 | -6.89 | 0.79 | 1058.5 | 26 | -5.00 |
| a=b=1.0 | 3a | 39 | +354.01 | +9.08 | 1.42 | 236.9 | 10 | +3.73 |
| a=b=1.2 | version 3 | 69 | -424.61 | -6.15 | 0.84 | 1294.2 | 25 | -4.47 |
| a=b=1.2 | 3a | 39 | +614.25 | +15.75 | 1.66 | 269.9 | 9 | +6.47 |

### Reference period, 3a

| Day class | Days |
|---|---|
| identical | 34 |
| changed | 3 |
| removed (version 3 only) | 5 |
| added (candidate only, must be 0) | 0 |
| no trade | 9 |

Removed against identical trades (version 3 outcomes)

| Group | trades | with a 60-min distance | near-strike at 60 min | in the money at close | median 60-min EM |
|---|---|---|---|---|---|
| removed | 5 | 5 | 1/5 (20.0 %) | 0/5 (0.0 %) | 0.621 |
| identical | 34 | 34 | 2/34 (5.9 %) | 2/34 (5.9 %) | 0.789 |
| added (candidate outcomes) | 0 | 0 | 0/0 | 0/0 | n/a |

Removed trades against identical ones: riskier (removed near-strike 1/5 vs identical 2/34, median 60-minute EM 0.621 vs 0.789)

Entry delay of changed trades (minutes, candidate - version 3): 5: 1, 60: 1, 160: 1; median 60.0
Changed trades, same / other side: 2 / 1

Changed trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 3 | 0 | 3 | 0 | -0.417 | -36.3 |
| 60 min | 3 | 0 | 3 | 0 | -0.606 | -47.9 |
| 120 min | 3 | 0 | 3 | 0 | -0.754 | -50.7 |
| close distance | 3 | 0 | 3 | 0 | -1.243 | -89.4 |
| close in the money | 3 | 0 | 1 | 2 | n/a | n/a |

Replacement trades: near-strike on changed days candidate 2 vs version 3 0, added trades 0: difference +2
Removed trades: version 3 near-strike 1. Candidate-wide near-strike count difference +1 = replacement +2 - removed 1 (identical trades are equal in both)

Rule binding (version 3 entry step of each removed or changed trade)

| Date | Class | v3 entry | v3 side | call score | put score | positive-gamma TRUE | candidate entry |
|---|---|---|---|---|---|---|---|
| 2026-09-03 | changed | 10:00:00 | CALL | 5 | 3 | yes | 10:05:00 CALL |
| 2026-09-08 | removed | 10:00:00 | CALL | 5 | 1 | yes | none |
| 2026-09-21 | changed | 10:15:00 | PUT | 3 | 5 | yes | 12:55:00 CALL |
| 2026-09-23 | removed | 10:05:00 | CALL | 5 | 1 | yes | none |
| 2026-09-28 | removed | 10:55:00 | CALL | 5 | 1 | yes | none |
| 2026-09-29 | removed | 10:00:00 | CALL | 5 | 1 | yes | none |
| 2026-10-07 | removed | 10:00:00 | CALL | 5 | 1 | yes | none |
| 2026-11-05 | changed | 10:00:00 | CALL | 5 | 3 | yes | 11:00:00 CALL |

Direction and strikes

|  | version 3 | 3a |
|---|---|---|
| call / put trades | 15 / 27 | 11 / 26 |
| side changes on changed days |  | 1 of 3 |
| median initial distance EM | 0.717 | 0.736 |
| median initial distance points | 52.2 | 53.8 |
| median short delta | 0.0943 | 0.0946 |

Frequency

|  | version 3 | 3a |
|---|---|---|
| trades | 42 | 37 |
| days with a trade | 42 | 37 |
| trades per valid day | 0.824 | 0.725 |
| near-strike trades per valid day | 0.059 | 0.078 |

Entries by time (version 3 vs candidate): 10:00: 28 vs 23, 10:05: 4 vs 4, 10:10: 1 vs 1, 10:15: 2 vs 1, 10:25: 1 vs 1, 10:40: 2 vs 2, 10:45: 1 vs 1, 10:55: 1 vs 0, 11:00: 0 vs 1, 11:05: 1 vs 1, 12:30: 1 vs 1, 12:55: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 42/42 | 0.750 | 54.7 | 37/37 | 0.740 | 55.6 |
| 60 min | 42/42 | 0.743 | 57.6 | 37/37 | 0.758 | 60.6 |
| 120 min | 42/42 | 0.896 | 67.9 | 37/37 | 0.900 | 68.6 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 3/42 (7.1 %), candidate 4/37 (10.8 %)
In the money at the close: version 3 2/42 (4.8 %), candidate 3/37 (8.1 %)
Median close distance EM: version 3 0.850, candidate 0.860

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median MFE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|---|
| version 3 | 4/42 (9.5 %) | 0.170 | 0.326 | 0.522 | 0.0 |
| 3a | 3/37 (8.1 %) | 0.245 | 0.330 | 0.479 | 0.0 |

Simulated P&L, Reference period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops | Expectancy per valid day |
|---|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 42 | +162.99 | +3.88 | 1.30 | 188.4 | 10 | +3.20 |
| a=b=0.6 | 3a | 37 | -40.38 | -1.09 | 0.93 | 246.6 | 11 | -0.79 |
| a=b=0.8 | version 3 | 42 | +460.08 | +10.95 | 1.75 | 221.7 | 9 | +9.02 |
| a=b=0.8 | 3a | 37 | +172.25 | +4.66 | 1.25 | 282.6 | 10 | +3.38 |
| a=b=1.0 | version 3 | 42 | +761.32 | +18.13 | 2.10 | 199.1 | 8 | +14.93 |
| a=b=1.0 | 3a | 37 | +389.03 | +10.51 | 1.50 | 226.6 | 9 | +7.63 |
| a=b=1.2 | version 3 | 42 | +1121.40 | +26.70 | 2.52 | 229.6 | 7 | +21.99 |
| a=b=1.2 | 3a | 37 | +663.62 | +17.94 | 1.79 | 243.9 | 8 | +13.01 |

## Criteria

### Development period, 3a

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 9/39 vs version 3 13/69 (strictly lower needed) |
| 2 | WRONG DIRECTION | reversal (removed trades safer): removed near-strike 4/30 vs identical 5/28 |
| 3 | FAIL | 11 complete 60-minute pairs of changed trades: better 3, worse 8, tie 0 |
| 4 | FAIL | in the money at close 3/39 vs version 3 5/69 |
| 5 | PASS | 39 of 69 version 3 trades (need 50 %) |
| 6 | PASS | median initial distance 0.685 vs version 3 0.693 EM (within 0.05) |

### Reference period, 3a (informational: the reference period can only downgrade, by verdict steps 5 and 6)

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 4/37 vs version 3 3/42 (strictly lower needed) |
| 2 | PASS | removed near-strike 1/5 vs identical 2/34, median 60-minute EM 0.621 vs 0.789 |
| 3 | PASS | 3 complete 60-minute pairs of changed trades: better 0, worse 3, tie 0; reported only (fewer than 5 pairs), does not block |
| 4 | FAIL | in the money at close 3/37 vs version 3 2/42 |
| 5 | PASS | 37 of 42 version 3 trades (need 50 %) |
| 6 | PASS | median initial distance 0.736 vs version 3 0.717 EM (within 0.05) |

Reference step 5, candidate near-strike rate strictly higher than version 3's (4/37 vs 3/42): downgrade: yes
Reference step 6, criterion 2 not held strictly in the reference period (removed near-strike 1/5 vs identical 2/34, median 60-minute EM 0.621 vs 0.789): downgrade: no

# Candidate 3b

### Development period, 3b

| Day class | Days |
|---|---|
| identical | 35 |
| changed | 20 |
| removed (version 3 only) | 14 |
| added (candidate only) | 0 |
| no trade | 26 |

Removed against identical trades (version 3 outcomes)

| Group | trades | with a 60-min distance | near-strike at 60 min | in the money at close | median 60-min EM |
|---|---|---|---|---|---|
| removed | 14 | 14 | 2/14 (14.3 %) | 3/14 (21.4 %) | 0.831 |
| identical | 35 | 35 | 6/35 (17.1 %) | 2/35 (5.7 %) | 0.663 |
| added (candidate outcomes) | 0 | 0 | 0/0 | 0/0 | n/a |

Removed trades against identical ones: safer (reversal (removed trades safer): removed near-strike 2/14 vs identical 6/35)

Entry delay of changed trades (minutes, candidate - version 3): 5: 5, 10: 3, 20: 4, 30: 2, 35: 1, 60: 1, 110: 1, 120: 1, 210: 1, 245: 1; median 20.0
Changed trades, same / other side: 11 / 9

Changed trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 20 | 6 | 14 | 0 | -0.133 | -11.1 |
| 60 min | 20 | 7 | 13 | 0 | -0.135 | -9.5 |
| 120 min | 18 | 5 | 13 | 0 | -0.096 | -10.3 |
| close distance | 20 | 6 | 14 | 0 | -0.113 | -10.0 |
| close in the money | 20 | 0 | 3 | 17 | n/a | n/a |

Replacement trades: near-strike on changed days candidate 9 vs version 3 5, added trades 0: difference +4
Removed trades: version 3 near-strike 2. Candidate-wide near-strike count difference +2 = replacement +4 - removed 2 (identical trades are equal in both)

Rule binding (version 3 entry step of each removed or changed trade)

| Date | Class | v3 entry | v3 side | call score | put score | call-short-above-wall TRUE | put-short-below-wall TRUE | candidate entry |
|---|---|---|---|---|---|---|---|---|
| 2026-04-09 | removed | 10:10:00 | CALL | 5 | 1 | yes | no | none |
| 2026-04-13 | removed | 10:05:00 | PUT | 1 | 5 | no | yes | none |
| 2026-04-15 | changed | 10:00:00 | CALL | 5 | 3 | yes | no | 10:05:00 CALL |
| 2026-04-20 | removed | 10:20:00 | CALL | 5 | 1 | yes | no | none |
| 2026-04-23 | changed | 10:00:00 | CALL | 5 | 1 | yes | no | 14:05:00 CALL |
| 2026-05-06 | removed | 12:55:00 | CALL | 6 | 2 | yes | no | none |
| 2026-05-11 | changed | 10:00:00 | CALL | 5 | 3 | yes | no | 10:35:00 CALL |
| 2026-05-13 | changed | 10:05:00 | CALL | 5 | 3 | yes | no | 12:05:00 CALL |
| 2026-05-14 | changed | 10:00:00 | CALL | 6 | 2 | yes | no | 10:20:00 PUT |
| 2026-05-21 | changed | 10:20:00 | CALL | 6 | 2 | yes | no | 13:50:00 PUT |
| 2026-05-22 | changed | 10:05:00 | CALL | 6 | 2 | yes | no | 11:05:00 PUT |
| 2026-05-26 | removed | 11:05:00 | CALL | 6 | 2 | yes | no | none |
| 2026-05-28 | changed | 10:05:00 | PUT | 2 | 6 | no | yes | 10:25:00 PUT |
| 2026-06-02 | changed | 10:00:00 | PUT | 4 | 6 | yes | yes | 10:05:00 PUT |
| 2026-06-04 | removed | 10:00:00 | PUT | 0 | 6 | no | yes | none |
| 2026-06-09 | changed | 11:15:00 | PUT | 3 | 5 | no | yes | 13:05:00 CALL |
| 2026-06-10 | removed | 10:00:00 | PUT | 0 | 6 | no | yes | none |
| 2026-06-16 | changed | 10:05:00 | CALL | 5 | 3 | yes | no | 10:10:00 PUT |
| 2026-06-23 | removed | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-06-26 | removed | 10:00:00 | PUT | 0 | 6 | no | yes | none |
| 2026-06-29 | changed | 10:00:00 | CALL | 6 | 2 | yes | no | 10:20:00 CALL |
| 2026-07-06 | changed | 10:00:00 | CALL | 5 | 3 | yes | no | 10:10:00 PUT |
| 2026-07-15 | changed | 10:00:00 | CALL | 5 | 3 | yes | no | 10:10:00 PUT |
| 2026-07-16 | changed | 10:00:00 | PUT | 2 | 6 | no | yes | 10:20:00 PUT |
| 2026-07-23 | removed | 12:30:00 | PUT | 1 | 5 | no | yes | none |
| 2026-07-24 | removed | 10:10:00 | PUT | 1 | 5 | no | yes | none |
| 2026-07-28 | changed | 10:30:00 | PUT | 2 | 6 | no | yes | 11:00:00 PUT |
| 2026-07-29 | removed | 13:05:00 | PUT | 2 | 6 | no | yes | none |
| 2026-08-04 | removed | 14:10:00 | CALL | 6 | 4 | yes | no | none |
| 2026-08-05 | changed | 10:05:00 | CALL | 6 | 2 | yes | no | 10:10:00 PUT |
| 2026-08-13 | changed | 10:45:00 | CALL | 5 | 3 | yes | no | 10:50:00 CALL |
| 2026-08-18 | changed | 10:05:00 | PUT | 3 | 5 | no | yes | 10:15:00 CALL |
| 2026-08-24 | removed | 10:00:00 | PUT | 3 | 5 | yes | yes | none |
| 2026-08-28 | changed | 10:00:00 | CALL | 6 | 2 | yes | no | 10:30:00 CALL |

Direction and strikes

|  | version 3 | 3b |
|---|---|---|
| call / put trades | 34 / 35 | 24 / 31 |
| side changes on changed days |  | 9 of 20 |
| median initial distance EM | 0.693 | 0.693 |
| median initial distance points | 51.9 | 50.3 |
| median short delta | 0.0903 | 0.0906 |

Frequency

|  | version 3 | 3b |
|---|---|---|
| trades | 69 | 55 |
| days with a trade | 69 | 55 |
| trades per valid day | 0.726 | 0.579 |
| near-strike trades per valid day | 0.137 | 0.158 |

Entries by time (version 3 vs candidate): 10:00: 31 vs 16, 10:05: 10 vs 5, 10:10: 2 vs 4, 10:15: 1 vs 2, 10:20: 5 vs 6, 10:25: 1 vs 2, 10:30: 4 vs 4, 10:35: 1 vs 2, 10:40: 1 vs 1, 10:45: 1 vs 0, 10:50: 0 vs 1, 11:00: 0 vs 1, 11:05: 1 vs 1, 11:15: 2 vs 1, 12:05: 1 vs 2, 12:20: 1 vs 1, 12:25: 1 vs 1, 12:30: 1 vs 0, 12:40: 1 vs 1, 12:55: 1 vs 0, 13:05: 1 vs 1, 13:50: 0 vs 1, 14:05: 1 vs 2, 14:10: 1 vs 0

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 69/69 | 0.722 | 52.8 | 55/55 | 0.614 | 45.2 |
| 60 min | 69/69 | 0.699 | 47.9 | 55/55 | 0.662 | 46.0 |
| 120 min | 67/69 | 0.694 | 50.3 | 52/55 | 0.643 | 45.8 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 13/69 (18.8 %), candidate 15/55 (27.3 %)
In the money at the close: version 3 5/69 (7.2 %), candidate 5/55 (9.1 %)
Median close distance EM: version 3 0.708, candidate 0.648

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median MFE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|---|
| version 3 | 11/69 (15.9 %) | 0.326 | 0.289 | 0.346 | 0.0 |
| 3b | 13/55 (23.6 %) | 0.334 | 0.177 | 0.301 | 0.0 |

Simulated P&L, Development period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops | Expectancy per valid day |
|---|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 69 | -600.12 | -8.70 | 0.60 | 774.7 | 28 | -6.32 |
| a=b=0.6 | 3b | 55 | -944.79 | -17.18 | 0.37 | 986.8 | 29 | -9.95 |
| a=b=0.8 | version 3 | 69 | -472.08 | -6.84 | 0.75 | 887.1 | 26 | -4.97 |
| a=b=0.8 | 3b | 55 | -1583.16 | -28.78 | 0.34 | 1617.5 | 29 | -16.66 |
| a=b=1.0 | version 3 | 69 | -475.14 | -6.89 | 0.79 | 1058.5 | 26 | -5.00 |
| a=b=1.0 | 3b | 55 | -1851.43 | -33.66 | 0.37 | 1896.9 | 29 | -19.49 |
| a=b=1.2 | version 3 | 69 | -424.61 | -6.15 | 0.84 | 1294.2 | 25 | -4.47 |
| a=b=1.2 | 3b | 55 | -2065.83 | -37.56 | 0.40 | 2223.0 | 28 | -21.75 |

### Reference period, 3b

| Day class | Days |
|---|---|
| identical | 7 |
| changed | 14 |
| removed (version 3 only) | 21 |
| added (candidate only) | 0 |
| no trade | 9 |

Removed against identical trades (version 3 outcomes)

| Group | trades | with a 60-min distance | near-strike at 60 min | in the money at close | median 60-min EM |
|---|---|---|---|---|---|
| removed | 21 | 21 | 1/21 (4.8 %) | 2/21 (9.5 %) | 0.979 |
| identical | 7 | 7 | 1/7 (14.3 %) | 0/7 (0.0 %) | 0.653 |
| added (candidate outcomes) | 0 | 0 | 0/0 | 0/0 | n/a |

Removed trades against identical ones: safer (reversal (removed trades safer): removed near-strike 1/21 vs identical 1/7)

Entry delay of changed trades (minutes, candidate - version 3): 5: 1, 10: 1, 15: 1, 20: 1, 35: 1, 55: 1, 60: 1, 75: 1, 80: 1, 90: 1, 95: 1, 110: 1, 170: 1, 235: 1; median 67.5
Changed trades, same / other side: 4 / 10

Changed trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 14 | 6 | 8 | 0 | -0.012 | -8.1 |
| 60 min | 14 | 6 | 8 | 0 | -0.089 | -14.0 |
| 120 min | 13 | 7 | 6 | 0 | 0.015 | -4.8 |
| close distance | 14 | 4 | 10 | 0 | -0.108 | -16.5 |
| close in the money | 14 | 0 | 0 | 14 | n/a | n/a |

Replacement trades: near-strike on changed days candidate 4 vs version 3 1, added trades 0: difference +3
Removed trades: version 3 near-strike 1. Candidate-wide near-strike count difference +2 = replacement +3 - removed 1 (identical trades are equal in both)

Rule binding (version 3 entry step of each removed or changed trade)

| Date | Class | v3 entry | v3 side | call score | put score | call-short-above-wall TRUE | put-short-below-wall TRUE | candidate entry |
|---|---|---|---|---|---|---|---|---|
| 2026-09-01 | changed | 10:00:00 | PUT | 2 | 6 | no | yes | 12:50:00 CALL |
| 2026-09-02 | removed | 10:00:00 | PUT | 0 | 6 | no | yes | none |
| 2026-09-03 | changed | 10:00:00 | CALL | 5 | 3 | yes | no | 11:00:00 PUT |
| 2026-09-04 | changed | 10:05:00 | CALL | 6 | 2 | yes | no | 11:00:00 CALL |
| 2026-09-09 | changed | 10:00:00 | PUT | 2 | 6 | no | yes | 10:35:00 CALL |
| 2026-09-10 | removed | 10:40:00 | PUT | 1 | 5 | no | yes | none |
| 2026-09-16 | removed | 10:00:00 | PUT | 3 | 5 | yes | yes | none |
| 2026-09-17 | removed | 10:00:00 | CALL | 5 | 1 | yes | no | none |
| 2026-09-22 | changed | 10:00:00 | CALL | 6 | 2 | yes | no | 13:55:00 PUT |
| 2026-09-24 | changed | 10:00:00 | PUT | 2 | 6 | no | yes | 11:15:00 CALL |
| 2026-09-25 | changed | 10:00:00 | PUT | 4 | 6 | yes | yes | 10:05:00 CALL |
| 2026-10-01 | removed | 12:30:00 | PUT | 2 | 6 | no | yes | none |
| 2026-10-05 | changed | 10:00:00 | PUT | 4 | 6 | yes | yes | 10:20:00 PUT |
| 2026-10-06 | changed | 10:25:00 | CALL | 6 | 2 | yes | no | 11:55:00 PUT |
| 2026-10-08 | changed | 10:00:00 | PUT | 4 | 6 | yes | yes | 11:35:00 CALL |
| 2026-10-09 | changed | 10:00:00 | PUT | 4 | 6 | yes | yes | 10:10:00 PUT |
| 2026-10-12 | changed | 10:00:00 | CALL | 6 | 4 | yes | yes | 11:20:00 PUT |
| 2026-10-13 | changed | 10:00:00 | PUT | 4 | 6 | yes | yes | 11:50:00 CALL |
| 2026-10-14 | changed | 10:00:00 | CALL | 6 | 4 | yes | yes | 10:15:00 CALL |
| 2026-10-15 | removed | 10:05:00 | PUT | 1 | 5 | no | yes | none |
| 2026-10-16 | removed | 10:00:00 | CALL | 5 | 3 | yes | yes | none |
| 2026-10-19 | removed | 10:15:00 | PUT | 1 | 5 | no | yes | none |
| 2026-10-20 | removed | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-10-21 | removed | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-10-22 | removed | 10:00:00 | PUT | 0 | 6 | no | yes | none |
| 2026-10-23 | removed | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-10-26 | removed | 10:05:00 | PUT | 0 | 6 | no | yes | none |
| 2026-10-27 | removed | 10:40:00 | PUT | 1 | 5 | no | yes | none |
| 2026-10-28 | removed | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-10-29 | removed | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-11-02 | removed | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-11-03 | removed | 10:10:00 | PUT | 1 | 5 | no | yes | none |
| 2026-11-06 | removed | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-11-23 | removed | 11:05:00 | CALL | 5 | 3 | yes | no | none |
| 2026-11-24 | removed | 10:45:00 | PUT | 3 | 5 | no | yes | none |

Direction and strikes

|  | version 3 | 3b |
|---|---|---|
| call / put trades | 15 / 27 | 14 / 7 |
| side changes on changed days |  | 10 of 14 |
| median initial distance EM | 0.717 | 0.646 |
| median initial distance points | 52.2 | 44.0 |
| median short delta | 0.0943 | 0.0868 |

Frequency

|  | version 3 | 3b |
|---|---|---|
| trades | 42 | 21 |
| days with a trade | 42 | 21 |
| trades per valid day | 0.824 | 0.412 |
| near-strike trades per valid day | 0.059 | 0.098 |

Entries by time (version 3 vs candidate): 10:00: 28 vs 4, 10:05: 4 vs 2, 10:10: 1 vs 1, 10:15: 2 vs 2, 10:20: 0 vs 1, 10:25: 1 vs 0, 10:35: 0 vs 1, 10:40: 2 vs 0, 10:45: 1 vs 0, 10:55: 1 vs 1, 11:00: 0 vs 2, 11:05: 1 vs 0, 11:15: 0 vs 1, 11:20: 0 vs 1, 11:35: 0 vs 1, 11:50: 0 vs 1, 11:55: 0 vs 1, 12:30: 1 vs 0, 12:50: 0 vs 1, 13:55: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 42/42 | 0.750 | 54.7 | 21/21 | 0.664 | 47.7 |
| 60 min | 42/42 | 0.743 | 57.6 | 21/21 | 0.653 | 46.1 |
| 120 min | 42/42 | 0.896 | 67.9 | 20/21 | 0.790 | 50.4 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 3/42 (7.1 %), candidate 5/21 (23.8 %)
In the money at the close: version 3 2/42 (4.8 %), candidate 0/21 (0.0 %)
Median close distance EM: version 3 0.850, candidate 0.711

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median MFE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|---|
| version 3 | 4/42 (9.5 %) | 0.170 | 0.326 | 0.522 | 0.0 |
| 3b | 2/21 (9.5 %) | 0.130 | 0.310 | 0.503 | 0.0 |

Simulated P&L, Reference period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops | Expectancy per valid day |
|---|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 42 | +162.99 | +3.88 | 1.30 | 188.4 | 10 | +3.20 |
| a=b=0.6 | 3b | 21 | -21.36 | -1.02 | 0.93 | 177.0 | 7 | -0.42 |
| a=b=0.8 | version 3 | 42 | +460.08 | +10.95 | 1.75 | 221.7 | 9 | +9.02 |
| a=b=0.8 | 3b | 21 | +76.92 | +3.66 | 1.20 | 224.9 | 6 | +1.51 |
| a=b=1.0 | version 3 | 42 | +761.32 | +18.13 | 2.10 | 199.1 | 8 | +14.93 |
| a=b=1.0 | 3b | 21 | +234.87 | +11.18 | 1.58 | 260.9 | 5 | +4.61 |
| a=b=1.2 | version 3 | 42 | +1121.40 | +26.70 | 2.52 | 229.6 | 7 | +21.99 |
| a=b=1.2 | 3b | 21 | +319.74 | +15.23 | 1.67 | 307.1 | 5 | +6.27 |

## Criteria

### Development period, 3b

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 15/55 vs version 3 13/69 (strictly lower needed) |
| 2 | WRONG DIRECTION | reversal (removed trades safer): removed near-strike 2/14 vs identical 6/35 |
| 3 | FAIL | 20 complete 60-minute pairs of changed trades: better 7, worse 13, tie 0 |
| 4 | FAIL | in the money at close 5/55 vs version 3 5/69 |
| 5 | PASS | 55 of 69 version 3 trades (need 50 %) |
| 6 | PASS | median initial distance 0.693 vs version 3 0.693 EM (within 0.05) |

### Reference period, 3b (informational: the reference period can only downgrade, by verdict steps 5 and 6)

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 5/21 vs version 3 3/42 (strictly lower needed) |
| 2 | WRONG DIRECTION | reversal (removed trades safer): removed near-strike 1/21 vs identical 1/7 |
| 3 | FAIL | 14 complete 60-minute pairs of changed trades: better 6, worse 8, tie 0 |
| 4 | PASS | in the money at close 0/21 vs version 3 2/42 |
| 5 | PASS | 21 of 42 version 3 trades (need 50 %) |
| 6 | FAIL | median initial distance 0.646 vs version 3 0.717 EM (within 0.05) |

Reference step 5, candidate near-strike rate strictly higher than version 3's (5/21 vs 3/42): downgrade: yes
Reference step 6, criterion 2 not held strictly in the reference period (reversal (removed trades safer): removed near-strike 1/21 vs identical 1/7): downgrade: yes

## Verdicts

Verdict 3a: REJECTED (step 3: candidate near-strike 9/39 strictly higher than version 3's 13/69; removed trades strictly safer than the identical ones (reversal (removed trades safer): removed near-strike 4/30 vs identical 5/28))
Evidence source 3a: both (removed trades against the identical ones: safer; replacement trades: near-strike difference +0, changed 60-minute pairs better 3, worse 8)
3a: REJECTED establishes only "keep the version 3 weight at threshold 5".

Verdict 3b: REJECTED (step 3: candidate near-strike 15/55 strictly higher than version 3's 13/69; removed trades strictly safer than the identical ones (reversal (removed trades safer): removed near-strike 2/14 vs identical 6/35))
Evidence source 3b: both (removed trades against the identical ones: safer; replacement trades: near-strike difference +4, changed 60-minute pairs better 7, worse 13)
3b: REJECTED establishes only "keep the version 3 weight at threshold 5".


