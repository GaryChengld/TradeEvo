# E005 result

Output of `python scripts/compare-entry-candidate.py --control <v3> --candidate <v4> --cell ... --candidate-entry-start 10:30` on the official runs from clean commit `2a038b6` (2026-12-01), unedited below this note. Before the build `git status --porcelain` was empty (also after it). Runs, in `C:\Workspaces\sharedData\ODTE-SPX\backtest-results`:
- v3: `20261201-151421-2f58074b`
- v4: `20261201-151431-8349f5d7`
- v3-a0.6: `20261201-151440-52a56aef`
- v4-a0.6: `20261201-151446-2fd80012`
- v3-a0.8: `20261201-151453-58e64f73`
- v4-a0.8: `20261201-151502-94f54d8f`
- v3-a1.2: `20261201-151510-fd7bf4ca`
- v4-a1.2: `20261201-151524-e209bc97`

The v3 identity run matches the archived v3 run `20261201-032900-a25a579d` (`scripts/compare-diagnostic-runs.py`: all differences 0, Regression Result PASS).

---


## Checks

| Check | Result | Detail |
|---|---|---|
| same engine commit in all runs | PASS |  |
| all runs from a clean tree | PASS |  |
| same data hash in all runs | PASS |  |
| same pricing hash in all runs | PASS |  |
| run matrix: identity runs without priceScenario, each version and pricing cell exactly once | PASS | control v3, candidate v4, 6 cell files |
| strategy configs equal except version, entryStart, trace, priceScenario | PASS |  |
| entryStart is 10:30 in candidate configs and 10:00 in control configs | PASS |  |
| every trade has netPnl | PASS |  |
| every trade date is in the development or reference period | PASS |  |
| at most one trade per date in every run | PASS |  |
| every candidate trade opens at or after 10:30 | PASS | 0 earlier trades |
| control trades at or after 10:30 are identical in the candidate | PASS | differing dates: [] |
| candidate has no trade on a date without a control trade | PASS | dates: [] |

Checks: PASS

## Development period

### Trade frequency

|  | v3 (control) | v4 (candidate) |
|---|---|---|
| trades | 69 | 67 |
| days with a trade | 69 | 67 |
| matched days (control entry before the candidate start) | 50 |  |
| candidate same side / other side / no trade | 38 / 10 / 2 |  |

Entries by hour: 10h: 57 vs 49, 11h: 3 vs 6, 12h: 6 vs 8, 13h: 1 vs 2, 14h: 2 vs 2

### Initial strike distance

|  | v3 | v4 |
|---|---|---|
| median EM | 0.693 | 0.693 |
| median points | 51.9 | 48.4 |
| median short delta | 0.0903 | 0.0884 |

### Fixed-horizon distances (signed, observed values only)

| Horizon | control observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 69/69 | 0.722 | 52.8 | 67/67 | 0.633 | 46.1 |
| 60 min | 69/69 | 0.699 | 47.9 | 67/67 | 0.643 | 45.6 |
| 120 min | 67/69 | 0.694 | 50.3 | 65/67 | 0.637 | 47.2 |

Near-strike at 60 minutes (distance <= 0.5 EM, observed trades): control 13/69 (18.8 %), candidate 15/67 (22.4 %)

In the money at the close: control 5/69 (7.2 %), candidate 2/67 (3.0 %)

Median close distance EM: control 0.708, candidate 0.665

### Matched days: paired differences candidate - control (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 48 | 19 | 29 | 0 | -0.065 | -7.6 |
| 60 min | 48 | 21 | 27 | 0 | -0.034 | -5.0 |
| 120 min | 48 | 18 | 30 | 0 | -0.061 | -6.4 |
| close distance | 48 | 22 | 26 | 0 | -0.027 | -5.0 |
| close in the money | 48 | 3 | 0 | 45 | n/a | n/a |

### Full horizon (secondary, biased in favour of a later entry)

| Run | horizon breached | median MAE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|
| v3 | 11/69 (15.9 %) | 0.326 | 0.346 | 0.0 |
| v4 | 10/67 (14.9 %) | 0.321 | 0.357 | 0.0 |

## Reference period

### Trade frequency

|  | v3 (control) | v4 (candidate) |
|---|---|---|
| trades | 42 | 39 |
| days with a trade | 42 | 39 |
| matched days (control entry before the candidate start) | 36 |  |
| candidate same side / other side / no trade | 30 / 3 / 3 |  |

Entries by hour: 10h: 40 vs 36, 11h: 1 vs 2, 12h: 1 vs 1

### Initial strike distance

|  | v3 | v4 |
|---|---|---|
| median EM | 0.717 | 0.694 |
| median points | 52.2 | 47.4 |
| median short delta | 0.0943 | 0.0909 |

