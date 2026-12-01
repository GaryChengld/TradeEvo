# E007 result

Output of `python scripts/e007-vix-ablation.py` (8 runs) on the official runs from clean commit `2f161fe` (2026-12-01), unedited below the line. `git status --porcelain` was empty before and after the build. The version 3 identity run matches the archived run `20261201-032900-a25a579d` (`scripts/compare-diagnostic-runs.py`: all differences 0, Regression Result PASS). Runs in `C:\Workspaces\sharedData\ODTE-SPX\backtest-results`:

- v3: `20261201-210247-cbc01df1`
- v9: `20261201-210300-a5e1d4ec`
- v3-a0.6: `20261201-210322-f826628b`
- v9-a0.6: `20261201-210331-cf631ed0`
- v3-a0.8: `20261201-210344-2e64a719`
- v9-a0.8: `20261201-210359-a69975ac`
- v3-a1.2: `20261201-210413-536aa0b7`
- v9-a1.2: `20261201-210425-0cc394e7`

---


Prerequisite: compare the control with the archived version 3 run using scripts/compare-diagnostic-runs.py

## Checks

| Check | Result | Detail |
|---|---|---|
| same engine commit in all runs | PASS |  |
| all runs from a clean tree | PASS |  |
| same data hash in all runs | PASS |  |
| same pricing hash in all runs | PASS |  |
| run matrix: version 3 and the candidate, each at identity pricing and in the three cells, exactly once | PASS | 8 runs |
| strategy configs equal except version, the two VIX weights, trace and priceScenario | PASS |  |
| version 3 (control), candidate = version 9 (call-vix-rising and put-vix-falling 0) | PASS |  |
| same valid dates in all runs (from the day summaries) | PASS |  |
| every run covers the full backtest period 2026-04-01..2026-11-24 and the control has 95 development and 51 reference valid days | PASS |  |
| every valid day is in the development or reference period | PASS |  |
| day summaries agree with the trades in every run | PASS |  |
| every trade has netPnl | PASS |  |
| at most one trade per date in every run | PASS |  |
| control trace: stored scores equal the weights applied to the stored rule results | PASS |  |
| replay with version 3's weights reproduces every version 3 trade (date, time, side, strikes) | PASS |  |
| every version 3 trade has its entry row in the control trace (filter view: blocked or passing) | PASS |  |
| candidate entries equal the replay of the control trace on every day (earlier and added entries included) | PASS |  |
| candidate score check: stored scores equal the expected scores at every common timestamp | PASS |  |
| candidate: both VIX rules are still evaluated (in every trace row's ruleResults) and earn 0 | PASS |  |
| winning side: every version 3 trade without its own side's VIX rule TRUE at its entry step is kept, as the same trade (time, side, strikes) or after an earlier candidate entry that day (same pricing cell) | PASS |  |
| every pricing run matches its identity run on entry date, time, side and strikes | PASS |  |

Checks: PASS

### Development period, vix

| Day class | Days |
|---|---|
| identical | 28 |
| changed | 21 |
| later | 21 |
| earlier | 0 |
| same time (other side or strikes) | 0 |
| on the other side | 15 |
| removed (version 3 only) | 20 |
| added (candidate only) | 0 |
| no trade | 26 |

Entry shift of changed trades (minutes, candidate - version 3): 5: 3, 10: 1, 15: 2, 20: 2, 25: 1, 30: 2, 35: 1, 55: 1, 60: 1, 65: 1, 75: 1, 85: 1, 105: 2, 120: 1, 140: 1; median 30.0

Filter view: blocked against passing version 3 trades (version 3 outcomes)

| Group | trades | with a 60-min distance | near-strike at 60 min | in the money at close | median 60-min EM |
|---|---|---|---|---|---|
| blocked | 41 | 41 | 7/41 (17.1 %) | 2/41 (4.9 %) | 0.663 |
| passing | 28 | 28 | 6/28 (21.4 %) | 3/28 (10.7 %) | 0.736 |
| removed (version 3 outcomes) | 20 | 20 | 2/20 (10.0 %) | 0/20 (0.0 %) | 0.662 |
| identical | 28 | 28 | 6/28 (21.4 %) | 3/28 (10.7 %) | 0.736 |
| added (candidate outcomes) | 0 | 0 | 0/0 | 0/0 | n/a |

Filter direction: blocked trades safer than the passing ones (reversal (blocked trades safer): blocked near-strike 7/41 vs passing 6/28)

Three arms: B = version 3, F = filter-only (passing version 3 trades), C = candidate

| Arm | trades | with a 60-min distance | without a 60-min reading | near-strike at 60 min | in the money at close | valid days | near-strike per valid day (lower..upper) |
|---|---|---|---|---|---|---|---|
| B version 3 | 69 | 69 | 0 | 13/69 (18.8 %) | 5/69 (7.2 %) | 95 | 13/95..13/95 (0.137..0.137) |
| F filter-only | 28 | 28 | 0 | 6/28 (21.4 %) | 3/28 (10.7 %) | 95 | 6/95..6/95 (0.063..0.063) |
| C candidate | 49 | 49 | 0 | 13/49 (26.5 %) | 4/49 (8.2 %) | 95 | 13/95..13/95 (0.137..0.137) |

Filter-only per valid day against version 3: not higher (filter-only 6/95..6/95 (0.063..0.063) vs version 3 13/95..13/95 (0.137..0.137); same bounds rule as criterion 7)
Candidate per valid day against version 3: near-strike trades per valid day: candidate 13/95..13/95 (0.137..0.137) vs version 3 13/95..13/95 (0.137..0.137) (lower..upper; a trade without a 60-minute reading counts in the upper bound): not higher (criterion 7)

Three-arm decomposition (event counts): C - B = (F - B) + (C - F)

| Event | B | F | C | C - B | F - B | C - F | C - F: candidate on blocked days | C - F: added days | C - F: pre-empted passing trades |
|---|---|---|---|---|---|---|---|---|---|
| near-strike at 60 min | 13 | 6 | 13 | +0 | -7 | +7 | +7 | +0 | +0 |
| in the money at close | 5 | 3 | 4 | -1 | -2 | +1 | +1 | +0 | +0 |

Changed trades, same / other side: 6 / 15

Replacement quality: changed trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 21 | 7 | 14 | 0 | -0.111 | -10.3 |
| 60 min | 21 | 7 | 14 | 0 | -0.096 | -9.0 |
| 120 min | 20 | 8 | 12 | 0 | -0.057 | -5.7 |
| close distance | 21 | 12 | 9 | 0 | 0.162 | 7.7 |
| close in the money | 21 | 2 | 1 | 18 | n/a | n/a |

Replacement exposure (C - F, reported, not by itself evidence of a worse entry): near-strike +7, in the money at close +1

Added trades (candidate only, own outcomes)

none

Rule binding (version 3 entry step of every blocked, changed, removed or added day; for an added day, version 3's step at the candidate's entry time)

| Date | Class | Filter | v3 entry | v3 side | call score | put score | call-vix-rising TRUE | put-vix-falling TRUE | candidate entry |
|---|---|---|---|---|---|---|---|---|---|
| 2026-04-13 | removed | blocked | 10:05:00 | PUT | 1 | 5 | no | yes | none |
| 2026-04-15 | changed (later) | blocked | 10:00:00 | CALL | 5 | 3 | yes | no | 10:05:00 CALL |
| 2026-04-16 | removed | blocked | 10:40:00 | CALL | 5 | 1 | yes | no | none |
| 2026-04-20 | removed | blocked | 10:20:00 | CALL | 5 | 1 | yes | no | none |
| 2026-04-22 | removed | blocked | 10:30:00 | PUT | 1 | 5 | no | yes | none |
| 2026-04-27 | removed | blocked | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-04-29 | removed | blocked | 11:15:00 | CALL | 5 | 1 | yes | no | none |
| 2026-05-01 | changed (later) | blocked | 10:00:00 | PUT | 3 | 5 | no | yes | 10:35:00 CALL |
| 2026-05-04 | removed | blocked | 10:20:00 | PUT | 1 | 5 | no | yes | none |
| 2026-05-07 | removed | blocked | 12:20:00 | CALL | 5 | 1 | yes | no | none |
| 2026-05-11 | changed (later) | blocked | 10:00:00 | CALL | 5 | 3 | yes | no | 10:30:00 CALL |
| 2026-05-13 | changed (later) | blocked | 10:05:00 | CALL | 5 | 3 | yes | no | 12:05:00 CALL |
| 2026-05-18 | removed | blocked | 12:25:00 | PUT | 3 | 5 | no | yes | none |
| 2026-05-19 | changed (later) | blocked | 10:20:00 | CALL | 5 | 3 | yes | no | 11:25:00 PUT |
| 2026-05-20 | changed (later) | blocked | 10:00:00 | PUT | 1 | 5 | no | yes | 10:55:00 CALL |
| 2026-05-27 | removed | blocked | 12:40:00 | PUT | 1 | 5 | no | yes | none |
| 2026-06-01 | removed | blocked | 10:00:00 | CALL | 5 | 1 | yes | no | none |
| 2026-06-03 | removed | blocked | 10:00:00 | CALL | 5 | 1 | yes | no | none |
| 2026-06-05 | changed (later) | blocked | 10:00:00 | CALL | 5 | 3 | yes | no | 11:15:00 PUT |
| 2026-06-15 | changed (later) | blocked | 10:05:00 | PUT | 3 | 5 | no | yes | 12:25:00 CALL |
| 2026-06-17 | changed (later) | blocked | 14:05:00 | CALL | 5 | 1 | yes | no | 14:20:00 CALL |
| 2026-06-22 | changed (later) | blocked | 10:00:00 | PUT | 3 | 5 | no | yes | 10:20:00 CALL |
| 2026-06-23 | changed (later) | blocked | 10:00:00 | PUT | 1 | 5 | no | yes | 10:15:00 PUT |
| 2026-06-30 | changed (later) | blocked | 10:35:00 | PUT | 3 | 5 | no | yes | 10:55:00 CALL |
| 2026-07-01 | changed (later) | blocked | 10:05:00 | PUT | 1 | 5 | no | yes | 11:50:00 CALL |
| 2026-07-02 | changed (later) | blocked | 10:00:00 | PUT | 3 | 5 | no | yes | 10:30:00 CALL |
| 2026-07-07 | changed (later) | blocked | 10:05:00 | CALL | 5 | 1 | yes | no | 11:05:00 PUT |
| 2026-07-08 | changed (later) | blocked | 10:30:00 | CALL | 5 | 1 | yes | no | 11:55:00 PUT |
| 2026-07-09 | changed (later) | blocked | 10:00:00 | PUT | 3 | 5 | no | yes | 10:10:00 CALL |
| 2026-07-13 | changed (later) | blocked | 10:00:00 | PUT | 3 | 5 | no | yes | 10:05:00 CALL |
| 2026-07-20 | removed | blocked | 10:15:00 | CALL | 5 | 1 | yes | no | none |
| 2026-07-21 | removed | blocked | 10:00:00 | CALL | 5 | 1 | yes | no | none |
| 2026-07-23 | removed | blocked | 12:30:00 | PUT | 1 | 5 | no | yes | none |
| 2026-08-03 | changed (later) | blocked | 10:30:00 | PUT | 3 | 5 | no | yes | 12:15:00 CALL |
| 2026-08-06 | removed | blocked | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-08-07 | removed | blocked | 10:20:00 | PUT | 1 | 5 | no | yes | none |
| 2026-08-11 | changed (later) | blocked | 10:00:00 | PUT | 3 | 5 | no | yes | 10:25:00 CALL |
| 2026-08-12 | removed | blocked | 10:25:00 | PUT | 1 | 5 | no | yes | none |
| 2026-08-13 | changed (later) | blocked | 10:45:00 | CALL | 5 | 3 | yes | no | 10:50:00 CALL |
| 2026-08-17 | removed | blocked | 12:05:00 | CALL | 5 | 1 | yes | no | none |
| 2026-08-31 | removed | blocked | 10:00:00 | CALL | 5 | 1 | yes | no | none |

Direction and strikes

|  | version 3 | vix |
|---|---|---|
| call / put trades | 34 / 35 | 31 / 18 |
| side changes on changed days |  | 15 of 21 |
| median initial distance EM | 0.693 | 0.660 |
| median initial distance points | 51.9 | 48.5 |
| median short delta | 0.0903 | 0.0872 |

Frequency

|  | version 3 | filter-only | vix |
|---|---|---|---|
| trades | 69 | 28 | 49 |
| days with a trade | 69 | 28 | 49 |
| trades per valid day | 0.726 | 0.295 | 0.516 |
| near-strike trades per valid day (observed) | 0.137 | 0.063 | 0.137 |
| in-the-money-at-close trades per valid day | 0.053 | 0.032 | 0.042 |

Entries by time (version 3 vs candidate): 10:00: 31 vs 14, 10:05: 10 vs 7, 10:10: 2 vs 3, 10:15: 1 vs 1, 10:20: 5 vs 2, 10:25: 1 vs 1, 10:30: 4 vs 3, 10:35: 1 vs 1, 10:40: 1 vs 0, 10:45: 1 vs 0, 10:50: 0 vs 1, 10:55: 0 vs 2, 11:05: 1 vs 2, 11:15: 2 vs 2, 11:25: 0 vs 1, 11:50: 0 vs 1, 11:55: 0 vs 1, 12:05: 1 vs 1, 12:15: 0 vs 1, 12:20: 1 vs 0, 12:25: 1 vs 1, 12:30: 1 vs 0, 12:40: 1 vs 0, 12:55: 1 vs 1, 13:05: 1 vs 1, 14:05: 1 vs 0, 14:10: 1 vs 1, 14:20: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 69/69 | 0.722 | 52.8 | 49/49 | 0.680 | 48.1 |
| 60 min | 69/69 | 0.699 | 47.9 | 49/49 | 0.642 | 50.1 |
| 120 min | 67/69 | 0.694 | 50.3 | 47/49 | 0.790 | 52.0 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 13/69 (18.8 %), candidate 13/49 (26.5 %)
In the money at the close: version 3 5/69 (7.2 %), candidate 4/49 (8.2 %)
Median close distance EM: version 3 0.708, candidate 0.712

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median MFE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|---|
| version 3 | 11/69 (15.9 %) | 0.326 | 0.289 | 0.346 | 0.0 |
| vix | 7/49 (14.3 %) | 0.266 | 0.347 | 0.450 | 0.0 |

Descriptive VIX rule statistics (control only, not a criterion)

| Rule | valid entry-window steps | TRUE |
|---|---|---|
| call-vix-rising | 5092 | 1695/5092 (33.3 %) |
| put-vix-falling | 5092 | 3344/5092 (65.7 %) |

| Version 3 trades | trades | with a 60-min distance | near-strike at 60 min | in the money at close | median 60-min EM |
|---|---|---|---|---|---|
| own side's VIX rule TRUE at entry | 55 | 55 | 11/55 (20.0 %) | 4/55 (7.3 %) | 0.663 |
| own side's VIX rule not TRUE at entry | 14 | 14 | 2/14 (14.3 %) | 1/14 (7.1 %) | 0.736 |

Simulated P&L, Development period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops | Expectancy per valid day |
|---|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 69 | -600.12 | -8.70 | 0.60 | 774.7 | 28 | -6.32 |
| a=b=0.6 | vix | 49 | -176.60 | -3.60 | 0.79 | 339.5 | 17 | -1.86 |
| a=b=0.8 | version 3 | 69 | -472.08 | -6.84 | 0.75 | 887.1 | 26 | -4.97 |
| a=b=0.8 | vix | 49 | +9.31 | +0.19 | 1.01 | 290.2 | 16 | +0.10 |
| a=b=1.0 | version 3 | 69 | -475.14 | -6.89 | 0.79 | 1058.5 | 26 | -5.00 |
| a=b=1.0 | vix | 49 | +76.74 | +1.57 | 1.06 | 369.3 | 16 | +0.81 |
| a=b=1.2 | version 3 | 69 | -424.61 | -6.15 | 0.84 | 1294.2 | 25 | -4.47 |
| a=b=1.2 | vix | 49 | +300.20 | +6.13 | 1.21 | 414.7 | 15 | +3.16 |

### Reference period, vix

| Day class | Days |
|---|---|
| identical | 26 |
| changed | 5 |
| later | 5 |
| earlier | 0 |
| same time (other side or strikes) | 0 |
| on the other side | 2 |
| removed (version 3 only) | 11 |
| added (candidate only) | 0 |
| no trade | 9 |

Entry shift of changed trades (minutes, candidate - version 3): 15: 1, 35: 1, 40: 1, 60: 1, 160: 1; median 40.0

Filter view: blocked against passing version 3 trades (version 3 outcomes)

| Group | trades | with a 60-min distance | near-strike at 60 min | in the money at close | median 60-min EM |
|---|---|---|---|---|---|
| blocked | 16 | 16 | 1/16 (6.2 %) | 0/16 (0.0 %) | 0.783 |
| passing | 26 | 26 | 2/26 (7.7 %) | 2/26 (7.7 %) | 0.734 |
| removed (version 3 outcomes) | 11 | 11 | 1/11 (9.1 %) | 0/11 (0.0 %) | 0.709 |
| identical | 26 | 26 | 2/26 (7.7 %) | 2/26 (7.7 %) | 0.734 |
| added (candidate outcomes) | 0 | 0 | 0/0 | 0/0 | n/a |

Filter direction: blocked trades safer than the passing ones (reversal (blocked trades safer): blocked near-strike 1/16 vs passing 2/26)

Three arms: B = version 3, F = filter-only (passing version 3 trades), C = candidate

| Arm | trades | with a 60-min distance | without a 60-min reading | near-strike at 60 min | in the money at close | valid days | near-strike per valid day (lower..upper) |
|---|---|---|---|---|---|---|---|
| B version 3 | 42 | 42 | 0 | 3/42 (7.1 %) | 2/42 (4.8 %) | 51 | 3/51..3/51 (0.059..0.059) |
| F filter-only | 26 | 26 | 0 | 2/26 (7.7 %) | 2/26 (7.7 %) | 51 | 2/51..2/51 (0.039..0.039) |
| C candidate | 31 | 31 | 0 | 4/31 (12.9 %) | 3/31 (9.7 %) | 51 | 4/51..4/51 (0.078..0.078) |

Filter-only per valid day against version 3: not higher (filter-only 2/51..2/51 (0.039..0.039) vs version 3 3/51..3/51 (0.059..0.059); same bounds rule as criterion 7)
Candidate per valid day against version 3: near-strike trades per valid day: candidate 4/51..4/51 (0.078..0.078) vs version 3 3/51..3/51 (0.059..0.059) (lower..upper; a trade without a 60-minute reading counts in the upper bound): higher (criterion 7)

Three-arm decomposition (event counts): C - B = (F - B) + (C - F)

| Event | B | F | C | C - B | F - B | C - F | C - F: candidate on blocked days | C - F: added days | C - F: pre-empted passing trades |
|---|---|---|---|---|---|---|---|---|---|
| near-strike at 60 min | 3 | 2 | 4 | +1 | -1 | +2 | +2 | +0 | +0 |
| in the money at close | 2 | 2 | 3 | +1 | +0 | +1 | +1 | +0 | +0 |

Changed trades, same / other side: 3 / 2

Replacement quality: changed trades, paired differences candidate - version 3 (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 5 | 0 | 5 | 0 | -0.355 | -27.7 |
| 60 min | 5 | 0 | 5 | 0 | -0.318 | -30.1 |
| 120 min | 5 | 0 | 5 | 0 | -0.754 | -50.7 |
| close distance | 5 | 0 | 5 | 0 | -1.243 | -89.4 |
| close in the money | 5 | 0 | 1 | 4 | n/a | n/a |

Replacement exposure (C - F, reported, not by itself evidence of a worse entry): near-strike +2, in the money at close +1

Added trades (candidate only, own outcomes)

none

Rule binding (version 3 entry step of every blocked, changed, removed or added day; for an added day, version 3's step at the candidate's entry time)

| Date | Class | Filter | v3 entry | v3 side | call score | put score | call-vix-rising TRUE | put-vix-falling TRUE | candidate entry |
|---|---|---|---|---|---|---|---|---|---|
| 2026-09-08 | removed | blocked | 10:00:00 | CALL | 5 | 1 | yes | no | none |
| 2026-09-10 | removed | blocked | 10:40:00 | PUT | 1 | 5 | no | yes | none |
| 2026-09-17 | removed | blocked | 10:00:00 | CALL | 5 | 1 | yes | no | none |
| 2026-09-21 | changed (later) | blocked | 10:15:00 | PUT | 3 | 5 | no | yes | 12:55:00 CALL |
| 2026-09-23 | removed | blocked | 10:05:00 | CALL | 5 | 1 | yes | no | none |
| 2026-09-28 | removed | blocked | 10:55:00 | CALL | 5 | 1 | yes | no | none |
| 2026-09-29 | removed | blocked | 10:00:00 | CALL | 5 | 1 | yes | no | none |
| 2026-10-07 | removed | blocked | 10:00:00 | CALL | 5 | 1 | yes | no | none |
| 2026-10-16 | changed (later) | blocked | 10:00:00 | CALL | 5 | 3 | yes | no | 10:40:00 PUT |
| 2026-10-19 | removed | blocked | 10:15:00 | PUT | 1 | 5 | no | yes | none |
| 2026-10-23 | removed | blocked | 10:00:00 | PUT | 1 | 5 | no | yes | none |
| 2026-11-03 | removed | blocked | 10:10:00 | PUT | 1 | 5 | no | yes | none |
| 2026-11-05 | changed (later) | blocked | 10:00:00 | CALL | 5 | 3 | yes | no | 11:00:00 CALL |
| 2026-11-06 | changed (later) | blocked | 10:00:00 | PUT | 1 | 5 | no | yes | 10:15:00 PUT |
| 2026-11-23 | changed (later) | blocked | 11:05:00 | CALL | 5 | 3 | yes | no | 11:40:00 CALL |
| 2026-11-24 | removed | blocked | 10:45:00 | PUT | 3 | 5 | no | yes | none |

Direction and strikes

|  | version 3 | vix |
|---|---|---|
| call / put trades | 15 / 27 | 9 / 22 |
| side changes on changed days |  | 2 of 5 |
| median initial distance EM | 0.717 | 0.719 |
| median initial distance points | 52.2 | 52.5 |
| median short delta | 0.0943 | 0.0935 |

Frequency

|  | version 3 | filter-only | vix |
|---|---|---|---|
| trades | 42 | 26 | 31 |
| days with a trade | 42 | 26 | 31 |
| trades per valid day | 0.824 | 0.510 | 0.608 |
| near-strike trades per valid day (observed) | 0.059 | 0.039 | 0.078 |
| in-the-money-at-close trades per valid day | 0.039 | 0.039 | 0.059 |

Entries by time (version 3 vs candidate): 10:00: 28 vs 20, 10:05: 4 vs 3, 10:10: 1 vs 0, 10:15: 2 vs 1, 10:25: 1 vs 1, 10:40: 2 vs 2, 10:45: 1 vs 0, 10:55: 1 vs 0, 11:00: 0 vs 1, 11:05: 1 vs 0, 11:40: 0 vs 1, 12:30: 1 vs 1, 12:55: 0 vs 1

Fixed-horizon distances (signed, observed values only)

| Horizon | v3 observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 42/42 | 0.750 | 54.7 | 31/31 | 0.775 | 53.8 |
| 60 min | 42/42 | 0.743 | 57.6 | 31/31 | 0.741 | 57.9 |
| 120 min | 42/42 | 0.896 | 67.9 | 31/31 | 0.880 | 68.0 |

Near-strike at 60 minutes (<= 0.5 EM): version 3 3/42 (7.1 %), candidate 4/31 (12.9 %)
In the money at the close: version 3 2/42 (4.8 %), candidate 3/31 (9.7 %)
Median close distance EM: version 3 0.850, candidate 0.860

Full horizon (secondary; later entries have shorter horizons)

| Run | horizon breached | median MAE EM | median MFE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|---|
| version 3 | 4/42 (9.5 %) | 0.170 | 0.326 | 0.522 | 0.0 |
| vix | 4/31 (12.9 %) | 0.289 | 0.330 | 0.445 | 0.0 |

Descriptive VIX rule statistics (control only, not a criterion)

| Rule | valid entry-window steps | TRUE |
|---|---|---|
| call-vix-rising | 3099 | 1207/3099 (38.9 %) |
| put-vix-falling | 3099 | 1868/3099 (60.3 %) |

| Version 3 trades | trades | with a 60-min distance | near-strike at 60 min | in the money at close | median 60-min EM |
|---|---|---|---|---|---|
| own side's VIX rule TRUE at entry | 27 | 27 | 3/27 (11.1 %) | 0/27 (0.0 %) | 0.709 |
| own side's VIX rule not TRUE at entry | 15 | 15 | 0/15 (0.0 %) | 2/15 (13.3 %) | 0.758 |

Simulated P&L, Reference period (secondary, never a criterion)

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops | Expectancy per valid day |
|---|---|---|---|---|---|---|---|---|
| a=b=0.6 | version 3 | 42 | +162.99 | +3.88 | 1.30 | 188.4 | 10 | +3.20 |
| a=b=0.6 | vix | 31 | -328.07 | -10.58 | 0.54 | 370.2 | 13 | -6.43 |
| a=b=0.8 | version 3 | 42 | +460.08 | +10.95 | 1.75 | 221.7 | 9 | +9.02 |
| a=b=0.8 | vix | 31 | -229.25 | -7.40 | 0.72 | 335.7 | 12 | -4.50 |
| a=b=1.0 | version 3 | 42 | +761.32 | +18.13 | 2.10 | 199.1 | 8 | +14.93 |
| a=b=1.0 | vix | 31 | -121.92 | -3.93 | 0.87 | 276.2 | 11 | -2.39 |
| a=b=1.2 | version 3 | 42 | +1121.40 | +26.70 | 2.52 | 229.6 | 7 | +21.99 |
| a=b=1.2 | vix | 31 | +38.47 | +1.24 | 1.04 | 292.6 | 10 | +0.75 |

## Criteria

### Development period, vix

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 13/49 vs version 3 13/69 (strictly lower needed) |
| 2 | WRONG DIRECTION | reversal (blocked trades safer): blocked near-strike 7/41 vs passing 6/28 |
| 3 | FAIL | 21 complete 60-minute pairs of changed trades: better 7, worse 14, tie 0 |
| 4 | FAIL | in the money at close 4/49 vs version 3 5/69 |
| 5 | PASS | 49 of 69 version 3 trades (need 50 %) |
| 6 | PASS | median initial distance 0.660 vs version 3 0.693 EM (within 0.05) |
| 7 | PASS | near-strike trades per valid day: candidate 13/95..13/95 (0.137..0.137) vs version 3 13/95..13/95 (0.137..0.137) (lower..upper; a trade without a 60-minute reading counts in the upper bound): not higher |

### Reference period, vix (informational: the reference period can only downgrade, by verdict steps 5 and 6)

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 4/31 vs version 3 3/42 (strictly lower needed) |
| 2 | WRONG DIRECTION | reversal (blocked trades safer): blocked near-strike 1/16 vs passing 2/26 |
| 3 | FAIL | 5 complete 60-minute pairs of changed trades: better 0, worse 5, tie 0 |
| 4 | FAIL | in the money at close 3/31 vs version 3 2/42 |
| 5 | PASS | 31 of 42 version 3 trades (need 50 %) |
| 6 | PASS | median initial distance 0.719 vs version 3 0.717 EM (within 0.05) |
| 7 | FAIL | near-strike trades per valid day: candidate 4/51..4/51 (0.078..0.078) vs version 3 3/51..3/51 (0.059..0.059) (lower..upper; a trade without a 60-minute reading counts in the upper bound): higher |

Reference step 5, candidate near-strike rate strictly higher than version 3's (4/31 vs 3/42): downgrade: yes
Reference step 6, criterion 2 not held strictly in the reference period (reversal (blocked trades safer): blocked near-strike 1/16 vs passing 2/26): downgrade: yes

## Verdict

Verdict vix: REJECTED (step 3: candidate near-strike 13/49 strictly higher than version 3's 13/69; blocked trades strictly safer than the passing ones (reversal (blocked trades safer): blocked near-strike 7/41 vs passing 6/28))
Evidence source vix: both (filter: blocked trades safer than the passing ones (reversal (blocked trades safer): blocked near-strike 7/41 vs passing 6/28); replacement quality: 21 complete 60-minute pairs of changed trades, better 7, worse 14, tie 0; replacement exposure C - F (reported, not by itself evidence): near-strike +7, in the money at close +1; added trades 0 (near-strike 0/0))

REJECTED establishes only "keep the version 3 VIX weights at threshold 5"; the evidence source says whether that comes from the filter or from the replacements.