### Fixed-horizon distances (signed, observed values only)

| Horizon | control observed | median EM | median points | candidate observed | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 42/42 | 0.750 | 54.7 | 39/39 | 0.676 | 46.9 |
| 60 min | 42/42 | 0.743 | 57.6 | 39/39 | 0.812 | 56.0 |
| 120 min | 42/42 | 0.896 | 67.9 | 39/39 | 0.708 | 59.1 |

Near-strike at 60 minutes (distance <= 0.5 EM, observed trades): control 3/42 (7.1 %), candidate 10/39 (25.6 %)

In the money at the close: control 2/42 (4.8 %), candidate 2/39 (5.1 %)

Median close distance EM: control 0.850, candidate 0.744

### Matched days: paired differences candidate - control (complete pairs only)

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 33 | 12 | 21 | 0 | -0.034 | -4.5 |
| 60 min | 33 | 10 | 23 | 0 | -0.113 | -9.8 |
| 120 min | 33 | 7 | 26 | 0 | -0.061 | -6.9 |
| close distance | 33 | 6 | 27 | 0 | -0.089 | -10.0 |
| close in the money | 33 | 1 | 1 | 31 | n/a | n/a |

### Full horizon (secondary, biased in favour of a later entry)

| Run | horizon breached | median MAE EM | median min distance EM | median near-short bars |
|---|---|---|---|---|
| v3 | 4/42 (9.5 %) | 0.170 | 0.522 | 0.0 |
| v4 | 4/39 (10.3 %) | 0.242 | 0.479 | 0.0 |

## Simulated P&L (secondary, never a criterion)

### Development period

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops |
|---|---|---|---|---|---|---|---|
| a=b=0.6 | v3 | 69 | -600.12 | -8.70 | 0.60 | 774.7 | 28 |
| a=b=0.6 | v4 | 67 | -709.87 | -10.60 | 0.52 | 864.1 | 30 |
| a=b=0.8 | v3 | 69 | -472.08 | -6.84 | 0.75 | 887.1 | 26 |
| a=b=0.8 | v4 | 67 | -822.79 | -12.28 | 0.58 | 1050.2 | 28 |
| a=b=1.0 | v3 | 69 | -475.14 | -6.89 | 0.79 | 1058.5 | 26 |
| a=b=1.0 | v4 | 67 | -1012.12 | -15.11 | 0.60 | 1368.8 | 28 |
| a=b=1.2 | v3 | 69 | -424.61 | -6.15 | 0.84 | 1294.2 | 25 |
| a=b=1.2 | v4 | 67 | -1181.31 | -17.63 | 0.62 | 1639.8 | 28 |

### Reference period

| Pricing | Version | Trades | Net | Expectancy | Profit factor | Max drawdown | Stops |
|---|---|---|---|---|---|---|---|
| a=b=0.6 | v3 | 42 | +162.99 | +3.88 | 1.30 | 188.4 | 10 |
| a=b=0.6 | v4 | 39 | -137.14 | -3.52 | 0.79 | 417.0 | 14 |
| a=b=0.8 | v3 | 42 | +460.08 | +10.95 | 1.75 | 221.7 | 9 |
| a=b=0.8 | v4 | 39 | -13.05 | -0.33 | 0.98 | 427.7 | 13 |
| a=b=1.0 | v3 | 42 | +761.32 | +18.13 | 2.10 | 199.1 | 8 |
| a=b=1.0 | v4 | 39 | +50.29 | +1.29 | 1.05 | 506.2 | 13 |
| a=b=1.2 | v3 | 42 | +1121.40 | +26.70 | 2.52 | 229.6 | 7 |
| a=b=1.2 | v4 | 39 | +80.90 | +2.07 | 1.06 | 617.8 | 13 |

## Criteria

### Development period

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 15/67 vs 13/69 |
| 2 | WRONG DIRECTION | better 21, worse 27, tie 0, median EM -0.034, median points -5.0 |
| 3 | PASS | in the money at close 2/67 vs 5/69 |
| 4 | PASS | 67 of 69 control trades |
| 5 | PASS | median initial distance 0.693 vs 0.693 EM |

### Reference period

| Criterion | Result | Detail |
|---|---|---|
| 1 | WRONG DIRECTION | near-strike 10/39 vs 3/42 |
| 2 | WRONG DIRECTION | better 10, worse 23, tie 0, median EM -0.113, median points -9.8 |
| 3 | FAIL | in the money at close 2/39 vs 2/42 |
| 4 | PASS | 39 of 42 control trades |
| 5 | PASS | median initial distance 0.694 vs 0.717 EM |

## Verdict

Reported, not a downgrade: the reference median paired 60-minute difference in points is negative.
Verdict: REJECTED

