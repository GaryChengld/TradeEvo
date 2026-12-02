# D012 result

Output of `python scripts/d012-replacement-diagnostics.py` (control + 6 candidate runs, raw candles) from clean
commit `26f5efc` (2026-12-01), run with `PYTHONIOENCODING=utf-8`, exit code 0, unedited below the line.
`git status --porcelain` was empty before and after the run. No backtest was run; the inputs are the existing runs
in `C:\Workspaces\sharedData\ODTE-SPX\backtest-results` and the raw candles in
`C:\Workspaces\sharedData\ODTE-SPX\rawdata` (2026-04-01 to 2026-11-24 only):

- control (version 3 official): `20261201-032900-a25a579d`
- E005: `20261201-151431-8349f5d7`
- E009 9a: `20261201-171044-0d40a6d8`
- E009 9b: `20261201-171056-15d55131`
- E003a: `20261201-200503-8086435a`
- E003b: `20261201-200516-1c0b8e5b`
- E007: `20261201-210300-a5e1d4ec`

---

# D012 replacement diagnostics

## Inputs

| Run | Family | Run ID | File |
|---|---|---|---|
| control |  | 20261201-032900-a25a579d | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json |
| E005 | E005 | 20261201-151431-8349f5d7 | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-151431-8349f5d7.json |
| E009-9a | E009 | 20261201-171044-0d40a6d8 | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-171044-0d40a6d8.json |
| E009-9b | E009 | 20261201-171056-15d55131 | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-171056-15d55131.json |
| E003a | E003a | 20261201-200503-8086435a | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-200503-8086435a.json |
| E003b | E003b | 20261201-200516-1c0b8e5b | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-200516-1c0b8e5b.json |
| E007 | E007 | 20261201-210300-a5e1d4ec | C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-210300-a5e1d4ec.json |

Raw candles: C:/Workspaces/sharedData/ODTE-SPX/rawdata

Parity summary: 7 runs, 667 trades, 4669 values checked (the port against each run's entry EM, distances at 30/60/120 min, close distance in EM and points and closeOtm; tolerance 1e-09, nulls exactly); strikes checked for 556 candidate trades.

## Checks

| Check | Result | Detail |
|---|---|---|
| parity control (20261201-032900-a25a579d) | PASS | 111 trades, 777 values |
| parity E005 (20261201-151431-8349f5d7) | PASS | 106 trades, 742 values |
| parity E009-9a (20261201-171044-0d40a6d8) | PASS | 109 trades, 763 values |
| parity E009-9b (20261201-171056-15d55131) | PASS | 109 trades, 763 values |
| parity E003a (20261201-200503-8086435a) | PASS | 76 trades, 532 values |
| parity E003b (20261201-200516-1c0b8e5b) | PASS | 76 trades, 532 values |
| parity E007 (20261201-210300-a5e1d4ec) | PASS | 80 trades, 560 values |
| strikes E005 | PASS | 106 trades match the control trace's candidates |
| strikes E009-9a | PASS | 109 trades match the control trace's candidates |
| strikes E009-9b | PASS | 109 trades match the control trace's candidates |
| strikes E003a | PASS | 76 trades match the control trace's candidates |
| strikes E003b | PASS | 76 trades match the control trace's candidates |
| strikes E007 | PASS | 80 trades match the control trace's candidates |
| units E005 | PASS | one trade per day; no candidate entry earlier than version 3's |
| units E009-9a | PASS | one trade per day; no candidate entry earlier than version 3's |
| units E009-9b | PASS | one trade per day; no candidate entry earlier than version 3's |
| units E003a | PASS | one trade per day; no candidate entry earlier than version 3's |
| units E003b | PASS | one trade per day; no candidate entry earlier than version 3's |
| units E007 | PASS | one trade per day; no candidate entry earlier than version 3's |
| cells: same-direction pairs have OR = OO and RO = RR (hypothetical cells) | PASS | 269 same-direction pair records |
| three arms: C - B = (F - B) + (C - F) | PASS | adds up for every experiment and period |
| candidate trace rows at the replacement time | PASS | 0 of 336 pair records without the candidate's trace row |
| unavailable hypothetical cells RO / OR | PASS | RO (hypothetical) 0, OR (hypothetical) 0 of 336 pair records (left out of the contrasts that need them) |

Checks: PASS

## Method notes

- Price paths only: no profit or loss is computed or shown. RO and OR are hypothetical cells (spreads the strategy did not open); their figures describe price paths, not what the strategy should have done.
- Differences are a - b; better = positive (further from the short strike), except the adverse-move contrast where worse = positive. Points and EM are side by side; EM terms use each cell's own entry EM.
- Pooled contrasts: identical replacements collapsed within a date (labels kept), one value per date = the median over the date's distinct replacements; a mixed-direction date is in both direction groups with its own replacements. Per-experiment contrasts use that experiment's pairs (one per date). Development and reference are never combined.
- Classification (rules 1-5 of the D012 plan) applies to the pooled unique-date contrasts at the 60-minute horizon (C: initial distance; adverse move to the 60-minute candle). Rule 1 counts non-tied complete development dates in points. 'Not supported' = development points have a clear direction (rule 2) opposite to the claim, or the median of the non-zero values is 0; a majority the other way without the one-third margin is inconclusive. Leave-one-family-out removes the family's labels from each distinct replacement and drops replacements left without a label. Per-experiment and delay-band tables are descriptive, not classified.
- Delay bands: up to 15 minutes is shown as 5-15, 16-60 as 20-60 (entries are on 5-minute steps).
- The opposite-direction rows 'timing RO - OO' and 'RR - OR' are descriptive (never classified): RR - OO = (RO - OO) + (RR - RO) = (OR - OO) + (RR - OR), all with hypothetical cells.
- Deviation from the plan: the plan reports and excludes an earlier candidate entry; this script fails closed instead (the units check fails, exit 1, no tables). No earlier entries exist in the inputs.

## F. Sample independence

### Replacement units

| Period | pair records per experiment | pair records | distinct replacements | unique dates | dates with same-direction | dates with opposite-direction | Mixed-direction dates |
|---|---|---|---|---|---|---|---|
| Development | E005 48, E009-9a 49, E009-9b 68, E003a 11, E003b 20, E007 21 | 217 | 148 | 68 | 63 | 28 | 23 |
| Reference | E005 33, E009-9a 23, E009-9b 41, E003a 3, E003b 14, E007 5 | 119 | 91 | 41 | 39 | 13 | 11 |

Mixed-direction dates contribute to both direction groups (their own replacements only); the two groups are not independent.

### Overlap matrices (dates shared between experiments; diagonal = the experiment's own count)

Development, replaced:

|  | E005 | E009-9a | E009-9b | E003a | E003b | E007 |
|---|---|---|---|---|---|---|
| E005 | 48 | 30 | 48 | 8 | 17 | 16 |
| E009-9a | 30 | 49 | 49 | 6 | 14 | 13 |
| E009-9b | 48 | 49 | 68 | 11 | 20 | 21 |
| E003a | 8 | 6 | 11 | 11 | 6 | 9 |
| E003b | 17 | 14 | 20 | 6 | 20 | 4 |
| E007 | 16 | 13 | 21 | 9 | 4 | 21 |

Development, removed:

|  | E005 | E009-9a | E009-9b | E003a | E003b | E007 |
|---|---|---|---|---|---|---|
| E005 | 2 | 0 | 0 | 0 | 2 | 0 |
| E009-9a | 0 | 1 | 1 | 0 | 1 | 0 |
| E009-9b | 0 | 1 | 1 | 0 | 1 | 0 |
| E003a | 0 | 0 | 0 | 30 | 0 | 17 |
| E003b | 2 | 1 | 1 | 0 | 14 | 3 |
| E007 | 0 | 0 | 0 | 17 | 3 | 20 |

Development, blocked (replaced + earlier + removed):

|  | E005 | E009-9a | E009-9b | E003a | E003b | E007 |
|---|---|---|---|---|---|---|
| E005 | 50 | 31 | 50 | 29 | 26 | 28 |
| E009-9a | 31 | 50 | 50 | 32 | 23 | 32 |
| E009-9b | 50 | 50 | 69 | 41 | 34 | 41 |
| E003a | 29 | 32 | 41 | 41 | 8 | 37 |
| E003b | 26 | 23 | 34 | 8 | 34 | 8 |
| E007 | 28 | 32 | 41 | 37 | 8 | 41 |

Reference, replaced:

|  | E005 | E009-9a | E009-9b | E003a | E003b | E007 |
|---|---|---|---|---|---|---|
| E005 | 33 | 17 | 33 | 3 | 14 | 4 |
| E009-9a | 17 | 23 | 23 | 2 | 7 | 3 |
| E009-9b | 33 | 23 | 41 | 3 | 14 | 5 |
| E003a | 3 | 2 | 3 | 3 | 1 | 2 |
| E003b | 14 | 7 | 14 | 1 | 14 | 0 |
| E007 | 4 | 3 | 5 | 2 | 0 | 5 |

Reference, removed:

|  | E005 | E009-9a | E009-9b | E003a | E003b | E007 |
|---|---|---|---|---|---|---|
| E005 | 3 | 0 | 0 | 0 | 3 | 0 |
| E009-9a | 0 | 1 | 1 | 0 | 1 | 1 |
| E009-9b | 0 | 1 | 1 | 0 | 1 | 1 |
| E003a | 0 | 0 | 0 | 5 | 0 | 5 |
| E003b | 3 | 1 | 1 | 0 | 21 | 6 |
| E007 | 0 | 1 | 1 | 5 | 6 | 11 |

Reference, blocked (replaced + earlier + removed):

|  | E005 | E009-9a | E009-9b | E003a | E003b | E007 |
|---|---|---|---|---|---|---|
| E005 | 36 | 18 | 36 | 7 | 30 | 12 |
| E009-9a | 18 | 24 | 24 | 4 | 20 | 10 |
| E009-9b | 36 | 24 | 42 | 8 | 35 | 16 |
| E003a | 7 | 4 | 8 | 8 | 1 | 7 |
| E003b | 30 | 20 | 35 | 1 | 35 | 9 |
| E007 | 12 | 10 | 16 | 7 | 9 | 16 |

## E. Three arms per experiment (B = version 3, F = filter only, C = candidate)

Events from the run fields: near-strike at 60 minutes, in the money at the close. C - B = (F - B) + (C - F); replacement exposure = C - F.

### E005

#### E005: Development

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 19 | 48 | 2 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 69 | 13/69 (18.8 %) | 5/69 (7.2 %) |
| F | 19 | 5/19 (26.3 %) | 2/19 (10.5 %) |
| C | 67 | 15/67 (22.4 %) | 2/67 (3.0 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 13 | 5 | 15 | 2 | -8 | 10 | 10 | 0 |
| itm | 5 | 2 | 2 | -3 | -3 | 0 | 0 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 48 | 19 | 29 | 0 | -0.065 | -7.62 |
| 60 min | 48 | 21 | 27 | 0 | -0.034 | -5.00 |
| 120 min | 48 | 18 | 30 | 0 | -0.061 | -6.42 |
| close | 48 | 22 | 26 | 0 | -0.027 | -5.00 |
| close in the money | 48 | 3 | 0 | 45 | n/a | n/a |

#### E005: Reference

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 6 | 33 | 3 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 42 | 3/42 (7.1 %) | 2/42 (4.8 %) |
| F | 6 | 1/6 (16.7 %) | 0/6 (0.0 %) |
| C | 39 | 10/39 (25.6 %) | 2/39 (5.1 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 3 | 1 | 10 | 7 | -2 | 9 | 9 | 0 |
| itm | 2 | 0 | 2 | 0 | -2 | 2 | 2 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 33 | 12 | 21 | 0 | -0.034 | -4.46 |
| 60 min | 33 | 10 | 23 | 0 | -0.113 | -9.76 |
| 120 min | 33 | 7 | 26 | 0 | -0.061 | -6.88 |
| close | 33 | 6 | 27 | 0 | -0.089 | -10.00 |
| close in the money | 33 | 1 | 1 | 31 | n/a | n/a |

### E009-9a

#### E009-9a: Development

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 19 | 49 | 1 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 69 | 13/69 (18.8 %) | 5/69 (7.2 %) |
| F | 19 | 5/19 (26.3 %) | 3/19 (15.8 %) |
| C | 68 | 18/68 (26.5 %) | 5/68 (7.4 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 13 | 5 | 18 | 5 | -8 | 13 | 13 | 0 |
| itm | 5 | 3 | 5 | 0 | -2 | 2 | 2 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 49 | 24 | 25 | 0 | -0.012 | -1.39 |
| 60 min | 49 | 21 | 28 | 0 | -0.033 | -2.24 |
| 120 min | 47 | 18 | 29 | 0 | -0.032 | -2.88 |
| close | 49 | 24 | 25 | 0 | -0.001 | -0.00 |
| close in the money | 49 | 0 | 1 | 48 | n/a | n/a |

#### E009-9a: Reference

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 18 | 23 | 1 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 42 | 3/42 (7.1 %) | 2/42 (4.8 %) |
| F | 18 | 0/18 (0.0 %) | 2/18 (11.1 %) |
| C | 41 | 3/41 (7.3 %) | 2/41 (4.9 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 3 | 0 | 3 | 0 | -3 | 3 | 3 | 0 |
| itm | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 23 | 13 | 10 | 0 | 0.007 | 0.24 |
| 60 min | 23 | 9 | 14 | 0 | -0.013 | -1.53 |
| 120 min | 23 | 9 | 14 | 0 | -0.009 | -1.08 |
| close | 23 | 11 | 12 | 0 | -0.019 | 0.00 |
| close in the money | 23 | 0 | 0 | 23 | n/a | n/a |

### E009-9b

#### E009-9b: Development

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 0 | 68 | 1 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 69 | 13/69 (18.8 %) | 5/69 (7.2 %) |
| F | 0 | 0/0 | 0/0 |
| C | 68 | 19/68 (27.9 %) | 4/68 (5.9 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 13 | 0 | 19 | 6 | -13 | 19 | 19 | 0 |
| itm | 5 | 0 | 4 | -1 | -5 | 4 | 4 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 68 | 29 | 39 | 0 | -0.024 | -2.73 |
| 60 min | 68 | 28 | 40 | 0 | -0.036 | -2.55 |
| 120 min | 66 | 25 | 41 | 0 | -0.033 | -2.98 |
| close | 68 | 34 | 34 | 0 | 0.000 | 0.00 |
| close in the money | 68 | 1 | 1 | 66 | n/a | n/a |

#### E009-9b: Reference

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 0 | 41 | 1 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 42 | 3/42 (7.1 %) | 2/42 (4.8 %) |
| F | 0 | 0/0 | 0/0 |
| C | 41 | 6/41 (14.6 %) | 3/41 (7.3 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 3 | 0 | 6 | 3 | -3 | 6 | 6 | 0 |
| itm | 2 | 0 | 3 | 1 | -2 | 3 | 3 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 41 | 18 | 23 | 0 | -0.009 | -2.82 |
| 60 min | 41 | 19 | 22 | 0 | -0.012 | -1.25 |
| 120 min | 41 | 16 | 25 | 0 | -0.027 | -2.83 |
| close | 41 | 18 | 23 | 0 | -0.019 | -0.00 |
| close in the money | 41 | 0 | 1 | 40 | n/a | n/a |

### E003a

#### E003a: Development

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 28 | 11 | 30 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 69 | 13/69 (18.8 %) | 5/69 (7.2 %) |
| F | 28 | 5/28 (17.9 %) | 3/28 (10.7 %) |
| C | 39 | 9/39 (23.1 %) | 3/39 (7.7 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 13 | 5 | 9 | -4 | -8 | 4 | 4 | 0 |
| itm | 5 | 3 | 3 | -2 | -2 | 0 | 0 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 11 | 4 | 7 | 0 | -0.023 | -5.14 |
| 60 min | 11 | 3 | 8 | 0 | -0.081 | -7.01 |
| 120 min | 10 | 3 | 7 | 0 | -0.057 | -5.59 |
| close | 11 | 6 | 5 | 0 | 0.014 | -3.58 |
| close in the money | 11 | 2 | 0 | 9 | n/a | n/a |

#### E003a: Reference

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 34 | 3 | 5 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 42 | 3/42 (7.1 %) | 2/42 (4.8 %) |
| F | 34 | 2/34 (5.9 %) | 2/34 (5.9 %) |
| C | 37 | 4/37 (10.8 %) | 3/37 (8.1 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 3 | 2 | 4 | 1 | -1 | 2 | 2 | 0 |
| itm | 2 | 2 | 3 | 1 | 0 | 1 | 1 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 3 | 0 | 3 | 0 | -0.417 | -36.26 |
| 60 min | 3 | 0 | 3 | 0 | -0.606 | -47.85 |
| 120 min | 3 | 0 | 3 | 0 | -0.754 | -50.67 |
| close | 3 | 0 | 3 | 0 | -1.243 | -89.42 |
| close in the money | 3 | 0 | 1 | 2 | n/a | n/a |

### E003b

#### E003b: Development

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 35 | 20 | 14 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 69 | 13/69 (18.8 %) | 5/69 (7.2 %) |
| F | 35 | 6/35 (17.1 %) | 2/35 (5.7 %) |
| C | 55 | 15/55 (27.3 %) | 5/55 (9.1 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 13 | 6 | 15 | 2 | -7 | 9 | 9 | 0 |
| itm | 5 | 2 | 5 | 0 | -3 | 3 | 3 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 20 | 6 | 14 | 0 | -0.133 | -11.14 |
| 60 min | 20 | 7 | 13 | 0 | -0.135 | -9.55 |
| 120 min | 18 | 5 | 13 | 0 | -0.096 | -10.30 |
| close | 20 | 6 | 14 | 0 | -0.113 | -10.00 |
| close in the money | 20 | 0 | 3 | 17 | n/a | n/a |

#### E003b: Reference

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 7 | 14 | 21 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 42 | 3/42 (7.1 %) | 2/42 (4.8 %) |
| F | 7 | 1/7 (14.3 %) | 0/7 (0.0 %) |
| C | 21 | 5/21 (23.8 %) | 0/21 (0.0 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 3 | 1 | 5 | 2 | -2 | 4 | 4 | 0 |
| itm | 2 | 0 | 0 | -2 | -2 | 0 | 0 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 14 | 6 | 8 | 0 | -0.012 | -8.07 |
| 60 min | 14 | 6 | 8 | 0 | -0.089 | -14.04 |
| 120 min | 13 | 7 | 6 | 0 | 0.015 | -4.85 |
| close | 14 | 4 | 10 | 0 | -0.108 | -16.47 |
| close in the money | 14 | 0 | 0 | 14 | n/a | n/a |

### E007

#### E007: Development

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 28 | 21 | 20 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 69 | 13/69 (18.8 %) | 5/69 (7.2 %) |
| F | 28 | 6/28 (21.4 %) | 3/28 (10.7 %) |
| C | 49 | 13/49 (26.5 %) | 4/49 (8.2 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 13 | 6 | 13 | 0 | -7 | 7 | 7 | 0 |
| itm | 5 | 3 | 4 | -1 | -2 | 1 | 1 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 21 | 7 | 14 | 0 | -0.111 | -10.29 |
| 60 min | 21 | 7 | 14 | 0 | -0.096 | -9.03 |
| 120 min | 20 | 8 | 12 | 0 | -0.057 | -5.74 |
| close | 21 | 12 | 9 | 0 | 0.162 | 7.70 |
| close in the money | 21 | 2 | 1 | 18 | n/a | n/a |

#### E007: Reference

| identical | replaced | removed | added | earlier |
|---|---|---|---|---|
| 26 | 5 | 11 | 0 | 0 |

| Arm | trades | near-strike at 60 min | in the money at the close |
|---|---|---|---|
| B | 42 | 3/42 (7.1 %) | 2/42 (4.8 %) |
| F | 26 | 2/26 (7.7 %) | 2/26 (7.7 %) |
| C | 31 | 4/31 (12.9 %) | 3/31 (9.7 %) |

Events, C - B = (F - B) + (C - F):

| Event | B | F | C | C - B | F - B | C - F | C - F on replaced days | C - F on added days |
|---|---|---|---|---|---|---|---|---|
| near | 3 | 2 | 4 | 1 | -1 | 2 | 2 | 0 |
| itm | 2 | 2 | 3 | 1 | 0 | 1 | 1 | 0 |

Replacement quality (each replacement against its own version 3 trade, candidate - version 3):

| Metric | complete pairs | better | worse | tie | median EM | median points |
|---|---|---|---|---|---|---|
| 30 min | 5 | 0 | 5 | 0 | -0.355 | -27.70 |
| 60 min | 5 | 0 | 5 | 0 | -0.318 | -30.14 |
| 120 min | 5 | 0 | 5 | 0 | -0.754 | -50.67 |
| close | 5 | 0 | 5 | 0 | -1.243 | -89.42 |
| close in the money | 5 | 0 | 1 | 4 | n/a | n/a |

## Contrasts per experiment (pairs, one per date; descriptive)

### E005: Development

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 38 | 38 | 0 | 38 | 10 | 28 | 0 | -8.97 | -8.97 | 12 | 26 | -0.106 | -0.106 |
| observed RR - OO, same-direction pairs | 60 min | 38 | 38 | 0 | 38 | 13 | 25 | 0 | -6.40 | -6.40 | 14 | 24 | -0.052 | -0.052 |
| observed RR - OO, same-direction pairs | 120 min | 38 | 38 | 0 | 38 | 10 | 28 | 0 | -7.92 | -7.92 | 11 | 27 | -0.083 | -0.083 |
| observed RR - OO, same-direction pairs | close | 38 | 38 | 0 | 31 | 6 | 25 | 7 | -7.50 | -10.00 | 14 | 24 | -0.067 | -0.067 |
| observed RR - OO, opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 6 | 4 | 0 | 15.52 | 15.52 | 7 | 3 | 0.241 | 0.241 |
| observed RR - OO, opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 7 | 3 | 0 | 20.27 | 20.27 | 7 | 3 | 0.327 | 0.327 |
| observed RR - OO, opposite-direction pairs | 120 min | 10 | 10 | 0 | 10 | 7 | 3 | 0 | 25.78 | 25.78 | 7 | 3 | 0.385 | 0.385 |
| observed RR - OO, opposite-direction pairs | close | 10 | 10 | 0 | 10 | 7 | 3 | 0 | 33.67 | 33.67 | 8 | 2 | 0.505 | 0.505 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 38 | 38 | 0 | 38 | 10 | 28 | 0 | -8.97 | -8.97 | 12 | 26 | -0.106 | -0.106 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 38 | 38 | 0 | 38 | 13 | 25 | 0 | -6.40 | -6.40 | 14 | 24 | -0.052 | -0.052 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 38 | 38 | 0 | 38 | 10 | 28 | 0 | -7.92 | -7.92 | 11 | 27 | -0.083 | -0.083 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 38 | 38 | 0 | 31 | 6 | 25 | 7 | -7.50 | -10.00 | 14 | 24 | -0.067 | -0.067 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 6 | 4 | 0 | 2.87 | 2.87 | 6 | 4 | 0.041 | 0.041 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 5 | 5 | 0 | 1.08 | 1.08 | 5 | 5 | 0.015 | 0.015 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 10 | 10 | 0 | 10 | 6 | 4 | 0 | 16.99 | 16.99 | 6 | 4 | 0.236 | 0.236 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 10 | 10 | 0 | 10 | 6 | 4 | 0 | 11.96 | 11.96 | 6 | 4 | 0.166 | 0.166 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 9 | 1 | 0 | 34.10 | 34.10 | 9 | 1 | 0.451 | 0.451 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 7 | 3 | 0 | 34.44 | 34.44 | 7 | 3 | 0.439 | 0.439 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 10 | 10 | 0 | 10 | 7 | 3 | 0 | 44.48 | 44.48 | 7 | 3 | 0.565 | 0.565 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 10 | 10 | 0 | 10 | 8 | 2 | 0 | 61.62 | 61.62 | 8 | 2 | 0.790 | 0.790 |
| C: initial distance RR - OO, all pairs | initial distance | 48 | 48 | 0 | 48 | 9 | 39 | 0 | -3.47 | -3.47 | 14 | 34 | -0.015 | -0.015 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 48 | 48 | 0 | 48 | 21 | 27 | 0 | 2.63 | 2.63 | 21 | 27 | 0.036 | 0.036 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 8 | 2 | 0 | 11.07 | 11.07 | 9 | 1 | 0.181 | 0.181 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 6 | 4 | 0 | 2.24 | 2.24 | 8 | 2 | 0.066 | 0.066 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 10 | 10 | 0 | 10 | 7 | 3 | 0 | 9.95 | 9.95 | 10 | 0 | 0.160 | 0.160 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 10 | 10 | 0 | 8 | 7 | 1 | 2 | 10.00 | 10.00 | 9 | 1 | 0.155 | 0.155 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 1 | 9 | 0 | -21.22 | -21.22 | 1 | 9 | -0.224 | -0.224 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 0 | 10 | 0 | -10.89 | -10.89 | 1 | 9 | -0.100 | -0.100 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 10 | 10 | 0 | 10 | 0 | 10 | 0 | -17.84 | -17.84 | 0 | 10 | -0.182 | -0.182 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 10 | 10 | 0 | 10 | 0 | 10 | 0 | -17.50 | -17.50 | 0 | 10 | -0.181 | -0.181 |

### E005: Reference

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 30 | 30 | 0 | 30 | 8 | 22 | 0 | -4.90 | -4.90 | 10 | 20 | -0.061 | -0.061 |
| observed RR - OO, same-direction pairs | 60 min | 30 | 30 | 0 | 30 | 8 | 22 | 0 | -9.54 | -9.54 | 9 | 21 | -0.108 | -0.108 |
| observed RR - OO, same-direction pairs | 120 min | 30 | 30 | 0 | 30 | 4 | 26 | 0 | -6.55 | -6.55 | 6 | 24 | -0.054 | -0.054 |
| observed RR - OO, same-direction pairs | close | 30 | 30 | 0 | 26 | 1 | 25 | 4 | -10.00 | -10.00 | 5 | 25 | -0.080 | -0.080 |
| observed RR - OO, opposite-direction pairs | 30 min | 3 | 3 | 0 | 3 | 2 | 1 | 0 | 2.23 | 2.23 | 2 | 1 | 0.048 | 0.048 |
| observed RR - OO, opposite-direction pairs | 60 min | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -10.66 | -10.66 | 1 | 2 | -0.146 | -0.146 |
| observed RR - OO, opposite-direction pairs | 120 min | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -21.52 | -21.52 | 1 | 2 | -0.243 | -0.243 |
| observed RR - OO, opposite-direction pairs | close | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -10.90 | -10.90 | 1 | 2 | -0.129 | -0.129 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 30 | 30 | 0 | 30 | 8 | 22 | 0 | -4.90 | -4.90 | 10 | 20 | -0.061 | -0.061 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 30 | 30 | 0 | 30 | 8 | 22 | 0 | -9.54 | -9.54 | 9 | 21 | -0.108 | -0.108 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 30 | 30 | 0 | 30 | 4 | 26 | 0 | -6.55 | -6.55 | 6 | 24 | -0.054 | -0.054 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 30 | 30 | 0 | 26 | 1 | 25 | 4 | -10.00 | -10.00 | 5 | 25 | -0.080 | -0.080 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -30.46 | -30.46 | 1 | 2 | -0.432 | -0.432 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -25.78 | -25.78 | 1 | 2 | -0.349 | -0.349 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -16.48 | -16.48 | 0 | 3 | -0.223 | -0.223 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -10.90 | -10.90 | 1 | 2 | -0.158 | -0.158 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 3 | 3 | 0 | 3 | 3 | 0 | 0 | 18.70 | 18.70 | 3 | 0 | 0.239 | 0.239 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 3 | 3 | 0 | 3 | 2 | 1 | 0 | 9.54 | 9.54 | 2 | 1 | 0.134 | 0.134 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -11.80 | -11.80 | 1 | 2 | -0.166 | -0.166 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -0.90 | -0.90 | 1 | 2 | -0.013 | -0.013 |
| C: initial distance RR - OO, all pairs | initial distance | 33 | 33 | 0 | 33 | 4 | 29 | 0 | -2.89 | -2.89 | 11 | 22 | -0.012 | -0.012 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 33 | 33 | 0 | 33 | 10 | 23 | 0 | 7.94 | 7.94 | 10 | 23 | 0.104 | 0.104 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 3 | 3 | 0 | 3 | 2 | 1 | 0 | 20.52 | 20.52 | 2 | 1 | 0.313 | 0.313 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 3 | 3 | 0 | 3 | 2 | 1 | 0 | 4.96 | 4.96 | 2 | 1 | 0.111 | 0.111 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 3 | 3 | 0 | 3 | 2 | 1 | 0 | 7.13 | 7.13 | 2 | 1 | 0.125 | 0.125 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 3 | 3 | 0 | 2 | 2 | 0 | 1 | 5.00 | 12.50 | 3 | 0 | 0.065 | 0.065 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -30.52 | -30.52 | 0 | 3 | -0.364 | -0.364 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -14.96 | -14.96 | 0 | 3 | -0.163 | -0.163 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -17.13 | -17.13 | 0 | 3 | -0.213 | -0.213 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -15.00 | -15.00 | 0 | 3 | -0.117 | -0.117 |

### E009-9a: Development

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 45 | 45 | 0 | 45 | 20 | 25 | 0 | -1.39 | -1.39 | 22 | 23 | -0.012 | -0.012 |
| observed RR - OO, same-direction pairs | 60 min | 45 | 45 | 0 | 45 | 18 | 27 | 0 | -2.24 | -2.24 | 19 | 26 | -0.033 | -0.033 |
| observed RR - OO, same-direction pairs | 120 min | 43 | 43 | 2 | 43 | 14 | 29 | 0 | -2.88 | -2.88 | 16 | 27 | -0.032 | -0.032 |
| observed RR - OO, same-direction pairs | close | 45 | 45 | 0 | 32 | 10 | 22 | 13 | 0.00 | -5.00 | 22 | 23 | -0.001 | -0.001 |
| observed RR - OO, opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -7.94 | -7.94 | 2 | 2 | -0.094 | -0.094 |
| observed RR - OO, opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -15.29 | -15.29 | 2 | 2 | -0.177 | -0.177 |
| observed RR - OO, opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -5.30 | -5.30 | 2 | 2 | -0.036 | -0.036 |
| observed RR - OO, opposite-direction pairs | close | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -5.03 | -5.03 | 2 | 2 | -0.080 | -0.080 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 45 | 45 | 0 | 45 | 20 | 25 | 0 | -1.39 | -1.39 | 22 | 23 | -0.012 | -0.012 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 45 | 45 | 0 | 45 | 18 | 27 | 0 | -2.24 | -2.24 | 19 | 26 | -0.033 | -0.033 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 43 | 43 | 2 | 43 | 14 | 29 | 0 | -2.88 | -2.88 | 16 | 27 | -0.032 | -0.032 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 45 | 45 | 0 | 32 | 10 | 22 | 13 | 0.00 | -5.00 | 22 | 23 | -0.001 | -0.001 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -5.86 | -5.86 | 2 | 2 | -0.110 | -0.110 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -11.59 | -11.59 | 2 | 2 | -0.211 | -0.211 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -5.90 | -5.90 | 2 | 2 | -0.140 | -0.140 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -4.46 | -4.46 | 2 | 2 | -0.220 | -0.220 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 3 | 1 | 0 | 8.41 | 8.41 | 3 | 1 | 0.114 | 0.114 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -1.21 | -1.21 | 2 | 2 | -0.017 | -0.017 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 10.30 | 10.30 | 2 | 2 | 0.135 | 0.135 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 9.97 | 9.97 | 2 | 2 | 0.093 | 0.093 |
| C: initial distance RR - OO, all pairs | initial distance | 49 | 49 | 0 | 49 | 14 | 35 | 0 | -2.19 | -2.19 | 20 | 29 | -0.009 | -0.009 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 49 | 49 | 0 | 49 | 21 | 28 | 0 | 3.10 | 3.10 | 21 | 28 | 0.039 | 0.039 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 0.73 | 0.73 | 3 | 1 | 0.025 | 0.025 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -1.28 | -1.28 | 2 | 2 | 0.034 | 0.034 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 1.08 | 1.08 | 3 | 1 | 0.105 | 0.105 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 4 | 4 | 0 | 3 | 2 | 1 | 1 | 5.00 | 10.00 | 3 | 1 | 0.075 | 0.075 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 0 | 4 | 0 | -6.49 | -6.49 | 1 | 3 | -0.049 | -0.049 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 0 | 4 | 0 | -10.55 | -10.55 | 1 | 3 | -0.099 | -0.099 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 1 | 3 | 0 | -15.60 | -15.60 | 1 | 3 | -0.170 | -0.170 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 4 | 4 | 0 | 4 | 0 | 4 | 0 | -10.00 | -10.00 | 0 | 4 | -0.100 | -0.100 |

### E009-9a: Reference

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 23 | 23 | 0 | 23 | 12 | 11 | 0 | 0.24 | 0.24 | 13 | 10 | 0.007 | 0.007 |
| observed RR - OO, same-direction pairs | 60 min | 23 | 23 | 0 | 23 | 8 | 15 | 0 | -1.53 | -1.53 | 9 | 14 | -0.013 | -0.013 |
| observed RR - OO, same-direction pairs | 120 min | 23 | 23 | 0 | 23 | 8 | 15 | 0 | -1.08 | -1.08 | 9 | 14 | -0.009 | -0.009 |
| observed RR - OO, same-direction pairs | close | 23 | 23 | 0 | 16 | 5 | 11 | 7 | 0.00 | -5.00 | 11 | 12 | -0.019 | -0.019 |
| observed RR - OO, opposite-direction pairs | 30 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| observed RR - OO, opposite-direction pairs | 60 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| observed RR - OO, opposite-direction pairs | 120 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| observed RR - OO, opposite-direction pairs | close | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 23 | 23 | 0 | 23 | 12 | 11 | 0 | 0.24 | 0.24 | 13 | 10 | 0.007 | 0.007 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 23 | 23 | 0 | 23 | 8 | 15 | 0 | -1.53 | -1.53 | 9 | 14 | -0.013 | -0.013 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 23 | 23 | 0 | 23 | 8 | 15 | 0 | -1.08 | -1.08 | 9 | 14 | -0.009 | -0.009 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 23 | 23 | 0 | 16 | 5 | 11 | 7 | 0.00 | -5.00 | 11 | 12 | -0.019 | -0.019 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| C: initial distance RR - OO, all pairs | initial distance | 23 | 23 | 0 | 23 | 12 | 11 | 0 | 0.32 | 0.32 | 13 | 10 | 0.005 | 0.005 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 23 | 23 | 0 | 23 | 6 | 17 | 0 | 2.69 | 2.69 | 6 | 17 | 0.033 | 0.033 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |

### E009-9b: Development

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 61 | 61 | 0 | 61 | 24 | 37 | 0 | -2.02 | -2.02 | 27 | 34 | -0.017 | -0.017 |
| observed RR - OO, same-direction pairs | 60 min | 61 | 61 | 0 | 61 | 24 | 37 | 0 | -2.34 | -2.34 | 25 | 36 | -0.033 | -0.033 |
| observed RR - OO, same-direction pairs | 120 min | 59 | 59 | 2 | 59 | 20 | 39 | 0 | -2.88 | -2.88 | 22 | 37 | -0.032 | -0.032 |
| observed RR - OO, same-direction pairs | close | 61 | 61 | 0 | 43 | 14 | 29 | 18 | 0.00 | -5.00 | 30 | 31 | -0.000 | -0.000 |
| observed RR - OO, opposite-direction pairs | 30 min | 7 | 7 | 0 | 7 | 2 | 5 | 0 | -11.00 | -11.00 | 2 | 5 | -0.054 | -0.054 |
| observed RR - OO, opposite-direction pairs | 60 min | 7 | 7 | 0 | 7 | 3 | 4 | 0 | -13.01 | -13.01 | 3 | 4 | -0.163 | -0.163 |
| observed RR - OO, opposite-direction pairs | 120 min | 7 | 7 | 0 | 7 | 3 | 4 | 0 | -36.29 | -36.29 | 3 | 4 | -0.481 | -0.481 |
| observed RR - OO, opposite-direction pairs | close | 7 | 7 | 0 | 7 | 4 | 3 | 0 | 9.82 | 9.82 | 4 | 3 | 0.151 | 0.151 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 61 | 61 | 0 | 61 | 24 | 37 | 0 | -2.02 | -2.02 | 27 | 34 | -0.017 | -0.017 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 61 | 61 | 0 | 61 | 24 | 37 | 0 | -2.34 | -2.34 | 25 | 36 | -0.033 | -0.033 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 59 | 59 | 2 | 59 | 20 | 39 | 0 | -2.88 | -2.88 | 22 | 37 | -0.032 | -0.032 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 61 | 61 | 0 | 43 | 14 | 29 | 18 | 0.00 | -5.00 | 30 | 31 | -0.000 | -0.000 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 7 | 7 | 0 | 7 | 2 | 5 | 0 | -19.76 | -19.76 | 2 | 5 | -0.274 | -0.274 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 7 | 7 | 0 | 7 | 2 | 5 | 0 | -18.92 | -18.92 | 2 | 5 | -0.289 | -0.289 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 7 | 7 | 0 | 7 | 2 | 5 | 0 | -41.44 | -41.44 | 2 | 5 | -0.571 | -0.571 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 7 | 7 | 0 | 7 | 3 | 4 | 0 | -20.72 | -20.72 | 3 | 4 | -0.285 | -0.285 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 7 | 7 | 0 | 7 | 6 | 1 | 0 | 10.64 | 10.64 | 6 | 1 | 0.144 | 0.144 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 7 | 7 | 0 | 7 | 3 | 4 | 0 | -9.00 | -9.00 | 3 | 4 | -0.121 | -0.121 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 7 | 7 | 0 | 7 | 3 | 4 | 0 | -22.82 | -22.82 | 3 | 4 | -0.316 | -0.316 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 7 | 7 | 0 | 7 | 4 | 3 | 0 | 14.82 | 14.82 | 4 | 3 | 0.200 | 0.200 |
| C: initial distance RR - OO, all pairs | initial distance | 68 | 68 | 0 | 68 | 20 | 48 | 0 | -1.79 | -1.79 | 29 | 39 | -0.008 | -0.008 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 68 | 68 | 0 | 68 | 28 | 40 | 0 | 3.56 | 3.56 | 28 | 40 | 0.045 | 0.045 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 7 | 7 | 0 | 7 | 5 | 2 | 0 | 12.43 | 12.43 | 6 | 1 | 0.186 | 0.186 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 7 | 7 | 0 | 7 | 4 | 3 | 0 | 4.54 | 4.54 | 5 | 2 | 0.070 | 0.070 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 7 | 7 | 0 | 7 | 5 | 2 | 0 | 12.60 | 12.60 | 6 | 1 | 0.177 | 0.177 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 7 | 7 | 0 | 6 | 5 | 1 | 1 | 5.00 | 7.50 | 6 | 1 | 0.085 | 0.085 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 7 | 7 | 0 | 7 | 0 | 7 | 0 | -16.73 | -16.73 | 1 | 6 | -0.212 | -0.212 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 7 | 7 | 0 | 7 | 0 | 7 | 0 | -8.49 | -8.49 | 1 | 6 | -0.102 | -0.102 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 7 | 7 | 0 | 7 | 1 | 6 | 0 | -18.60 | -18.60 | 1 | 6 | -0.181 | -0.181 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 7 | 7 | 0 | 7 | 0 | 7 | 0 | -10.00 | -10.00 | 0 | 7 | -0.120 | -0.120 |

### E009-9b: Reference

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 39 | 39 | 0 | 39 | 16 | 23 | 0 | -2.82 | -2.82 | 17 | 22 | -0.009 | -0.009 |
| observed RR - OO, same-direction pairs | 60 min | 39 | 39 | 0 | 39 | 17 | 22 | 0 | -1.25 | -1.25 | 18 | 21 | -0.012 | -0.012 |
| observed RR - OO, same-direction pairs | 120 min | 39 | 39 | 0 | 39 | 13 | 26 | 0 | -2.83 | -2.83 | 15 | 24 | -0.027 | -0.027 |
| observed RR - OO, same-direction pairs | close | 39 | 39 | 0 | 25 | 7 | 18 | 14 | 0.00 | -5.00 | 18 | 21 | -0.003 | -0.003 |
| observed RR - OO, opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | 2.11 | 2.11 | 1 | 1 | 0.041 | 0.041 |
| observed RR - OO, opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -2.71 | -2.71 | 1 | 1 | -0.029 | -0.029 |
| observed RR - OO, opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -18.03 | -18.03 | 1 | 1 | -0.248 | -0.248 |
| observed RR - OO, opposite-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -36.36 | -36.36 | 0 | 2 | -0.505 | -0.505 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 39 | 39 | 0 | 39 | 16 | 23 | 0 | -2.82 | -2.82 | 17 | 22 | -0.009 | -0.009 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 39 | 39 | 0 | 39 | 17 | 22 | 0 | -1.25 | -1.25 | 18 | 21 | -0.012 | -0.012 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 39 | 39 | 0 | 39 | 13 | 26 | 0 | -2.83 | -2.83 | 15 | 24 | -0.027 | -0.027 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 39 | 39 | 0 | 25 | 7 | 18 | 14 | 0.00 | -5.00 | 18 | 21 | -0.003 | -0.003 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -14.92 | -14.92 | 0 | 2 | -0.214 | -0.214 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -16.63 | -16.63 | 1 | 1 | -0.240 | -0.240 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -39.44 | -39.44 | 1 | 1 | -0.568 | -0.568 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -48.86 | -48.86 | 0 | 2 | -0.701 | -0.701 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 2 | 0 | 0 | 21.64 | 21.64 | 2 | 0 | 0.304 | 0.304 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 2 | 0 | 0 | 13.71 | 13.71 | 2 | 0 | 0.192 | 0.192 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | 5.88 | 5.88 | 1 | 1 | 0.081 | 0.081 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -21.36 | -21.36 | 0 | 2 | -0.300 | -0.300 |
| C: initial distance RR - OO, all pairs | initial distance | 41 | 41 | 0 | 41 | 18 | 23 | 0 | -0.77 | -0.77 | 22 | 19 | 0.004 | 0.004 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 41 | 41 | 0 | 41 | 16 | 25 | 0 | 2.36 | 2.36 | 16 | 25 | 0.028 | 0.028 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 2 | 0 | 0 | 17.03 | 17.03 | 2 | 0 | 0.254 | 0.254 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 2 | 0 | 0 | 13.92 | 13.92 | 2 | 0 | 0.211 | 0.211 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 2 | 0 | 0 | 21.41 | 21.41 | 2 | 0 | 0.320 | 0.320 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 2 | 2 | 0 | 2 | 2 | 0 | 0 | 12.50 | 12.50 | 2 | 0 | 0.196 | 0.196 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -19.53 | -19.53 | 0 | 2 | -0.263 | -0.263 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -16.42 | -16.42 | 0 | 2 | -0.220 | -0.220 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -23.91 | -23.91 | 0 | 2 | -0.329 | -0.329 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -15.00 | -15.00 | 0 | 2 | -0.205 | -0.205 |

### E003a: Development

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 7 | 7 | 0 | 7 | 1 | 6 | 0 | -5.14 | -5.14 | 1 | 6 | -0.035 | -0.035 |
| observed RR - OO, same-direction pairs | 60 min | 7 | 7 | 0 | 7 | 1 | 6 | 0 | -7.01 | -7.01 | 1 | 6 | -0.081 | -0.081 |
| observed RR - OO, same-direction pairs | 120 min | 6 | 6 | 1 | 6 | 0 | 6 | 0 | -5.59 | -5.59 | 1 | 5 | -0.057 | -0.057 |
| observed RR - OO, same-direction pairs | close | 7 | 7 | 0 | 6 | 2 | 4 | 1 | -5.00 | -5.00 | 3 | 4 | -0.033 | -0.033 |
| observed RR - OO, opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 19.64 | 19.64 | 3 | 1 | 0.384 | 0.384 |
| observed RR - OO, opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 13.08 | 13.08 | 2 | 2 | 0.288 | 0.288 |
| observed RR - OO, opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 25.16 | 25.16 | 2 | 2 | 0.439 | 0.439 |
| observed RR - OO, opposite-direction pairs | close | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 29.97 | 29.97 | 3 | 1 | 0.548 | 0.548 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 7 | 7 | 0 | 7 | 1 | 6 | 0 | -5.14 | -5.14 | 1 | 6 | -0.035 | -0.035 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 7 | 7 | 0 | 7 | 1 | 6 | 0 | -7.01 | -7.01 | 1 | 6 | -0.081 | -0.081 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 6 | 6 | 1 | 6 | 0 | 6 | 0 | -5.59 | -5.59 | 1 | 5 | -0.057 | -0.057 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 7 | 7 | 0 | 6 | 2 | 4 | 1 | -5.00 | -5.00 | 3 | 4 | -0.033 | -0.033 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 3 | 1 | 0 | 29.94 | 29.94 | 3 | 1 | 0.458 | 0.458 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 3 | 1 | 0 | 28.16 | 28.16 | 3 | 1 | 0.420 | 0.420 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 3 | 1 | 0 | 45.75 | 45.75 | 3 | 1 | 0.677 | 0.677 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 4 | 4 | 0 | 4 | 3 | 1 | 0 | 37.47 | 37.47 | 3 | 1 | 0.606 | 0.606 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 4 | 0 | 0 | 30.28 | 30.28 | 4 | 0 | 0.413 | 0.413 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 21.21 | 21.21 | 2 | 2 | 0.291 | 0.291 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 35.06 | 35.06 | 2 | 2 | 0.450 | 0.450 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 39.97 | 39.97 | 2 | 2 | 0.548 | 0.548 |
| C: initial distance RR - OO, all pairs | initial distance | 11 | 11 | 0 | 11 | 1 | 10 | 0 | -5.29 | -5.29 | 1 | 10 | -0.025 | -0.025 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 11 | 11 | 0 | 11 | 3 | 8 | 0 | 3.82 | 3.82 | 3 | 8 | 0.074 | 0.074 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 1 | 3 | 0 | -2.10 | -2.10 | 2 | 2 | -0.011 | -0.011 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | 4.87 | 4.87 | 3 | 1 | 0.077 | 0.077 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 3 | 1 | 0 | 11.77 | 11.77 | 3 | 1 | 0.158 | 0.158 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 4 | 4 | 0 | 4 | 3 | 1 | 0 | 15.00 | 15.00 | 3 | 1 | 0.230 | 0.230 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 4 | 4 | 0 | 4 | 1 | 3 | 0 | -7.20 | -7.20 | 3 | 1 | 0.017 | 0.017 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 4 | 4 | 0 | 4 | 1 | 3 | 0 | -7.37 | -7.37 | 2 | 2 | -0.031 | -0.031 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 4 | 4 | 0 | 4 | 1 | 3 | 0 | -14.27 | -14.27 | 1 | 3 | -0.112 | -0.112 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 4 | 4 | 0 | 4 | 1 | 3 | 0 | -17.50 | -17.50 | 1 | 3 | -0.203 | -0.203 |

### E003a: Reference

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -45.46 | -45.46 | 0 | 2 | -0.554 | -0.554 |
| observed RR - OO, same-direction pairs | 60 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -64.65 | -64.65 | 0 | 2 | -0.825 | -0.825 |
| observed RR - OO, same-direction pairs | 120 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -30.64 | -30.64 | 0 | 2 | -0.453 | -0.453 |
| observed RR - OO, same-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -57.50 | -57.50 | 0 | 2 | -0.788 | -0.788 |
| observed RR - OO, opposite-direction pairs | 30 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -36.26 | -36.26 | 0 | 1 | -0.417 | -0.417 |
| observed RR - OO, opposite-direction pairs | 60 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -47.85 | -47.85 | 0 | 1 | -0.606 | -0.606 |
| observed RR - OO, opposite-direction pairs | 120 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -80.70 | -80.70 | 0 | 1 | -1.164 | -1.164 |
| observed RR - OO, opposite-direction pairs | close | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -89.42 | -89.42 | 0 | 1 | -1.243 | -1.243 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -45.46 | -45.46 | 0 | 2 | -0.554 | -0.554 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -64.65 | -64.65 | 0 | 2 | -0.825 | -0.825 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -30.64 | -30.64 | 0 | 2 | -0.453 | -0.453 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -57.50 | -57.50 | 0 | 2 | -0.788 | -0.788 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -12.18 | -12.18 | 0 | 1 | -0.240 | -0.240 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -19.54 | -19.54 | 0 | 1 | -0.384 | -0.384 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -49.56 | -49.56 | 0 | 1 | -0.975 | -0.975 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -29.42 | -29.42 | 0 | 1 | -0.579 | -0.579 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -30.34 | -30.34 | 0 | 1 | -0.447 | -0.447 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -46.16 | -46.16 | 0 | 1 | -0.681 | -0.681 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -81.84 | -81.84 | 0 | 1 | -1.207 | -1.207 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -119.42 | -119.42 | 0 | 1 | -1.761 | -1.761 |
| C: initial distance RR - OO, all pairs | initial distance | 3 | 3 | 0 | 3 | 1 | 2 | 0 | -1.47 | -1.47 | 1 | 2 | -0.019 | -0.019 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | 27.58 | 27.58 | 0 | 3 | 0.446 | 0.446 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -24.08 | -24.08 | 0 | 1 | -0.177 | -0.177 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -28.31 | -28.31 | 0 | 1 | -0.222 | -0.222 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -31.14 | -31.14 | 0 | 1 | -0.190 | -0.190 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -60.00 | -60.00 | 0 | 1 | -0.665 | -0.665 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -5.92 | -5.92 | 1 | 0 | 0.030 | 0.030 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 1 | 1 | 0 | 1 | 0 | 1 | 0 | -1.69 | -1.69 | 1 | 0 | 0.075 | 0.075 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 1.14 | 1.14 | 1 | 0 | 0.042 | 0.042 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 30.00 | 30.00 | 1 | 0 | 0.518 | 0.518 |

### E003b: Development

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 11 | 11 | 0 | 11 | 2 | 9 | 0 | -16.27 | -16.27 | 2 | 9 | -0.150 | -0.150 |
| observed RR - OO, same-direction pairs | 60 min | 11 | 11 | 0 | 11 | 0 | 11 | 0 | -10.07 | -10.07 | 2 | 9 | -0.142 | -0.142 |
| observed RR - OO, same-direction pairs | 120 min | 10 | 10 | 1 | 10 | 1 | 9 | 0 | -10.30 | -10.30 | 2 | 8 | -0.096 | -0.096 |
| observed RR - OO, same-direction pairs | close | 11 | 11 | 0 | 11 | 1 | 10 | 0 | -10.00 | -10.00 | 1 | 10 | -0.116 | -0.116 |
| observed RR - OO, opposite-direction pairs | 30 min | 9 | 9 | 0 | 9 | 4 | 5 | 0 | -6.20 | -6.20 | 4 | 5 | -0.078 | -0.078 |
| observed RR - OO, opposite-direction pairs | 60 min | 9 | 9 | 0 | 9 | 5 | 4 | 0 | 1.22 | 1.22 | 5 | 4 | 0.026 | 0.026 |
| observed RR - OO, opposite-direction pairs | 120 min | 8 | 8 | 1 | 8 | 3 | 5 | 0 | -7.36 | -7.36 | 3 | 5 | -0.110 | -0.110 |
| observed RR - OO, opposite-direction pairs | close | 9 | 9 | 0 | 9 | 5 | 4 | 0 | 4.82 | 4.82 | 5 | 4 | 0.073 | 0.073 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 11 | 11 | 0 | 11 | 2 | 9 | 0 | -16.27 | -16.27 | 2 | 9 | -0.150 | -0.150 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 11 | 11 | 0 | 11 | 0 | 11 | 0 | -10.07 | -10.07 | 2 | 9 | -0.142 | -0.142 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 10 | 10 | 1 | 10 | 1 | 9 | 0 | -10.30 | -10.30 | 2 | 8 | -0.096 | -0.096 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 11 | 11 | 0 | 11 | 1 | 10 | 0 | -10.00 | -10.00 | 1 | 10 | -0.116 | -0.116 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 9 | 9 | 0 | 9 | 3 | 6 | 0 | -12.60 | -12.60 | 3 | 6 | -0.175 | -0.175 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 9 | 9 | 0 | 9 | 4 | 5 | 0 | -16.82 | -16.82 | 4 | 5 | -0.230 | -0.230 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 8 | 8 | 1 | 8 | 3 | 5 | 0 | -20.25 | -20.25 | 3 | 5 | -0.282 | -0.282 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 9 | 9 | 0 | 9 | 3 | 6 | 0 | -13.56 | -13.56 | 3 | 6 | -0.264 | -0.264 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 9 | 9 | 0 | 9 | 5 | 4 | 0 | 1.48 | 1.48 | 5 | 4 | 0.020 | 0.020 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 9 | 9 | 0 | 9 | 6 | 3 | 0 | 16.98 | 16.98 | 6 | 3 | 0.223 | 0.223 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 9 | 9 | 0 | 9 | 5 | 4 | 0 | 23.96 | 23.96 | 5 | 4 | 0.316 | 0.316 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 9 | 9 | 0 | 9 | 5 | 4 | 0 | 14.82 | 14.82 | 5 | 4 | 0.200 | 0.200 |
| C: initial distance RR - OO, all pairs | initial distance | 20 | 20 | 0 | 20 | 7 | 13 | 0 | -3.09 | -3.09 | 9 | 11 | -0.002 | -0.002 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 20 | 20 | 0 | 20 | 7 | 13 | 0 | 5.50 | 5.50 | 7 | 13 | 0.091 | 0.091 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 9 | 9 | 0 | 9 | 6 | 3 | 0 | 1.47 | 1.47 | 6 | 3 | 0.033 | 0.033 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 9 | 9 | 0 | 9 | 4 | 5 | 0 | -0.22 | -0.22 | 7 | 2 | 0.011 | 0.011 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 8 | 8 | 1 | 8 | 5 | 3 | 0 | 5.85 | 5.85 | 5 | 3 | 0.100 | 0.100 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 9 | 9 | 0 | 6 | 5 | 1 | 3 | 5.00 | 12.50 | 9 | 0 | 0.077 | 0.077 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 9 | 9 | 0 | 9 | 2 | 7 | 0 | -7.52 | -7.52 | 2 | 7 | -0.087 | -0.087 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 9 | 9 | 0 | 9 | 0 | 9 | 0 | -7.43 | -7.43 | 0 | 9 | -0.056 | -0.056 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 8 | 8 | 1 | 8 | 0 | 8 | 0 | -15.12 | -15.12 | 0 | 8 | -0.169 | -0.169 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 9 | 9 | 0 | 9 | 0 | 9 | 0 | -10.00 | -10.00 | 0 | 9 | -0.128 | -0.128 |

### E003b: Reference

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 4 | 4 | 0 | 4 | 0 | 4 | 0 | -6.69 | -6.69 | 0 | 4 | -0.068 | -0.068 |
| observed RR - OO, same-direction pairs | 60 min | 4 | 4 | 0 | 4 | 1 | 3 | 0 | -14.14 | -14.14 | 1 | 3 | -0.174 | -0.174 |
| observed RR - OO, same-direction pairs | 120 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -10.27 | -10.27 | 2 | 2 | -0.118 | -0.118 |
| observed RR - OO, same-direction pairs | close | 4 | 4 | 0 | 3 | 0 | 3 | 1 | -12.50 | -20.00 | 1 | 3 | -0.149 | -0.149 |
| observed RR - OO, opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 4 | 6 | 0 | -10.05 | -10.05 | 6 | 4 | 0.052 | 0.052 |
| observed RR - OO, opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 3 | 7 | 0 | -14.04 | -14.04 | 5 | 5 | -0.049 | -0.049 |
| observed RR - OO, opposite-direction pairs | 120 min | 9 | 9 | 1 | 9 | 3 | 6 | 0 | -4.85 | -4.85 | 5 | 4 | 0.015 | 0.015 |
| observed RR - OO, opposite-direction pairs | close | 10 | 10 | 0 | 10 | 3 | 7 | 0 | -19.33 | -19.33 | 3 | 7 | -0.108 | -0.108 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 4 | 4 | 0 | 4 | 0 | 4 | 0 | -6.69 | -6.69 | 0 | 4 | -0.068 | -0.068 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 4 | 4 | 0 | 4 | 1 | 3 | 0 | -14.14 | -14.14 | 1 | 3 | -0.174 | -0.174 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 4 | 4 | 0 | 4 | 2 | 2 | 0 | -10.27 | -10.27 | 2 | 2 | -0.118 | -0.118 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 4 | 4 | 0 | 3 | 0 | 3 | 1 | -12.50 | -20.00 | 1 | 3 | -0.149 | -0.149 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 5 | 5 | 0 | -0.51 | -0.51 | 5 | 5 | -0.008 | -0.008 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 4 | 6 | 0 | -8.74 | -8.74 | 4 | 6 | -0.139 | -0.139 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 9 | 9 | 1 | 9 | 4 | 5 | 0 | -4.56 | -4.56 | 4 | 5 | -0.072 | -0.072 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 10 | 10 | 0 | 10 | 4 | 6 | 0 | -5.62 | -5.62 | 4 | 6 | -0.140 | -0.140 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 5 | 5 | 0 | -3.14 | -3.14 | 5 | 5 | -0.043 | -0.043 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 6 | 4 | 0 | 4.60 | 4.60 | 6 | 4 | 0.063 | 0.063 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 10 | 10 | 0 | 10 | 7 | 3 | 0 | 12.72 | 12.72 | 7 | 3 | 0.174 | 0.174 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 10 | 10 | 0 | 10 | 4 | 6 | 0 | -0.81 | -0.81 | 4 | 6 | -0.011 | -0.011 |
| C: initial distance RR - OO, all pairs | initial distance | 14 | 14 | 0 | 14 | 3 | 11 | 0 | -3.95 | -3.95 | 6 | 8 | -0.019 | -0.019 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 14 | 14 | 0 | 14 | 6 | 8 | 0 | 3.55 | 3.55 | 5 | 9 | 0.071 | 0.071 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 3 | 7 | 0 | -13.70 | -13.70 | 3 | 7 | -0.067 | -0.067 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 4 | 6 | 0 | -6.16 | -6.16 | 5 | 5 | 0.034 | 0.034 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 9 | 9 | 1 | 9 | 5 | 4 | 0 | 3.88 | 3.88 | 6 | 3 | 0.087 | 0.087 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 10 | 10 | 0 | 9 | 5 | 4 | 1 | 2.50 | 5.00 | 7 | 3 | 0.102 | 0.102 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 10 | 10 | 0 | 10 | 5 | 5 | 0 | -2.04 | -2.04 | 6 | 4 | 0.048 | 0.048 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 10 | 10 | 0 | 10 | 4 | 6 | 0 | -16.80 | -16.80 | 5 | 5 | -0.064 | -0.064 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 9 | 9 | 1 | 9 | 2 | 7 | 0 | -14.71 | -14.71 | 2 | 7 | -0.121 | -0.121 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 10 | 10 | 0 | 10 | 0 | 10 | 0 | -17.50 | -17.50 | 2 | 8 | -0.127 | -0.127 |

### E007: Development

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 6 | 6 | 0 | 6 | 1 | 5 | 0 | -13.28 | -13.28 | 1 | 5 | -0.138 | -0.138 |
| observed RR - OO, same-direction pairs | 60 min | 6 | 6 | 0 | 6 | 1 | 5 | 0 | -9.36 | -9.36 | 1 | 5 | -0.112 | -0.112 |
| observed RR - OO, same-direction pairs | 120 min | 5 | 5 | 1 | 5 | 0 | 5 | 0 | -6.36 | -6.36 | 0 | 5 | -0.057 | -0.057 |
| observed RR - OO, same-direction pairs | close | 6 | 6 | 0 | 6 | 2 | 4 | 0 | -5.00 | -5.00 | 2 | 4 | -0.049 | -0.049 |
| observed RR - OO, opposite-direction pairs | 30 min | 15 | 15 | 0 | 15 | 5 | 10 | 0 | -6.55 | -6.55 | 6 | 9 | -0.018 | -0.018 |
| observed RR - OO, opposite-direction pairs | 60 min | 15 | 15 | 0 | 15 | 6 | 9 | 0 | -7.30 | -7.30 | 6 | 9 | -0.050 | -0.050 |
| observed RR - OO, opposite-direction pairs | 120 min | 15 | 15 | 0 | 15 | 8 | 7 | 0 | 9.29 | 9.29 | 8 | 7 | 0.178 | 0.178 |
| observed RR - OO, opposite-direction pairs | close | 15 | 15 | 0 | 15 | 9 | 6 | 0 | 8.52 | 8.52 | 10 | 5 | 0.322 | 0.322 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 6 | 6 | 0 | 6 | 1 | 5 | 0 | -13.28 | -13.28 | 1 | 5 | -0.138 | -0.138 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 6 | 6 | 0 | 6 | 1 | 5 | 0 | -9.36 | -9.36 | 1 | 5 | -0.112 | -0.112 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 5 | 5 | 1 | 5 | 0 | 5 | 0 | -6.36 | -6.36 | 0 | 5 | -0.057 | -0.057 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 6 | 6 | 0 | 6 | 2 | 4 | 0 | -5.00 | -5.00 | 2 | 4 | -0.049 | -0.049 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 15 | 15 | 0 | 15 | 6 | 9 | 0 | -3.84 | -3.84 | 6 | 9 | -0.052 | -0.052 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 15 | 15 | 0 | 15 | 8 | 7 | 0 | 0.12 | 0.12 | 8 | 7 | 0.002 | 0.002 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 15 | 15 | 0 | 15 | 10 | 5 | 0 | 24.50 | 24.50 | 10 | 5 | 0.349 | 0.349 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 15 | 15 | 0 | 15 | 10 | 5 | 0 | 41.42 | 41.42 | 10 | 5 | 0.632 | 0.632 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 15 | 15 | 0 | 15 | 7 | 8 | 0 | -4.80 | -4.80 | 7 | 8 | -0.061 | -0.061 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 15 | 15 | 0 | 15 | 6 | 9 | 0 | -8.66 | -8.66 | 6 | 9 | -0.119 | -0.119 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 15 | 15 | 0 | 15 | 7 | 8 | 0 | -8.30 | -8.30 | 7 | 8 | -0.115 | -0.115 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 15 | 15 | 0 | 15 | 7 | 8 | 0 | -7.30 | -7.30 | 7 | 8 | -0.102 | -0.102 |
| C: initial distance RR - OO, all pairs | initial distance | 21 | 21 | 0 | 21 | 5 | 16 | 0 | -6.12 | -6.12 | 5 | 16 | -0.063 | -0.063 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 21 | 21 | 0 | 21 | 8 | 13 | 0 | 6.75 | 6.75 | 8 | 13 | 0.092 | 0.092 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 15 | 15 | 0 | 15 | 5 | 10 | 0 | -11.12 | -11.12 | 6 | 9 | -0.059 | -0.059 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 15 | 15 | 0 | 15 | 6 | 9 | 0 | -10.71 | -10.71 | 6 | 9 | -0.016 | -0.016 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 15 | 15 | 0 | 15 | 6 | 9 | 0 | -8.87 | -8.87 | 7 | 8 | -0.023 | -0.023 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 15 | 15 | 0 | 14 | 6 | 8 | 1 | -10.00 | -10.00 | 8 | 7 | 0.013 | 0.013 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 15 | 15 | 0 | 15 | 5 | 10 | 0 | -5.01 | -5.01 | 8 | 7 | 0.002 | 0.002 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 15 | 15 | 0 | 15 | 7 | 8 | 0 | -2.78 | -2.78 | 8 | 7 | 0.024 | 0.024 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 15 | 15 | 0 | 15 | 7 | 8 | 0 | -1.86 | -1.86 | 8 | 7 | 0.009 | 0.009 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 15 | 15 | 0 | 14 | 6 | 8 | 1 | -5.00 | -5.00 | 7 | 8 | -0.027 | -0.027 |

### E007: Reference

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -16.92 | -16.92 | 0 | 3 | -0.113 | -0.113 |
| observed RR - OO, same-direction pairs | 60 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -30.14 | -30.14 | 0 | 3 | -0.221 | -0.221 |
| observed RR - OO, same-direction pairs | 120 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -28.31 | -28.31 | 0 | 3 | -0.213 | -0.213 |
| observed RR - OO, same-direction pairs | close | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -25.00 | -25.00 | 0 | 3 | -0.166 | -0.166 |
| observed RR - OO, opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -31.98 | -31.98 | 0 | 2 | -0.386 | -0.386 |
| observed RR - OO, opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -36.33 | -36.33 | 0 | 2 | -0.462 | -0.462 |
| observed RR - OO, opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -86.43 | -86.43 | 0 | 2 | -1.202 | -1.202 |
| observed RR - OO, opposite-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -127.77 | -127.77 | 0 | 2 | -1.748 | -1.748 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -16.92 | -16.92 | 0 | 3 | -0.113 | -0.113 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -30.14 | -30.14 | 0 | 3 | -0.221 | -0.221 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -28.31 | -28.31 | 0 | 3 | -0.213 | -0.213 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 3 | 3 | 0 | 3 | 0 | 3 | 0 | -25.00 | -25.00 | 0 | 3 | -0.166 | -0.166 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -28.31 | -28.31 | 0 | 2 | -0.433 | -0.433 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -34.07 | -34.07 | 0 | 2 | -0.535 | -0.535 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -77.99 | -77.99 | 0 | 2 | -1.237 | -1.237 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -100.27 | -100.27 | 0 | 2 | -1.495 | -1.495 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -15.65 | -15.65 | 0 | 2 | -0.230 | -0.230 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -18.58 | -18.58 | 1 | 1 | -0.280 | -0.280 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -74.87 | -74.87 | 0 | 2 | -1.058 | -1.058 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -135.27 | -135.27 | 0 | 2 | -1.892 | -1.892 |
| C: initial distance RR - OO, all pairs | initial distance | 5 | 5 | 0 | 5 | 2 | 3 | 0 | -8.78 | -8.78 | 2 | 3 | -0.011 | -0.011 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 5 | 5 | 0 | 5 | 0 | 5 | 0 | 27.57 | 27.57 | 0 | 5 | 0.388 | 0.388 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -3.67 | -3.67 | 1 | 1 | 0.047 | 0.047 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -2.25 | -2.25 | 1 | 1 | 0.073 | 0.073 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -8.44 | -8.44 | 1 | 1 | 0.035 | 0.035 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -27.50 | -27.50 | 1 | 1 | -0.253 | -0.253 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -16.33 | -16.33 | 1 | 1 | -0.156 | -0.156 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 2 | 2 | 0 | 2 | 0 | 2 | 0 | -17.75 | -17.75 | 1 | 1 | -0.182 | -0.182 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 2 | 2 | 0 | 2 | 1 | 1 | 0 | -11.56 | -11.56 | 1 | 1 | -0.144 | -0.144 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 2 | 2 | 0 | 2 | 1 | 1 | 0 | 7.50 | 7.50 | 1 | 1 | 0.144 | 0.144 |

## Pooled contrasts (unique dates)

complete pairs = distinct replacement records with a complete value; dates = unique dates with a complete value.

### Development

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 107 | 63 | 0 | 63 | 24 | 39 | 0 | -3.14 | -3.14 | 26 | 37 | -0.023 | -0.023 |
| observed RR - OO, same-direction pairs | 60 min | 107 | 63 | 0 | 63 | 23 | 40 | 0 | -5.79 | -5.79 | 24 | 39 | -0.048 | -0.048 |
| observed RR - OO, same-direction pairs | 120 min | 103 | 61 | 2 | 61 | 17 | 44 | 0 | -4.59 | -4.59 | 20 | 41 | -0.046 | -0.046 |
| observed RR - OO, same-direction pairs | close | 107 | 63 | 0 | 52 | 16 | 36 | 11 | -5.00 | -5.00 | 28 | 35 | -0.033 | -0.033 |
| observed RR - OO, opposite-direction pairs | 30 min | 41 | 28 | 0 | 28 | 11 | 17 | 0 | -5.47 | -5.47 | 13 | 15 | -0.017 | -0.017 |
| observed RR - OO, opposite-direction pairs | 60 min | 41 | 28 | 0 | 28 | 14 | 14 | 0 | -1.11 | -1.11 | 14 | 14 | 0.009 | 0.009 |
| observed RR - OO, opposite-direction pairs | 120 min | 40 | 27 | 1 | 27 | 14 | 13 | 0 | 9.29 | 9.29 | 14 | 13 | 0.178 | 0.178 |
| observed RR - OO, opposite-direction pairs | close | 41 | 28 | 0 | 28 | 16 | 12 | 0 | 8.11 | 8.11 | 18 | 10 | 0.199 | 0.199 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 107 | 63 | 0 | 63 | 24 | 39 | 0 | -3.14 | -3.14 | 26 | 37 | -0.023 | -0.023 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 107 | 63 | 0 | 63 | 23 | 40 | 0 | -5.79 | -5.79 | 24 | 39 | -0.048 | -0.048 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 103 | 61 | 2 | 61 | 17 | 44 | 0 | -4.59 | -4.59 | 20 | 41 | -0.046 | -0.046 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 107 | 63 | 0 | 52 | 16 | 36 | 11 | -5.00 | -5.00 | 28 | 35 | -0.033 | -0.033 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 41 | 28 | 0 | 28 | 11 | 17 | 0 | -8.37 | -8.37 | 11 | 17 | -0.135 | -0.135 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 41 | 28 | 0 | 28 | 13 | 15 | 0 | -2.00 | -2.00 | 13 | 15 | -0.031 | -0.031 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 40 | 27 | 1 | 27 | 15 | 12 | 0 | 16.72 | 16.72 | 15 | 12 | 0.264 | 0.264 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 41 | 28 | 0 | 28 | 15 | 13 | 0 | 8.14 | 8.14 | 15 | 13 | 0.113 | 0.113 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 41 | 28 | 0 | 28 | 16 | 12 | 0 | 4.21 | 4.21 | 16 | 12 | 0.057 | 0.057 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 41 | 28 | 0 | 28 | 15 | 13 | 0 | 8.76 | 8.76 | 15 | 13 | 0.121 | 0.121 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 41 | 28 | 0 | 28 | 15 | 13 | 0 | 5.53 | 5.53 | 15 | 13 | 0.074 | 0.074 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 41 | 28 | 0 | 28 | 15 | 13 | 0 | 14.21 | 14.21 | 15 | 13 | 0.194 | 0.194 |
| C: initial distance RR - OO, all pairs | initial distance | 148 | 68 | 0 | 68 | 17 | 51 | 0 | -2.89 | -2.89 | 23 | 45 | -0.010 | -0.010 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 148 | 68 | 0 | 68 | 32 | 36 | 0 | 1.63 | 1.63 | 32 | 36 | 0.018 | 0.018 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 41 | 28 | 0 | 28 | 16 | 12 | 0 | 2.37 | 2.37 | 17 | 11 | 0.042 | 0.042 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 41 | 28 | 0 | 28 | 12 | 16 | 0 | -0.69 | -0.69 | 17 | 11 | 0.018 | 0.018 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 40 | 27 | 1 | 27 | 14 | 13 | 0 | 4.59 | 4.59 | 17 | 10 | 0.076 | 0.076 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 41 | 28 | 0 | 26 | 16 | 10 | 2 | 5.00 | 5.00 | 20 | 8 | 0.082 | 0.082 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 41 | 28 | 0 | 28 | 6 | 22 | 0 | -9.60 | -9.60 | 9 | 19 | -0.086 | -0.086 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 41 | 28 | 0 | 28 | 7 | 21 | 0 | -7.95 | -7.95 | 8 | 20 | -0.072 | -0.072 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 40 | 27 | 1 | 27 | 7 | 20 | 0 | -10.72 | -10.72 | 9 | 18 | -0.115 | -0.115 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 41 | 28 | 0 | 27 | 6 | 21 | 1 | -10.00 | -10.00 | 7 | 21 | -0.120 | -0.120 |

### Reference

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 30 min | 74 | 39 | 0 | 39 | 13 | 26 | 0 | -3.06 | -3.06 | 15 | 24 | -0.019 | -0.019 |
| observed RR - OO, same-direction pairs | 60 min | 74 | 39 | 0 | 39 | 13 | 26 | 0 | -6.36 | -6.36 | 14 | 25 | -0.060 | -0.060 |
| observed RR - OO, same-direction pairs | 120 min | 74 | 39 | 0 | 39 | 9 | 30 | 0 | -5.29 | -5.29 | 12 | 27 | -0.044 | -0.044 |
| observed RR - OO, same-direction pairs | close | 74 | 39 | 0 | 32 | 4 | 28 | 7 | -5.00 | -7.50 | 12 | 27 | -0.040 | -0.040 |
| observed RR - OO, opposite-direction pairs | 30 min | 17 | 13 | 0 | 13 | 4 | 9 | 0 | -11.82 | -11.82 | 6 | 7 | -0.045 | -0.045 |
| observed RR - OO, opposite-direction pairs | 60 min | 17 | 13 | 0 | 13 | 4 | 9 | 0 | -14.54 | -14.54 | 6 | 7 | -0.101 | -0.101 |
| observed RR - OO, opposite-direction pairs | 120 min | 16 | 12 | 1 | 12 | 4 | 8 | 0 | -13.18 | -13.18 | 6 | 6 | -0.063 | -0.063 |
| observed RR - OO, opposite-direction pairs | close | 17 | 13 | 0 | 13 | 4 | 9 | 0 | -12.94 | -12.94 | 4 | 9 | -0.143 | -0.143 |
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 74 | 39 | 0 | 39 | 13 | 26 | 0 | -3.06 | -3.06 | 15 | 24 | -0.019 | -0.019 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 74 | 39 | 0 | 39 | 13 | 26 | 0 | -6.36 | -6.36 | 14 | 25 | -0.060 | -0.060 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 74 | 39 | 0 | 39 | 9 | 30 | 0 | -5.29 | -5.29 | 12 | 27 | -0.044 | -0.044 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 74 | 39 | 0 | 32 | 4 | 28 | 7 | -5.00 | -7.50 | 12 | 27 | -0.040 | -0.040 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 30 min | 17 | 13 | 0 | 13 | 5 | 8 | 0 | -3.98 | -3.98 | 5 | 8 | -0.066 | -0.066 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | 17 | 13 | 0 | 13 | 5 | 8 | 0 | -17.12 | -17.12 | 5 | 8 | -0.271 | -0.271 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 120 min | 16 | 12 | 1 | 12 | 4 | 8 | 0 | -10.52 | -10.52 | 4 | 8 | -0.148 | -0.148 |
| direction RR - RO (RO hypothetical), opposite-direction pairs | close | 17 | 13 | 0 | 13 | 5 | 8 | 0 | -10.72 | -10.72 | 5 | 8 | -0.225 | -0.225 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 30 min | 17 | 13 | 0 | 13 | 6 | 7 | 0 | -0.96 | -0.96 | 6 | 7 | -0.013 | -0.013 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | 17 | 13 | 0 | 13 | 7 | 6 | 0 | 3.08 | 3.08 | 7 | 6 | 0.044 | 0.044 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 120 min | 17 | 13 | 0 | 13 | 7 | 6 | 0 | 9.86 | 9.86 | 7 | 6 | 0.136 | 0.136 |
| direction OR - OO (OR hypothetical), opposite-direction pairs | close | 17 | 13 | 0 | 13 | 5 | 8 | 0 | -0.90 | -0.90 | 5 | 8 | -0.013 | -0.013 |
| C: initial distance RR - OO, all pairs | initial distance | 91 | 41 | 0 | 41 | 10 | 31 | 0 | -2.71 | -2.71 | 18 | 23 | -0.010 | -0.010 |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | 91 | 41 | 0 | 41 | 13 | 28 | 0 | 4.52 | 4.52 | 13 | 28 | 0.048 | 0.048 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 17 | 13 | 0 | 13 | 5 | 8 | 0 | -9.55 | -9.55 | 5 | 8 | -0.057 | -0.057 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 17 | 13 | 0 | 13 | 6 | 7 | 0 | -0.41 | -0.41 | 7 | 6 | 0.062 | 0.062 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 16 | 12 | 1 | 12 | 6 | 6 | 0 | 1.80 | 1.80 | 7 | 5 | 0.081 | 0.081 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 17 | 13 | 0 | 12 | 7 | 5 | 1 | 5.00 | 5.00 | 9 | 4 | 0.082 | 0.082 |
| RR - OR (OR hypothetical), opposite-direction pairs | 30 min | 17 | 13 | 0 | 13 | 5 | 8 | 0 | -5.92 | -5.92 | 7 | 6 | 0.030 | 0.030 |
| RR - OR (OR hypothetical), opposite-direction pairs | 60 min | 17 | 13 | 0 | 13 | 4 | 9 | 0 | -14.59 | -14.59 | 6 | 7 | -0.111 | -0.111 |
| RR - OR (OR hypothetical), opposite-direction pairs | 120 min | 16 | 12 | 1 | 12 | 3 | 9 | 0 | -11.80 | -11.80 | 3 | 9 | -0.100 | -0.100 |
| RR - OR (OR hypothetical), opposite-direction pairs | close | 17 | 13 | 0 | 13 | 1 | 12 | 0 | -15.00 | -15.00 | 3 | 10 | -0.117 | -0.117 |

## A. Timing (RO - OO, direction held; RO hypothetical)

Pooled unique dates, repeated from the tables above (RO hypothetical). Same-direction pairs: RO = RR, so this is the observed difference (classified below). Opposite-direction pairs: RR - OO = (RO - OO) + (RR - RO); descriptive, not classified.

### Timing: Development

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 107 | 63 | 0 | 63 | 24 | 39 | 0 | -3.14 | -3.14 | 26 | 37 | -0.023 | -0.023 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 107 | 63 | 0 | 63 | 23 | 40 | 0 | -5.79 | -5.79 | 24 | 39 | -0.048 | -0.048 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 103 | 61 | 2 | 61 | 17 | 44 | 0 | -4.59 | -4.59 | 20 | 41 | -0.046 | -0.046 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 107 | 63 | 0 | 52 | 16 | 36 | 11 | -5.00 | -5.00 | 28 | 35 | -0.033 | -0.033 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 41 | 28 | 0 | 28 | 16 | 12 | 0 | 2.37 | 2.37 | 17 | 11 | 0.042 | 0.042 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 41 | 28 | 0 | 28 | 12 | 16 | 0 | -0.69 | -0.69 | 17 | 11 | 0.018 | 0.018 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 40 | 27 | 1 | 27 | 14 | 13 | 0 | 4.59 | 4.59 | 17 | 10 | 0.076 | 0.076 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 41 | 28 | 0 | 26 | 16 | 10 | 2 | 5.00 | 5.00 | 20 | 8 | 0.082 | 0.082 |

### Timing: Reference

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 74 | 39 | 0 | 39 | 13 | 26 | 0 | -3.06 | -3.06 | 15 | 24 | -0.019 | -0.019 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 74 | 39 | 0 | 39 | 13 | 26 | 0 | -6.36 | -6.36 | 14 | 25 | -0.060 | -0.060 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 74 | 39 | 0 | 39 | 9 | 30 | 0 | -5.29 | -5.29 | 12 | 27 | -0.044 | -0.044 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 74 | 39 | 0 | 32 | 4 | 28 | 7 | -5.00 | -7.50 | 12 | 27 | -0.040 | -0.040 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 30 min | 17 | 13 | 0 | 13 | 5 | 8 | 0 | -9.55 | -9.55 | 5 | 8 | -0.057 | -0.057 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min | 17 | 13 | 0 | 13 | 6 | 7 | 0 | -0.41 | -0.41 | 7 | 6 | 0.062 | 0.062 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | 120 min | 16 | 12 | 1 | 12 | 6 | 6 | 0 | 1.80 | 1.80 | 7 | 5 | 0.081 | 0.081 |
| timing RO - OO (RO hypothetical), opposite-direction pairs | close | 17 | 13 | 0 | 12 | 7 | 5 | 1 | 5.00 | 5.00 | 9 | 4 | 0.082 | 0.082 |

### Timing by delay band (same-direction pairs, RO - OO with RO hypothetical; descriptive)

Delay 5-15 min, Development:

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 54 | 49 | 0 | 49 | 18 | 31 | 0 | -2.02 | -2.02 | 21 | 28 | -0.017 | -0.017 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 54 | 49 | 0 | 49 | 19 | 30 | 0 | -2.24 | -2.24 | 20 | 29 | -0.025 | -0.025 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 51 | 47 | 2 | 47 | 19 | 28 | 0 | -2.02 | -2.02 | 20 | 27 | -0.012 | -0.012 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 54 | 49 | 0 | 32 | 12 | 20 | 17 | 0.00 | -5.00 | 27 | 22 | 0.002 | 0.002 |

Delay 5-15 min, Reference:

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 40 | 36 | 0 | 36 | 14 | 22 | 0 | -2.94 | -2.94 | 15 | 21 | -0.032 | -0.032 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 40 | 36 | 0 | 36 | 14 | 22 | 0 | -2.40 | -2.40 | 15 | 21 | -0.022 | -0.022 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 40 | 36 | 0 | 36 | 14 | 22 | 0 | -1.95 | -1.95 | 15 | 21 | -0.021 | -0.021 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 40 | 36 | 0 | 22 | 6 | 16 | 14 | 0.00 | -5.00 | 17 | 19 | -0.002 | -0.002 |

Delay 20-60 min, Development:

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 48 | 36 | 0 | 36 | 11 | 25 | 0 | -10.75 | -10.75 | 12 | 24 | -0.114 | -0.114 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 48 | 36 | 0 | 36 | 10 | 26 | 0 | -10.55 | -10.55 | 13 | 23 | -0.108 | -0.108 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 48 | 36 | 0 | 36 | 6 | 30 | 0 | -9.28 | -9.28 | 9 | 27 | -0.092 | -0.092 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 48 | 36 | 0 | 34 | 5 | 29 | 2 | -10.00 | -10.00 | 9 | 27 | -0.108 | -0.108 |

Delay 20-60 min, Reference:

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 34 | 29 | 0 | 29 | 6 | 23 | 0 | -6.26 | -6.26 | 8 | 21 | -0.034 | -0.034 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 34 | 29 | 0 | 29 | 7 | 22 | 0 | -12.18 | -12.18 | 8 | 21 | -0.129 | -0.129 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 34 | 29 | 0 | 29 | 3 | 26 | 0 | -7.08 | -7.08 | 6 | 23 | -0.061 | -0.061 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 34 | 29 | 0 | 26 | 1 | 25 | 3 | -10.00 | -10.00 | 5 | 24 | -0.091 | -0.091 |

Delay > 60 min, Development:

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 5 | 3 | 0 | 3 | 0 | 3 | 0 | -16.27 | -16.27 | 0 | 3 | -0.063 | -0.063 |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 5 | 3 | 0 | 3 | 1 | 2 | 0 | -17.26 | -17.26 | 1 | 2 | -0.146 | -0.146 |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 4 | 3 | 0 | 3 | 1 | 2 | 0 | -10.30 | -10.30 | 1 | 2 | -0.080 | -0.080 |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 5 | 3 | 0 | 3 | 1 | 2 | 0 | -32.50 | -32.50 | 1 | 2 | -0.289 | -0.289 |

Delay > 60 min, Reference:

| Contrast | Horizon | complete pairs | dates | incomplete dates | non-tied | better | worse | tie | median pts | median non-zero pts | better EM | worse EM | median EM | median non-zero EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| timing RO - OO (RO hypothetical), same-direction pairs | 30 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| timing RO - OO (RO hypothetical), same-direction pairs | 120 min | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |
| timing RO - OO (RO hypothetical), same-direction pairs | close | 0 | 0 | 0 | 0 | 0 | 0 | 0 | n/a | n/a | 0 | 0 | n/a | n/a |

## D. Counterfactual cells (RO and OR hypothetical)

Unique-date medians of each cell's distance to its short strike (points / EM). OO and RR are the actual trades; RO hypothetical = the original direction at the replacement time, OR hypothetical = the replacement direction at the original time, both from the control trace's candidates. Price paths only.

### same-direction pairs: Development

| Horizon | OO dates | OO pts | OO EM | RO hypothetical dates | RO hypothetical pts | RO hypothetical EM | RR dates | RR pts | RR EM | OR hypothetical dates | OR hypothetical pts | OR hypothetical EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 min | 63 | 53.61 | 0.728 | 63 | 45.46 | 0.656 | 63 | 45.46 | 0.656 | 63 | 53.61 | 0.728 |
| 60 min | 63 | 47.93 | 0.699 | 63 | 47.05 | 0.653 | 63 | 47.05 | 0.653 | 63 | 47.93 | 0.699 |
| 120 min | 61 | 50.32 | 0.694 | 61 | 43.25 | 0.637 | 61 | 43.25 | 0.637 | 61 | 50.32 | 0.694 |
| close | 63 | 47.72 | 0.708 | 63 | 41.15 | 0.628 | 63 | 41.15 | 0.628 | 63 | 47.72 | 0.708 |

### same-direction pairs: Reference

| Horizon | OO dates | OO pts | OO EM | RO hypothetical dates | RO hypothetical pts | RO hypothetical EM | RR dates | RR pts | RR EM | OR hypothetical dates | OR hypothetical pts | OR hypothetical EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 min | 39 | 55.61 | 0.760 | 39 | 51.77 | 0.697 | 39 | 51.77 | 0.697 | 39 | 55.61 | 0.760 |
| 60 min | 39 | 57.93 | 0.746 | 39 | 58.29 | 0.800 | 39 | 58.29 | 0.800 | 39 | 57.93 | 0.746 |
| 120 min | 39 | 68.01 | 0.900 | 39 | 59.08 | 0.776 | 39 | 59.08 | 0.776 | 39 | 68.01 | 0.900 |
| close | 39 | 66.45 | 0.841 | 39 | 56.02 | 0.737 | 39 | 56.02 | 0.737 | 39 | 66.45 | 0.841 |

### opposite-direction pairs: Development

| Horizon | OO dates | OO pts | OO EM | RO hypothetical dates | RO hypothetical pts | RO hypothetical EM | RR dates | RR pts | RR EM | OR hypothetical dates | OR hypothetical pts | OR hypothetical EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 min | 28 | 47.89 | 0.647 | 28 | 47.36 | 0.714 | 28 | 41.24 | 0.585 | 28 | 52.85 | 0.704 |
| 60 min | 28 | 46.49 | 0.616 | 28 | 45.73 | 0.680 | 28 | 42.99 | 0.636 | 28 | 53.13 | 0.731 |
| 120 min | 28 | 47.24 | 0.636 | 27 | 39.01 | 0.558 | 27 | 48.80 | 0.805 | 28 | 52.76 | 0.710 |
| close | 28 | 41.99 | 0.570 | 28 | 38.03 | 0.620 | 28 | 50.32 | 0.707 | 28 | 55.86 | 0.764 |

### opposite-direction pairs: Reference

| Horizon | OO dates | OO pts | OO EM | RO hypothetical dates | RO hypothetical pts | RO hypothetical EM | RR dates | RR pts | RR EM | OR hypothetical dates | OR hypothetical pts | OR hypothetical EM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 min | 13 | 50.48 | 0.676 | 13 | 40.64 | 0.660 | 13 | 35.51 | 0.606 | 13 | 46.45 | 0.663 |
| 60 min | 13 | 45.96 | 0.652 | 13 | 44.82 | 0.770 | 13 | 32.32 | 0.509 | 13 | 52.07 | 0.703 |
| 120 min | 13 | 45.07 | 0.620 | 12 | 46.85 | 0.748 | 12 | 40.99 | 0.600 | 13 | 53.28 | 0.729 |
| close | 13 | 46.47 | 0.655 | 13 | 42.76 | 0.769 | 13 | 33.53 | 0.560 | 13 | 47.24 | 0.650 |

## C. Strikes: initial distance and adverse move

Per record, distance at 60 min = initial distance - adverse move to the 60-minute candle (exact). The rows are unique-date medians (medians do not add up). Actual trades only (OO, RR).

### all pairs: Development

| Measure | dates | median pts | median EM |
|---|---|---|---|
| distance at 60 min RR - OO | 68 | -3.89 | -0.041 |
| initial distance RR - OO | 68 | -2.89 | -0.010 |
| adverse move to 60 min RR - OO | 68 | 1.63 | 0.018 |
| OO initial distance | 68 | 51.94 | 0.695 |
| OO adverse move to 60 min | 68 | 0.27 | 0.004 |
| OO |short delta| | 68 | 0.0903 | n/a |
| RR initial distance | 68 | 49.04 | 0.687 |
| RR adverse move to 60 min | 68 | 0.74 | 0.009 |
| RR |short delta| | 68 | 0.0895 | n/a |

### all pairs: Reference

| Measure | dates | median pts | median EM |
|---|---|---|---|
| distance at 60 min RR - OO | 41 | -6.36 | -0.054 |
| initial distance RR - OO | 41 | -2.71 | -0.010 |
| adverse move to 60 min RR - OO | 41 | 4.52 | 0.048 |
| OO initial distance | 41 | 51.91 | 0.716 |
| OO adverse move to 60 min | 41 | -3.91 | -0.050 |
| OO |short delta| | 41 | 0.0939 | n/a |
| RR initial distance | 41 | 48.79 | 0.692 |
| RR adverse move to 60 min | 41 | -3.59 | -0.059 |
| RR |short delta| | 41 | 0.0891 | n/a |

### same pairs: Development

| Measure | dates | median pts | median EM |
|---|---|---|---|
| distance at 60 min RR - OO | 63 | -5.79 | -0.048 |
| initial distance RR - OO | 63 | -2.07 | -0.006 |
| adverse move to 60 min RR - OO | 63 | 3.60 | 0.039 |
| OO initial distance | 63 | 51.94 | 0.696 |
| OO adverse move to 60 min | 63 | 0.31 | 0.004 |
| OO |short delta| | 63 | 0.0906 | n/a |
| RR initial distance | 63 | 49.94 | 0.687 |
| RR adverse move to 60 min | 63 | 1.49 | 0.019 |
| RR |short delta| | 63 | 0.0890 | n/a |

### same pairs: Reference

| Measure | dates | median pts | median EM |
|---|---|---|---|
| distance at 60 min RR - OO | 39 | -6.36 | -0.060 |
| initial distance RR - OO | 39 | -1.87 | -0.000 |
| adverse move to 60 min RR - OO | 39 | 5.73 | 0.063 |
| OO initial distance | 39 | 51.22 | 0.715 |
| OO adverse move to 60 min | 39 | -4.14 | -0.054 |
| OO |short delta| | 39 | 0.0946 | n/a |
| RR initial distance | 39 | 51.11 | 0.706 |
| RR adverse move to 60 min | 39 | -4.27 | -0.071 |
| RR |short delta| | 39 | 0.0907 | n/a |

### opposite pairs: Development

| Measure | dates | median pts | median EM |
|---|---|---|---|
| distance at 60 min RR - OO | 28 | -1.11 | 0.009 |
| initial distance RR - OO | 28 | -6.65 | -0.045 |
| adverse move to 60 min RR - OO | 28 | -8.47 | -0.119 |
| OO initial distance | 28 | 51.94 | 0.693 |
| OO adverse move to 60 min | 28 | 5.94 | 0.077 |
| OO |short delta| | 28 | 0.0901 | n/a |
| RR initial distance | 28 | 45.97 | 0.652 |
| RR adverse move to 60 min | 28 | 0.26 | 0.003 |
| RR |short delta| | 28 | 0.0870 | n/a |

### opposite pairs: Reference

| Measure | dates | median pts | median EM |
|---|---|---|---|
| distance at 60 min RR - OO | 13 | -14.54 | -0.101 |
| initial distance RR - OO | 13 | -10.52 | -0.067 |
| adverse move to 60 min RR - OO | 13 | 3.52 | 0.049 |
| OO initial distance | 13 | 50.91 | 0.697 |
| OO adverse move to 60 min | 13 | -0.76 | -0.010 |
| OO |short delta| | 13 | 0.0892 | n/a |
| RR initial distance | 13 | 43.29 | 0.642 |
| RR adverse move to 60 min | 13 | 8.01 | 0.126 |
| RR |short delta| | 13 | 0.0823 | n/a |

## B. Direction change between the version 3 entry step and the replacement step

Descriptive. Scores are call/put. Control scores (version 3 weights) at both times and each experiment's own candidate scores at the replacement time. Rules: TRUE/FALSE changes between the two control rows. Facts: value at the original time -> value at the replacement time. SPX move = replacement - original (points; EM of the original entry). Continued = SPX change after the replacement time in the original trade's favourable direction (positive = continued), to the 60-minute candle and to the close, from the actual replacement's path.

### SPX after the replacement time

| Pairs | Period | To | replacements continued | reversed | flat | n/a | dates continued | reversed | flat | n/a | median pts (dates) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| same | Development | 60 min | 49 | 58 | 0 | 0 | 31 | 32 | 0 | 0 | -1.49 |
| same | Development | close | 49 | 58 | 0 | 0 | 28 | 35 | 0 | 0 | -3.02 |
| same | Reference | 60 min | 49 | 25 | 0 | 0 | 26 | 13 | 0 | 0 | 4.27 |
| same | Reference | close | 44 | 29 | 1 | 0 | 24 | 15 | 0 | 0 | 4.34 |
| opposite | Development | 60 min | 21 | 20 | 0 | 0 | 14 | 14 | 0 | 0 | 0.26 |
| opposite | Development | close | 20 | 21 | 0 | 0 | 14 | 14 | 0 | 0 | -4.12 |
| opposite | Reference | 60 min | 10 | 7 | 0 | 0 | 7 | 6 | 0 | 0 | 8.01 |
| opposite | Reference | close | 12 | 5 | 0 | 0 | 8 | 5 | 0 | 0 | 6.04 |

### Rules that changed TRUE/FALSE (distinct replacements)

same-direction, Development: call-vix-rising T->F 9, put-vix-falling F->T 8, call-add-weak T->F 6, put-add-strong F->T 6, call-below-vwap F->T 5, call-vix-rising F->T 5, put-above-vwap T->F 5, put-short-below-wall T->F 5, put-vix-falling T->F 5, call-short-above-wall T->F 3, call-up-exhaustion F->T 3, call-short-above-wall F->T 2, call-add-weak F->T 1, put-add-strong T->F 1, put-down-exhaustion F->T 1, put-short-below-wall F->T 1

same-direction, Reference: call-vix-rising T->F 12, put-vix-falling F->T 12, call-vix-rising F->T 6, put-vix-falling T->F 6, call-add-weak T->F 5, put-add-strong F->T 5, call-add-weak F->T 3, put-add-strong T->F 3, call-below-vwap F->T 2, call-up-exhaustion F->T 2, put-above-vwap T->F 2, put-down-exhaustion F->T 2, call-short-above-wall F->T 1, put-down-exhaustion T->F 1, put-short-below-wall T->F 1

opposite-direction, Development: call-below-vwap T->F 16, put-above-vwap F->T 16, call-below-vwap F->T 15, put-above-vwap T->F 15, call-vix-rising T->F 8, put-vix-falling F->T 8, call-add-weak F->T 6, put-add-strong T->F 6, call-up-exhaustion F->T 5, call-add-weak T->F 4, put-add-strong F->T 4, put-down-exhaustion F->T 4, call-short-above-wall T->F 3, call-vix-rising F->T 3, put-vix-falling T->F 3, call-short-above-wall F->T 2, put-short-below-wall F->T 2

opposite-direction, Reference: call-below-vwap F->T 11, put-above-vwap T->F 11, call-vix-rising F->T 6, put-vix-falling T->F 6, call-below-vwap T->F 5, put-above-vwap F->T 5, call-add-weak F->T 3, call-vix-rising T->F 3, put-add-strong T->F 3, put-vix-falling F->T 3, call-add-weak T->F 1, call-short-above-wall T->F 1, call-up-exhaustion F->T 1, put-add-strong F->T 1

### opposite-direction replacements: Development

| Date | Experiments | Original | Replacement | Delay | control scores original | control scores replacement | candidate scores replacement | rules TRUE/FALSE changed | other rule changes | SPX move pts | SPX move EM | spxVsVwapPct | vixChange | add | gammaRegime | change30mPct | realizedVol30m | continued 60 min pts | continued close pts |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-04-15 | E005 | 10:00 CALL 7030 | 10:30 PUT 6940 | 30 | 5/3 | 3/5 | E005 3/5 | call-vix-rising T->F, call-add-weak T->F, put-vix-falling F->T, put-add-strong F->T | none | 12.02 | 0.159 | 0.043 -> 0.166 | 0.290 -> -0.040 | -273.000 -> 15.000 | positive -> positive | n/a -> 0.172 | n/a -> 0.002 | -5.33 | -30.16 |
| 2026-05-01 | E007 | 10:00 PUT 7210 | 10:35 CALL 7300 | 35 | 3/5 | 5/3 | E007 5/2 | call-below-vwap F->T, put-above-vwap T->F | none | -9.73 | -0.133 | 0.196 -> -0.042 | -0.120 -> -0.320 | 403.000 -> 548.000 | positive -> positive | n/a -> -0.162 | n/a -> 0.002 | 1.05 | -25.23 |
| 2026-05-14 | E005 | 10:00 CALL 7520 | 11:30 PUT 7455 | 90 | 6/2 | 3/5 | E005 3/5 | call-below-vwap T->F, call-vix-rising T->F, put-above-vwap F->T, put-vix-falling F->T | none | 42.19 | 0.521 | -0.123 -> 0.299 | 0.050 -> -0.010 | 769.000 -> 1014.000 | positive -> positive | n/a -> 0.179 | n/a -> 0.001 | 5.41 | 6.02 |
| 2026-05-14 | E009-9b | 10:00 CALL 7520 | 12:05 PUT 7470 | 125 | 6/2 | 3/5 | E009-9b 3/5 | call-below-vwap T->F, call-vix-rising T->F, put-above-vwap F->T, put-vix-falling F->T | none | 50.73 | 0.626 | -0.123 -> 0.343 | 0.050 -> -0.060 | 769.000 -> 1140.000 | positive -> positive | n/a -> 0.101 | n/a -> 0.001 | 12.76 | 14.56 |
| 2026-05-14 | E003b | 10:00 CALL 7520 | 10:20 PUT 7420 | 20 | 6/2 | 3/5 | E003b 1/5 | call-below-vwap T->F, call-vix-rising T->F, put-above-vwap F->T, put-vix-falling F->T | none | 17.08 | 0.211 | -0.123 -> 0.098 | 0.050 -> -0.020 | 769.000 -> 867.000 | positive -> positive | n/a -> 0.055 | n/a -> 0.002 | -24.26 | -19.09 |
| 2026-05-19 | E007 | 10:20 CALL 7395 | 11:25 PUT 7285 | 65 | 5/3 | 5/5 | E007 4/5 | put-down-exhaustion F->T | none | -4.51 | -0.058 | -0.264 -> -0.212 | 0.070 -> 0.080 | -1000.000 -> -1133.000 | positive -> positive | -0.297 -> 0.015 | 0.003 -> 0.002 | -20.51 | -15.06 |
| 2026-05-20 | E007 | 10:00 PUT 7320 | 10:55 CALL 7455 | 55 | 1/5 | 5/5 | E007 5/4 | call-up-exhaustion F->T, call-short-above-wall F->T | none | 27.09 | 0.341 | 0.062 -> 0.321 | -0.170 -> -0.280 | 744.000 -> 1136.000 | positive -> positive | n/a -> 0.266 | n/a -> 0.002 | 18.83 | 26.00 |
| 2026-05-21 | E003b | 10:20 CALL 7450 | 13:50 PUT 7425 | 210 | 6/2 | 3/5 | E003b 1/5 | call-below-vwap T->F, call-add-weak T->F, put-above-vwap F->T, put-add-strong F->T | none | 56.09 | 0.740 | -0.080 -> 0.584 | -0.300 -> -0.780 | -716.000 -> 51.000 | positive -> positive | 0.090 -> 0.277 | 0.004 -> 0.001 | 13.80 | 9.90 |
| 2026-05-22 | E003b | 10:05 CALL 7530 | 11:05 PUT 7440 | 60 | 6/2 | 3/5 | E003b 1/5 | call-below-vwap T->F, call-vix-rising T->F, put-above-vwap F->T, put-vix-falling F->T | none | 5.92 | 0.078 | -0.109 -> 0.029 | 0.210 -> -0.020 | 855.000 -> 77.000 | positive -> positive | -0.133 -> 0.118 | 0.002 -> 0.001 | -7.48 | 12.52 |
| 2026-06-05 | E007 | 10:00 CALL 7545 | 11:15 PUT 7450 | 75 | 5/3 | 5/5 | E007 4/5 | put-down-exhaustion F->T | none | -2.35 | -0.032 | -0.205 -> -0.198 | 0.370 -> 0.300 | -813.000 -> -698.000 | positive -> positive | n/a -> -0.161 | n/a -> 0.001 | 28.88 | 112.73 |
| 2026-06-09 | E003b | 11:15 PUT 7330 | 13:05 CALL 7350 | 110 | 3/5 | 6/4 | E003b 6/2 | call-up-exhaustion F->T, call-add-weak F->T, put-add-strong T->F | none | -90.88 | -1.208 | -0.464 -> -0.699 | 0.860 -> 5.030 | 771.000 -> -19.000 | negative -> negative | -0.149 -> 0.168 | 0.006 -> 0.008 | 41.16 | 89.46 |
| 2026-06-15 | E003a, E007 | 10:05 PUT 7495 | 12:25 CALL 7610 | 140 | 3/5 | 6/4 | E003a 5/3, E007 5/4 | call-up-exhaustion F->T, call-vix-rising F->T, put-vix-falling T->F | none | 28.10 | 0.380 | 0.103 -> 0.333 | -0.010 -> 0.010 | 1285.000 -> 834.000 | positive -> positive | 0.120 -> 0.056 | 0.002 -> 0.001 | -2.82 | -21.62 |
| 2026-06-16 | E005 | 10:05 CALL 7605 | 12:15 PUT 7510 | 130 | 5/3 | 1/5 | E005 1/5 | call-below-vwap T->F, call-short-above-wall T->F, put-above-vwap F->T | none | -10.52 | -0.146 | -0.007 -> 0.017 | -0.200 -> -0.130 | 788.000 -> 347.000 | positive -> positive | -0.050 -> 0.164 | 0.002 -> 0.002 | 10.98 | 35.79 |
| 2026-06-16 | E009-9a, E009-9b | 10:05 CALL 7605 | 12:20 PUT 7510 | 135 | 5/3 | 1/5 | E009-9a 1/5, E009-9b 1/5 | call-below-vwap T->F, call-short-above-wall T->F, put-above-vwap F->T | none | -11.05 | -0.153 | -0.007 -> 0.009 | -0.200 -> -0.240 | 788.000 -> 345.000 | positive -> positive | -0.050 -> 0.194 | 0.002 -> 0.002 | 14.89 | 35.26 |
| 2026-06-16 | E003b | 10:05 CALL 7605 | 10:10 PUT 7510 | 5 | 5/3 | 3/5 | E003b 1/5 | call-below-vwap T->F, put-above-vwap F->T | none | 3.63 | 0.050 | -0.007 -> 0.041 | -0.200 -> -0.210 | 788.000 -> 687.000 | positive -> positive | -0.050 -> 0.046 | 0.002 -> 0.002 | 16.81 | 49.94 |
| 2026-06-22 | E005 | 10:00 PUT 7475 | 10:40 CALL 7530 | 40 | 3/5 | 5/1 | E005 5/1 | call-below-vwap F->T, call-vix-rising F->T, call-add-weak F->T, call-short-above-wall T->F, put-above-vwap T->F, put-vix-falling T->F, put-add-strong T->F | none | -44.00 | -0.574 | 0.107 -> -0.372 | -0.030 -> 0.090 | 197.000 -> -307.000 | positive -> positive | n/a -> -0.586 | n/a -> 0.003 | -3.36 | -11.18 |
| 2026-06-22 | E003a, E007 | 10:00 PUT 7475 | 10:20 CALL 7560 | 20 | 3/5 | 6/2 | E003a 5/1, E007 6/1 | call-below-vwap F->T, call-add-weak F->T, put-above-vwap T->F, put-add-strong T->F | none | -14.17 | -0.185 | 0.107 -> -0.094 | -0.030 -> -0.330 | 197.000 -> -122.000 | positive -> positive | n/a -> -0.145 | n/a -> 0.002 | -43.29 | -41.01 |
| 2026-06-30 | E009-9a, E009-9b | 10:35 PUT 7425 | 11:00 CALL 7505 | 25 | 3/5 | 6/2 | E009-9a 6/2, E009-9b 6/2 | call-below-vwap F->T, call-add-weak F->T, put-above-vwap T->F, put-add-strong T->F | none | -18.76 | -0.254 | 0.256 -> -0.016 | -0.450 -> -0.630 | 10.000 -> -74.000 | positive -> positive | 0.095 -> -0.144 | 0.002 -> 0.002 | 24.61 | 37.78 |
| 2026-06-30 | E003a, E007 | 10:35 PUT 7425 | 10:55 CALL 7505 | 20 | 3/5 | 6/2 | E003a 5/1, E007 6/1 | call-below-vwap F->T, call-add-weak F->T, put-above-vwap T->F, put-add-strong T->F | none | -18.82 | -0.255 | 0.256 -> -0.017 | -0.450 -> -0.600 | 10.000 -> -101.000 | positive -> positive | 0.095 -> -0.133 | 0.002 -> 0.002 | 24.26 | 37.84 |
| 2026-07-01 | E007 | 10:05 PUT 7425 | 11:50 CALL 7550 | 105 | 1/5 | 5/5 | E007 5/4 | call-up-exhaustion F->T, call-short-above-wall F->T | none | 30.32 | 0.400 | 0.207 -> 0.297 | -0.080 -> -0.780 | 598.000 -> 851.000 | positive -> positive | n/a -> -0.007 | n/a -> 0.001 | -0.52 | -28.63 |
| 2026-07-02 | E005, E007 | 10:00 PUT 7485 | 10:30 CALL 7550 | 30 | 3/5 | 5/3 | E005 5/3, E007 5/2 | call-below-vwap F->T, put-above-vwap T->F | none | -27.45 | -0.375 | 0.219 -> -0.189 | -0.190 -> -0.390 | 1260.000 -> 1008.000 | positive -> positive | n/a -> -0.364 | n/a -> 0.003 | -30.91 | -24.30 |
| 2026-07-02 | E003a | 10:00 PUT 7485 | 11:00 CALL 7545 | 60 | 3/5 | 6/2 | E003a 5/1 | call-below-vwap F->T, call-vix-rising F->T, put-above-vwap T->F, put-vix-falling T->F | none | -31.14 | -0.426 | 0.219 -> -0.176 | -0.190 -> 0.140 | 1260.000 -> 797.000 | positive -> positive | n/a -> -0.049 | n/a -> 0.003 | -30.10 | -20.61 |
| 2026-07-06 | E005 | 10:00 CALL 7560 | 10:30 PUT 7475 | 30 | 5/3 | 3/5 | E005 3/5 | call-below-vwap T->F, put-above-vwap F->T | none | 15.34 | 0.207 | -0.045 -> 0.125 | -0.160 -> -0.370 | 355.000 -> 137.000 | positive -> positive | n/a -> 0.204 | n/a -> 0.001 | -8.88 | -11.12 |
| 2026-07-06 | E003b | 10:00 CALL 7560 | 10:10 PUT 7465 | 10 | 5/3 | 3/5 | E003b 1/5 | call-below-vwap T->F, put-above-vwap F->T | none | 4.58 | 0.062 | -0.045 -> 0.018 | -0.160 -> -0.230 | 355.000 -> 87.000 | positive -> positive | n/a -> 0.070 | n/a -> 0.001 | -13.56 | -21.88 |
| 2026-07-07 | E007 | 10:05 CALL 7555 | 11:05 PUT 7445 | 60 | 5/1 | 5/5 | E007 4/5 | put-down-exhaustion F->T, put-short-below-wall F->T | none | -22.25 | -0.309 | -0.128 -> -0.214 | 0.060 -> 0.620 | -49.000 -> -170.000 | positive -> positive | -0.114 -> -0.006 | 0.002 -> 0.001 | -14.00 | -14.50 |
| 2026-07-08 | E007 | 10:30 CALL 7505 | 11:55 PUT 7380 | 85 | 5/1 | 5/5 | E007 4/5 | put-down-exhaustion F->T, put-short-below-wall F->T | none | -28.42 | -0.378 | -0.089 -> -0.290 | 0.040 -> 0.900 | -1246.000 -> -1436.000 | positive -> positive | -0.120 -> 0.030 | 0.002 -> 0.001 | -40.99 | -52.68 |
| 2026-07-09 | E007 | 10:00 PUT 7460 | 10:10 CALL 7555 | 10 | 3/5 | 5/3 | E007 5/2 | call-below-vwap F->T, put-above-vwap T->F | none | -6.52 | -0.086 | 0.039 -> -0.050 | -0.150 -> -0.280 | 346.000 -> 373.000 | positive -> positive | n/a -> -0.006 | n/a -> 0.002 | 14.65 | 36.34 |
| 2026-07-13 | E009-9a, E009-9b | 10:00 PUT 7510 | 10:10 CALL 7600 | 10 | 3/5 | 5/3 | E009-9a 5/3, E009-9b 5/3 | call-below-vwap F->T, put-above-vwap T->F | none | -8.33 | -0.112 | 0.089 -> -0.022 | -0.170 -> -0.130 | 590.000 -> 352.000 | positive -> positive | n/a -> -0.061 | n/a -> 0.002 | -5.12 | -38.09 |
| 2026-07-13 | E007 | 10:00 PUT 7510 | 10:05 CALL 7600 | 5 | 3/5 | 5/3 | E007 5/2 | call-below-vwap F->T, put-above-vwap T->F | none | -8.52 | -0.115 | 0.089 -> -0.028 | -0.170 -> -0.130 | 590.000 -> 439.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -3.30 | -37.90 |
| 2026-07-15 | E005 | 10:00 CALL 7615 | 10:30 PUT 7525 | 30 | 5/3 | 3/5 | E005 3/5 | call-below-vwap T->F, put-above-vwap F->T | none | 1.76 | 0.024 | -0.017 -> 0.005 | -0.040 -> -0.190 | 939.000 -> 927.000 | positive -> positive | n/a -> 0.023 | n/a -> 0.003 | 9.86 | -0.56 |
| 2026-07-15 | E009-9b | 10:00 CALL 7615 | 10:15 PUT 7520 | 15 | 5/3 | 3/5 | E009-9b 3/5 | call-below-vwap T->F, put-above-vwap F->T | none | 2.90 | 0.039 | -0.017 -> 0.010 | -0.040 -> -0.110 | 939.000 -> 917.000 | positive -> positive | n/a -> 0.036 | n/a -> 0.002 | 16.10 | 0.58 |
| 2026-07-15 | E003b | 10:00 CALL 7615 | 10:10 PUT 7525 | 10 | 5/3 | 3/5 | E003b 1/5 | call-below-vwap T->F, put-above-vwap F->T | none | 6.94 | 0.094 | -0.017 -> 0.065 | -0.040 -> -0.020 | 939.000 -> 917.000 | positive -> positive | n/a -> 0.036 | n/a -> 0.002 | 10.44 | 4.62 |
| 2026-07-21 | E005 | 10:00 CALL 7535 | 10:30 PUT 7435 | 30 | 5/1 | 1/5 | E005 1/5 | call-below-vwap T->F, call-vix-rising T->F, call-add-weak T->F, put-above-vwap F->T, put-vix-falling F->T, put-add-strong F->T | none | 15.17 | 0.187 | -0.020 -> 0.170 | 0.140 -> -0.210 | -20.000 -> 211.000 | positive -> positive | n/a -> 0.203 | n/a -> 0.001 | -10.92 | -15.39 |
| 2026-07-21 | E009-9a, E009-9b | 10:00 CALL 7535 | 10:20 PUT 7425 | 20 | 5/1 | 1/5 | E009-9a 1/5, E009-9b 1/5 | call-below-vwap T->F, call-vix-rising T->F, call-add-weak T->F, put-above-vwap F->T, put-vix-falling F->T, put-add-strong F->T | none | 6.68 | 0.082 | -0.020 -> 0.069 | 0.140 -> -0.090 | -20.000 -> 195.000 | positive -> positive | n/a -> 0.139 | n/a -> 0.001 | -14.51 | -23.88 |
| 2026-08-03 | E007 | 10:30 PUT 7520 | 12:15 CALL 7620 | 105 | 3/5 | 5/5 | E007 5/4 | call-up-exhaustion F->T | none | 14.68 | 0.210 | 0.197 -> 0.216 | -0.100 -> -0.370 | 1264.000 -> 995.000 | positive -> positive | 0.114 -> 0.042 | 0.001 -> 0.001 | 5.24 | 16.06 |
| 2026-08-05 | E003b | 10:05 CALL 7835 | 10:10 PUT 7730 | 5 | 6/2 | 3/5 | E003b 1/5 | call-below-vwap T->F, call-vix-rising T->F, put-above-vwap F->T, put-vix-falling F->T | none | 3.48 | 0.043 | -0.034 -> 0.010 | 0.240 -> -0.110 | 113.000 -> 90.000 | positive -> positive | -0.068 -> -0.064 | 0.002 -> 0.002 | 24.02 | 61.31 |
| 2026-08-11 | E007 | 10:00 PUT 7705 | 10:25 CALL 7800 | 25 | 3/5 | 5/3 | E007 5/2 | call-below-vwap F->T, put-above-vwap T->F | none | -2.82 | -0.039 | 0.028 -> -0.019 | -0.010 -> -0.090 | 757.000 -> 447.000 | positive -> positive | n/a -> 0.051 | n/a -> 0.001 | -8.22 | -28.55 |
| 2026-08-18 | E003b | 10:05 PUT 7655 | 10:15 CALL 7745 | 10 | 3/5 | 5/3 | E003b 5/1 | call-below-vwap F->T, put-above-vwap T->F | none | -8.38 | -0.114 | 0.035 -> -0.067 | 0.010 -> 0.020 | -291.000 -> -327.000 | positive -> positive | 0.058 -> -0.084 | 0.001 -> 0.001 | -3.81 | -8.82 |
| 2026-08-24 | E005 | 10:00 PUT 7600 | 10:30 CALL 7690 | 30 | 3/5 | 5/3 | E005 5/3 | call-below-vwap F->T, put-above-vwap T->F | none | -4.09 | -0.055 | 0.046 -> -0.005 | 0.180 -> 0.070 | 439.000 -> 456.000 | negative -> negative | n/a -> -0.053 | n/a -> 0.001 | 7.71 | 5.19 |
| 2026-08-24 | E009-9b | 10:00 PUT 7600 | 10:10 CALL 7690 | 10 | 3/5 | 5/3 | E009-9b 5/3 | call-below-vwap F->T, put-above-vwap T->F | none | -5.05 | -0.068 | 0.046 -> -0.022 | 0.180 -> 0.060 | 439.000 -> 411.000 | negative -> negative | n/a -> -0.052 | n/a -> 0.002 | 1.80 | 6.15 |
| 2026-08-26 | E005 | 10:00 PUT 7635 | 10:40 CALL 7715 | 40 | 3/7 | 6/4 | E005 6/4 | call-below-vwap F->T, call-add-weak F->T, put-above-vwap T->F, put-add-strong T->F | none | -15.91 | -0.220 | 0.139 -> -0.070 | -0.200 -> -0.200 | 179.000 -> -9.000 | positive -> positive | n/a -> -0.174 | n/a -> 0.001 | 1.60 | 4.67 |

### opposite-direction replacements: Reference

| Date | Experiments | Original | Replacement | Delay | control scores original | control scores replacement | candidate scores replacement | rules TRUE/FALSE changed | other rule changes | SPX move pts | SPX move EM | spxVsVwapPct | vixChange | add | gammaRegime | change30mPct | realizedVol30m | continued 60 min pts | continued close pts |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-09-01 | E003b | 10:00 PUT 7585 | 12:50 CALL 7665 | 170 | 2/6 | 5/3 | E003b 5/1 | call-below-vwap F->T, call-vix-rising F->T, put-above-vwap T->F, put-vix-falling T->F | none | 0.18 | 0.002 | 0.011 -> -0.144 | -0.140 -> 0.020 | -702.000 -> -1028.000 | positive -> positive | n/a -> -0.137 | n/a -> 0.002 | -3.59 | -4.80 |
| 2026-09-03 | E003b | 10:00 CALL 7755 | 11:00 PUT 7665 | 60 | 5/3 | 3/5 | E003b 1/5 | call-below-vwap T->F, put-above-vwap F->T | none | -2.21 | -0.032 | -0.018 -> 0.044 | -0.070 -> -0.050 | 676.000 -> 420.000 | positive -> positive | n/a -> 0.072 | n/a -> 0.002 | -40.42 | -38.67 |
| 2026-09-09 | E003b | 10:00 PUT 7605 | 10:35 CALL 7695 | 35 | 2/6 | 5/3 | E003b 5/1 | call-below-vwap F->T, call-vix-rising F->T, put-above-vwap T->F, put-vix-falling T->F | none | -7.25 | -0.097 | 0.044 -> -0.022 | -0.030 -> 0.030 | -965.000 -> -1003.000 | positive -> positive | n/a -> -0.054 | n/a -> 0.002 | -13.94 | -12.61 |
| 2026-09-16 | E005 | 10:00 PUT 7555 | 10:35 CALL 7650 | 35 | 3/5 | 5/3 | E005 5/3 | call-below-vwap F->T, put-above-vwap T->F | none | -11.45 | -0.146 | 0.121 -> -0.034 | 0.240 -> 0.150 | 602.000 -> 361.000 | negative -> negative | n/a -> -0.081 | n/a -> 0.001 | 10.30 | -50.78 |
| 2026-09-21 | E003a, E007 | 10:15 PUT 7660 | 12:55 CALL 7780 | 160 | 3/5 | 6/4 | E003a 5/3, E007 5/4 | call-up-exhaustion F->T, call-vix-rising F->T, put-vix-falling T->F | none | 43.25 | 0.638 | 0.118 -> 0.394 | -0.010 -> 0.260 | 388.000 -> 576.000 | positive -> positive | 0.128 -> 0.066 | 0.001 -> 0.001 | 8.01 | 12.95 |
| 2026-09-22 | E003b | 10:00 CALL 7810 | 13:55 PUT 7745 | 235 | 6/2 | 1/5 | E003b 1/5 | call-below-vwap T->F, call-vix-rising T->F, call-short-above-wall T->F, put-above-vwap F->T, put-vix-falling F->T | none | 2.10 | 0.030 | -0.095 -> 0.044 | 0.080 -> -0.400 | 512.000 -> 92.000 | positive -> positive | n/a -> 0.108 | n/a -> 0.001 | -0.19 | 6.04 |
| 2026-09-24 | E003b | 10:00 PUT 7630 | 11:15 CALL 7705 | 75 | 2/6 | 5/3 | E003b 5/1 | call-below-vwap F->T, call-vix-rising F->T, put-above-vwap T->F, put-vix-falling T->F | none | -20.52 | -0.281 | 0.105 -> -0.211 | -0.200 -> 0.050 | -625.000 -> -1325.000 | positive -> positive | n/a -> -0.246 | n/a -> 0.001 | 8.29 | 40.98 |
| 2026-09-25 | E005 | 10:00 PUT 7675 | 10:30 CALL 7750 | 30 | 4/6 | 7/3 | E005 7/3 | call-below-vwap F->T, call-add-weak F->T, put-above-vwap T->F, put-add-strong T->F | none | -23.32 | -0.328 | 0.039 -> -0.149 | 0.080 -> 0.670 | 99.000 -> -196.000 | positive -> positive | n/a -> -0.302 | n/a -> 0.003 | 13.78 | 39.26 |
| 2026-09-25 | E009-9b | 10:00 PUT 7675 | 10:10 CALL 7750 | 10 | 4/6 | 6/4 | E009-9b 6/4 | call-below-vwap F->T, call-vix-rising T->F, call-add-weak F->T, put-above-vwap T->F, put-vix-falling F->T, put-add-strong T->F | none | -20.88 | -0.294 | 0.039 -> -0.180 | 0.080 -> -0.010 | 99.000 -> -393.000 | positive -> positive | n/a -> -0.274 | n/a -> 0.003 | 15.22 | 36.82 |
| 2026-09-25 | E003b | 10:00 PUT 7675 | 10:05 CALL 7750 | 5 | 4/6 | 7/3 | E003b 5/1 | call-below-vwap F->T, call-add-weak F->T, put-above-vwap T->F, put-add-strong T->F | none | -21.22 | -0.298 | 0.039 -> -0.217 | 0.080 -> 0.060 | 99.000 -> -429.000 | positive -> positive | n/a -> -0.262 | n/a -> 0.003 | 18.04 | 37.16 |
| 2026-10-06 | E003b | 10:25 CALL 7865 | 11:55 PUT 7800 | 90 | 6/2 | 3/5 | E003b 1/5 | call-below-vwap T->F, call-vix-rising T->F, put-above-vwap F->T, put-vix-falling F->T | none | 16.55 | 0.234 | -0.011 -> 0.151 | 0.170 -> -0.010 | 610.000 -> 1243.000 | positive -> positive | 0.025 -> -0.035 | 0.001 -> 0.000 | 11.02 | 21.03 |
| 2026-10-08 | E003b | 10:00 PUT 7730 | 11:35 CALL 7810 | 95 | 4/6 | 7/3 | E003b 5/1 | call-below-vwap F->T, call-vix-rising F->T, put-above-vwap T->F, put-vix-falling T->F | none | -10.47 | -0.143 | 0.035 -> -0.142 | -0.020 -> 0.040 | -126.000 -> -957.000 | positive -> positive | n/a -> -0.126 | n/a -> 0.001 | 10.90 | -5.08 |
| 2026-10-12 | E003b | 10:00 CALL 7860 | 11:20 PUT 7765 | 80 | 6/4 | 3/7 | E003b 1/5 | call-below-vwap T->F, call-add-weak T->F, put-above-vwap F->T, put-add-strong F->T | none | -3.13 | -0.043 | -0.031 -> 0.000 | -0.040 -> -0.220 | -224.000 -> 192.000 | positive -> positive | n/a -> 0.056 | n/a -> 0.000 | -5.07 | 2.95 |
| 2026-10-13 | E005 | 10:00 PUT 7755 | 10:30 CALL 7845 | 30 | 4/6 | 6/4 | E005 6/4 | call-below-vwap F->T, put-above-vwap T->F | none | -7.10 | -0.099 | 0.037 -> -0.040 | -0.160 -> -0.100 | -158.000 -> -271.000 | positive -> positive | n/a -> -0.091 | n/a -> 0.001 | -12.74 | 3.74 |
| 2026-10-13 | E009-9b | 10:00 PUT 7755 | 10:10 CALL 7845 | 10 | 4/6 | 6/4 | E009-9b 6/4 | call-below-vwap F->T, put-above-vwap T->F | none | -9.85 | -0.137 | 0.037 -> -0.082 | -0.160 -> -0.160 | -158.000 -> -411.000 | positive -> positive | n/a -> -0.190 | n/a -> 0.001 | -4.14 | 6.49 |
| 2026-10-13 | E003b | 10:00 PUT 7755 | 11:50 CALL 7825 | 110 | 4/6 | 7/3 | E003b 5/1 | call-below-vwap F->T, call-vix-rising F->T, put-above-vwap T->F, put-vix-falling T->F | none | -19.95 | -0.278 | 0.037 -> -0.158 | -0.160 -> 0.050 | -158.000 -> -326.000 | positive -> positive | n/a -> -0.108 | n/a -> 0.001 | 16.32 | 16.59 |
| 2026-10-16 | E007 | 10:00 CALL 7785 | 10:40 PUT 7700 | 40 | 5/3 | 3/5 | E007 2/5 | call-below-vwap T->F, put-above-vwap F->T | none | 7.25 | 0.097 | -0.074 -> 0.054 | 0.120 -> 0.230 | 1012.000 -> 906.000 | mixed -> mixed | n/a -> 0.135 | n/a -> 0.001 | 26.81 | 88.07 |

### same-direction replacements: Development

| Date | Experiments | Original | Replacement | Delay | control scores original | control scores replacement | candidate scores replacement | rules TRUE/FALSE changed | other rule changes | SPX move pts | SPX move EM | spxVsVwapPct | vixChange | add | gammaRegime | change30mPct | realizedVol30m | continued 60 min pts | continued close pts |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-04-09 | E005 | 10:10 CALL 6840 | 10:30 CALL 6830 | 20 | 5/1 | 5/1 | E005 5/1 | none | none | -8.90 | -0.105 | -0.037 -> -0.117 | -0.170 -> -0.150 | -21.000 -> -321.000 | negative -> negative | -0.024 -> -0.170 | 0.001 -> 0.001 | -18.66 | -59.49 |
| 2026-04-09 | E009-9a, E009-9b | 10:10 CALL 6840 | 10:15 CALL 6835 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | -2.78 | -0.033 | -0.037 -> -0.073 | -0.170 -> -0.240 | -21.000 -> -254.000 | negative -> negative | -0.024 -> -0.133 | 0.001 -> 0.001 | -10.38 | -53.37 |
| 2026-04-13 | E005 | 10:05 PUT 6745 | 10:30 PUT 6750 | 25 | 1/5 | 1/5 | E005 1/5 | none | none | 1.23 | 0.015 | 0.148 -> 0.129 | -0.210 -> -0.370 | -604.000 -> -378.000 | negative -> negative | n/a -> -0.018 | n/a -> 0.001 | 0.77 | 67.37 |
| 2026-04-13 | E009-9a, E009-9b | 10:05 PUT 6745 | 10:10 PUT 6745 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 0.26 | 0.003 | 0.148 -> 0.138 | -0.210 -> -0.190 | -604.000 -> -544.000 | negative -> negative | n/a -> 0.321 | n/a -> 0.003 | 5.46 | 68.34 |
| 2026-04-15 | E009-9b, E003a, E003b, E007 | 10:00 CALL 7030 | 10:05 CALL 7025 | 5 | 5/3 | 7/1 | E009-9b 7/1, E003a 6/0, E003b 5/1, E007 6/1 | call-below-vwap F->T, put-above-vwap T->F | none | -4.18 | -0.055 | 0.043 -> -0.017 | 0.290 -> 0.160 | -273.000 -> -273.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -16.32 | -46.36 |
| 2026-04-16 | E009-9a, E009-9b | 10:40 CALL 7070 | 10:45 CALL 7070 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | 4.45 | 0.058 | -0.078 -> -0.013 | 0.790 -> 0.810 | -110.000 -> -83.000 | positive -> positive | -0.081 -> -0.021 | 0.001 -> 0.001 | -18.59 | -22.21 |
| 2026-04-20 | E005 | 10:20 CALL 7170 | 10:30 CALL 7170 | 10 | 5/1 | 5/1 | E005 5/1 | none | none | -1.92 | -0.024 | -0.002 -> -0.031 | 0.100 -> 0.240 | 428.000 -> 370.000 | mixed -> mixed | 0.074 -> -0.123 | 0.002 -> 0.001 | 5.46 | 3.69 |
| 2026-04-20 | E009-9a, E009-9b | 10:20 CALL 7170 | 10:35 CALL 7165 | 15 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | -5.06 | -0.064 | -0.002 -> -0.065 | 0.100 -> 0.270 | 428.000 -> 261.000 | mixed -> mixed | 0.074 -> -0.085 | 0.002 -> 0.001 | 10.30 | 0.55 |
| 2026-04-22 | E009-9a, E009-9b | 10:30 PUT 7065 | 10:35 PUT 7060 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | -6.06 | -0.077 | 0.138 -> 0.044 | -0.060 -> -0.080 | 799.000 -> 610.000 | positive -> positive | 0.165 -> 0.073 | 0.001 -> 0.001 | 2.41 | 14.90 |
| 2026-04-23 | E005 | 10:00 CALL 7185 | 13:05 CALL 7150 | 185 | 5/1 | 5/1 | E005 5/1 | none | none | -9.82 | -0.119 | -0.042 -> -0.226 | -0.600 -> -0.820 | -46.000 -> -77.000 | negative -> negative | n/a -> -0.259 | n/a -> 0.002 | 19.69 | 7.55 |
| 2026-04-23 | E009-9a, E009-9b | 10:00 CALL 7185 | 10:05 CALL 7185 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | -2.07 | -0.025 | -0.042 -> -0.047 | -0.600 -> -0.470 | -46.000 -> -106.000 | negative -> negative | n/a -> n/a | n/a -> n/a | -17.29 | 15.30 |
| 2026-04-23 | E003b | 10:00 CALL 7185 | 14:05 CALL 7130 | 245 | 5/1 | 6/0 | E003b 6/0 | call-up-exhaustion F->T, call-vix-rising F->T, call-short-above-wall T->F, put-vix-falling T->F | none | -29.51 | -0.357 | -0.042 -> -0.148 | -0.600 -> 1.400 | -46.000 -> -526.000 | negative -> negative | n/a -> -0.004 | n/a -> 0.005 | 0.70 | -12.14 |
| 2026-04-27 | E005 | 10:00 PUT 7095 | 10:40 PUT 7100 | 40 | 1/5 | 1/5 | E005 1/5 | none | none | -1.70 | -0.021 | 0.067 -> 0.040 | -0.080 -> -0.250 | 611.000 -> 526.000 | positive -> positive | n/a -> 0.035 | n/a -> 0.001 | -9.29 | 10.68 |
| 2026-04-27 | E009-9b | 10:00 PUT 7095 | 10:05 PUT 7095 | 5 | 1/5 | 1/5 | E009-9b 1/5 | none | none | -2.38 | -0.029 | 0.067 -> 0.028 | -0.080 -> -0.130 | 611.000 -> 656.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -10.23 | 11.36 |
| 2026-04-29 | E009-9a, E009-9b | 11:15 CALL 7170 | 11:20 CALL 7175 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | 4.09 | 0.059 | -0.092 -> -0.032 | 0.010 -> 0.110 | -1023.000 -> -1003.000 | positive -> positive | -0.235 -> -0.123 | 0.001 -> 0.001 | 7.65 | -6.34 |
| 2026-05-01 | E005 | 10:00 PUT 7210 | 10:30 PUT 7215 | 30 | 3/5 | 3/5 | E005 3/5 | none | none | 0.85 | 0.012 | 0.196 -> 0.104 | -0.120 -> -0.320 | 403.000 -> 584.000 | positive -> positive | n/a -> 0.012 | n/a -> 0.001 | -9.30 | -35.81 |
| 2026-05-01 | E009-9b | 10:00 PUT 7210 | 10:05 PUT 7215 | 5 | 3/5 | 3/5 | E009-9b 3/5 | none | none | 2.07 | 0.028 | 0.196 -> 0.190 | -0.120 -> -0.200 | 403.000 -> 425.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -18.33 | -37.03 |
| 2026-05-04 | E005 | 10:20 PUT 7180 | 10:35 PUT 7190 | 15 | 1/5 | 1/5 | E005 1/5 | none | none | 2.53 | 0.034 | 0.136 -> 0.141 | -0.280 -> -0.480 | 36.000 -> 82.000 | positive -> positive | 0.130 -> 0.184 | 0.002 -> 0.002 | -35.77 | -38.87 |
| 2026-05-04 | E009-9a, E009-9b | 10:20 PUT 7180 | 10:40 PUT 7190 | 20 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 4.82 | 0.065 | 0.136 -> 0.163 | -0.280 -> -0.470 | 36.000 -> 89.000 | positive -> positive | 0.130 -> 0.246 | 0.002 -> 0.002 | -40.56 | -41.16 |
| 2026-05-07 | E009-9a, E009-9b | 12:20 CALL 7380 | 12:25 CALL 7385 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | 8.71 | 0.144 | -0.374 -> -0.247 | 0.050 -> 0.060 | -433.000 -> -370.000 | positive -> positive | -0.412 -> -0.302 | 0.002 -> 0.002 | 5.77 | 13.23 |
| 2026-05-11 | E005, E003a, E007 | 10:00 CALL 7465 | 10:30 CALL 7460 | 30 | 5/3 | 6/2 | E005 6/2, E003a 5/1, E007 6/1 | call-below-vwap F->T, call-vix-rising T->F, put-above-vwap T->F, put-vix-falling F->T | none | -2.06 | -0.025 | 0.032 -> -0.033 | 0.070 -> -0.010 | -30.000 -> -54.000 | positive -> positive | n/a -> -0.028 | n/a -> 0.002 | -16.84 | -7.06 |
| 2026-05-11 | E009-9b | 10:00 CALL 7465 | 10:25 CALL 7470 | 25 | 5/3 | 5/3 | E009-9b 5/3 | none | none | 8.10 | 0.099 | 0.032 -> 0.105 | 0.070 -> 0.040 | -30.000 -> -89.000 | positive -> positive | n/a -> 0.121 | n/a -> 0.001 | -3.43 | 3.10 |
| 2026-05-11 | E003b | 10:00 CALL 7465 | 10:35 CALL 7455 | 35 | 5/3 | 7/1 | E003b 5/1 | call-below-vwap F->T, put-above-vwap T->F | none | -2.42 | -0.029 | 0.032 -> -0.030 | 0.070 -> 0.010 | -30.000 -> -216.000 | positive -> positive | n/a -> -0.031 | n/a -> 0.002 | -16.06 | -7.42 |
| 2026-05-13 | E005, E009-9a, E009-9b | 10:05 CALL 7450 | 10:30 CALL 7455 | 25 | 5/3 | 5/3 | E005 5/3, E009-9a 5/3, E009-9b 5/3 | none | none | 10.35 | 0.128 | 0.077 -> 0.166 | 0.220 -> 0.090 | -697.000 -> -716.000 | positive -> positive | n/a -> 0.185 | n/a -> 0.002 | -9.97 | -39.86 |
| 2026-05-13 | E003a, E003b, E007 | 10:05 CALL 7450 | 12:05 CALL 7465 | 120 | 5/3 | 7/3 | E003a 6/2, E003b 5/3, E007 6/3 | call-up-exhaustion F->T | none | 29.49 | 0.363 | 0.077 -> 0.264 | 0.220 -> 0.070 | -697.000 -> -882.000 | positive -> positive | n/a -> 0.089 | n/a -> 0.001 | -22.22 | -20.72 |
| 2026-05-18 | E009-9a, E009-9b | 12:25 PUT 7340 | 13:00 PUT 7340 | 35 | 3/5 | 3/5 | E009-9a 3/5, E009-9b 3/5 | none | none | -2.30 | -0.036 | -0.207 -> -0.191 | -0.010 -> -0.020 | 714.000 -> 557.000 | positive -> positive | -0.029 -> 0.242 | 0.002 -> 0.002 | 5.34 | 18.74 |
| 2026-05-19 | E005 | 10:20 CALL 7395 | 10:30 CALL 7395 | 10 | 5/3 | 5/3 | E005 5/3 | none | none | -1.58 | -0.020 | -0.264 -> -0.227 | 0.070 -> 0.030 | -1000.000 -> -1003.000 | positive -> positive | -0.297 -> -0.412 | 0.003 -> 0.003 | 0.02 | -12.13 |
| 2026-05-19 | E009-9a, E009-9b | 10:20 CALL 7395 | 10:50 CALL 7385 | 30 | 5/3 | 5/3 | E009-9a 5/3, E009-9b 5/3 | none | none | -5.46 | -0.070 | -0.264 -> -0.243 | 0.070 -> 0.090 | -1000.000 -> -996.000 | positive -> positive | -0.297 -> -0.074 | 0.003 -> 0.002 | -19.40 | -16.01 |
| 2026-05-20 | E005 | 10:00 PUT 7320 | 10:30 PUT 7340 | 30 | 1/5 | 3/5 | E005 3/5 | call-short-above-wall F->T | none | 16.87 | 0.212 | 0.062 -> 0.245 | -0.170 -> -0.030 | 744.000 -> 968.000 | positive -> positive | n/a -> 0.229 | n/a -> 0.004 | 13.87 | 36.22 |
| 2026-05-20 | E009-9a, E009-9b | 10:00 PUT 7320 | 10:35 PUT 7345 | 35 | 1/5 | 3/5 | E009-9a 3/5, E009-9b 3/5 | call-short-above-wall F->T | none | 20.67 | 0.260 | 0.062 -> 0.264 | -0.170 -> -0.270 | 744.000 -> 1068.000 | positive -> positive | n/a -> 0.411 | n/a -> 0.003 | 17.08 | 32.42 |
| 2026-05-21 | E005 | 10:20 CALL 7450 | 10:30 CALL 7450 | 10 | 6/2 | 6/2 | E005 6/2 | none | none | 2.23 | 0.029 | -0.080 -> -0.036 | -0.300 -> -0.210 | -716.000 -> -654.000 | positive -> positive | 0.090 -> -0.200 | 0.004 -> 0.002 | -3.70 | -43.96 |
| 2026-05-21 | E009-9a, E009-9b | 10:20 CALL 7450 | 10:35 CALL 7450 | 15 | 6/2 | 6/2 | E009-9a 6/2, E009-9b 6/2 | none | none | 2.32 | 0.031 | -0.080 -> -0.035 | -0.300 -> -0.080 | -716.000 -> -713.000 | positive -> positive | 0.090 -> -0.226 | 0.004 -> 0.002 | 4.43 | -43.87 |
| 2026-05-22 | E005 | 10:05 CALL 7530 | 10:30 CALL 7520 | 25 | 6/2 | 6/2 | E005 6/2 | none | none | -5.66 | -0.074 | -0.109 -> -0.137 | 0.210 -> 0.190 | 855.000 -> 263.000 | positive -> positive | -0.133 -> -0.252 | 0.002 -> 0.002 | -22.00 | 0.94 |
| 2026-05-22 | E009-9a, E009-9b | 10:05 CALL 7530 | 10:10 CALL 7525 | 5 | 6/2 | 6/2 | E009-9a 6/2, E009-9b 6/2 | none | none | -0.89 | -0.012 | -0.109 -> -0.108 | 0.210 -> 0.190 | 855.000 -> 722.000 | positive -> positive | -0.133 -> -0.225 | 0.002 -> 0.002 | -8.46 | 5.71 |
| 2026-05-26 | E009-9a, E009-9b | 11:05 CALL 7570 | 11:20 CALL 7565 | 15 | 6/2 | 6/2 | E009-9a 6/2, E009-9b 6/2 | none | none | -3.25 | -0.047 | -0.000 -> -0.041 | 0.100 -> 0.060 | 1029.000 -> 954.000 | positive -> positive | -0.087 -> -0.179 | 0.001 -> 0.001 | 11.00 | 2.84 |
| 2026-05-27 | E009-9a, E009-9b | 12:40 PUT 7480 | 12:45 PUT 7485 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 1.99 | 0.035 | 0.010 -> 0.036 | -0.100 -> -0.100 | 338.000 -> 300.000 | positive -> positive | 0.089 -> 0.095 | 0.001 -> 0.001 | -9.38 | 0.30 |
| 2026-05-28 | E005 | 10:05 PUT 7470 | 10:30 PUT 7495 | 25 | 2/6 | 1/5 | E005 1/5 | call-add-weak T->F, put-add-strong F->T, put-short-below-wall T->F | none | 23.43 | 0.318 | 0.086 -> 0.220 | -0.120 -> -0.430 | -444.000 -> 108.000 | positive -> positive | 0.100 -> 0.344 | 0.001 -> 0.003 | 12.60 | 19.31 |
| 2026-05-28 | E009-9a, E009-9b | 10:05 PUT 7470 | 10:10 PUT 7470 | 5 | 2/6 | 2/6 | E009-9a 2/6, E009-9b 2/6 | none | none | 2.73 | 0.037 | 0.086 -> 0.113 | -0.120 -> -0.240 | -444.000 -> -460.000 | positive -> positive | 0.100 -> 0.179 | 0.001 -> 0.001 | 29.36 | 40.01 |
| 2026-05-28 | E003b | 10:05 PUT 7470 | 10:25 PUT 7490 | 20 | 2/6 | 1/5 | E003b 1/5 | call-add-weak T->F, put-add-strong F->T, put-short-below-wall T->F | none | 20.11 | 0.273 | 0.086 -> 0.188 | -0.120 -> -0.300 | -444.000 -> 116.000 | positive -> positive | 0.100 -> 0.352 | 0.001 -> 0.003 | 13.13 | 22.63 |
| 2026-06-01 | E005 | 10:00 CALL 7620 | 10:30 CALL 7620 | 30 | 5/1 | 5/1 | E005 5/1 | none | none | 3.30 | 0.045 | -0.052 -> -0.013 | 0.080 -> 0.020 | -450.000 -> -553.000 | positive -> positive | n/a -> 0.044 | n/a -> 0.001 | -3.48 | -24.40 |
| 2026-06-01 | E009-9a, E009-9b | 10:00 CALL 7620 | 10:50 CALL 7615 | 50 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | 1.71 | 0.023 | -0.052 -> -0.030 | 0.080 -> 0.060 | -450.000 -> -623.000 | positive -> positive | n/a -> -0.028 | n/a -> 0.001 | -12.04 | -25.99 |
| 2026-06-02 | E005 | 10:00 PUT 7540 | 10:30 PUT 7545 | 30 | 4/6 | 3/7 | E005 3/7 | call-add-weak T->F, put-add-strong F->T | none | 1.51 | 0.020 | 0.036 -> 0.011 | -0.120 -> -0.250 | -19.000 -> 2.000 | positive -> positive | n/a -> 0.020 | n/a -> 0.001 | 21.36 | 15.21 |
| 2026-06-02 | E009-9b, E003b | 10:00 PUT 7540 | 10:05 PUT 7545 | 5 | 4/6 | 3/7 | E009-9b 3/7, E003b 1/5 | call-add-weak T->F, put-add-strong F->T | none | 2.25 | 0.030 | 0.036 -> 0.059 | -0.120 -> -0.180 | -19.000 -> 23.000 | positive -> positive | n/a -> n/a | n/a -> n/a | 15.63 | 14.47 |
| 2026-06-03 | E005 | 10:00 CALL 7620 | 12:25 CALL 7590 | 145 | 5/1 | 5/1 | E005 5/1 | none | none | -17.64 | -0.235 | -0.034 -> -0.254 | 0.120 -> 0.050 | -1069.000 -> -1166.000 | positive -> positive | n/a -> -0.161 | n/a -> 0.001 | -4.16 | 3.08 |
| 2026-06-03 | E009-9a, E009-9b | 10:00 CALL 7620 | 12:40 CALL 7585 | 160 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | -19.45 | -0.259 | -0.034 -> -0.262 | 0.120 -> 0.210 | -1069.000 -> -1191.000 | positive -> positive | n/a -> -0.152 | n/a -> 0.001 | -10.74 | 1.27 |
| 2026-06-04 | E009-9b | 10:00 PUT 7495 | 10:05 PUT 7490 | 5 | 0/6 | 0/6 | E009-9b 0/6 | none | none | -5.20 | -0.070 | 0.102 -> 0.029 | -0.180 -> -0.320 | 1059.000 -> 1030.000 | negative -> negative | n/a -> -0.040 | n/a -> 0.002 | 19.46 | 43.86 |
| 2026-06-05 | E005 | 10:00 CALL 7545 | 10:30 CALL 7550 | 30 | 5/3 | 5/1 | E005 5/1 | put-short-below-wall T->F | none | 6.36 | 0.086 | -0.205 -> -0.090 | 0.370 -> 0.460 | -813.000 -> -878.000 | positive -> positive | n/a -> 0.085 | n/a -> 0.003 | 10.25 | 121.44 |
| 2026-06-05 | E009-9b | 10:00 CALL 7545 | 10:05 CALL 7550 | 5 | 5/3 | 5/3 | E009-9b 5/3 | none | none | 3.00 | 0.041 | -0.205 -> -0.130 | 0.370 -> 0.540 | -813.000 -> -809.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -6.63 | 118.08 |
| 2026-06-09 | E009-9a, E009-9b | 11:15 PUT 7330 | 11:20 PUT 7315 | 5 | 3/5 | 3/5 | E009-9a 3/5, E009-9b 3/5 | none | none | -13.37 | -0.178 | -0.464 -> -0.631 | 0.860 -> 1.010 | 771.000 -> 675.000 | negative -> negative | -0.149 -> 0.143 | 0.006 -> 0.004 | -103.39 | 11.95 |
| 2026-06-10 | E005 | 10:00 PUT 7290 | 11:00 PUT 7265 | 60 | 0/6 | 2/6 | E005 2/6 | call-below-vwap F->T, put-above-vwap T->F, put-down-exhaustion F->T | none | -29.00 | -0.322 | 0.060 -> -0.405 | -0.810 -> -0.140 | 564.000 -> 243.000 | negative -> negative | n/a -> -0.601 | n/a -> 0.003 | -10.08 | -74.50 |
| 2026-06-10 | E009-9b | 10:00 PUT 7290 | 10:05 PUT 7300 | 5 | 0/6 | 0/6 | E009-9b 0/6 | none | none | 7.69 | 0.085 | 0.060 -> 0.150 | -0.810 -> -0.730 | 564.000 -> 496.000 | negative -> negative | n/a -> n/a | n/a -> n/a | -35.05 | -111.19 |
| 2026-06-15 | E005 | 10:05 PUT 7495 | 11:00 PUT 7505 | 55 | 3/5 | 3/5 | E005 3/5 | none | none | 5.08 | 0.069 | 0.103 -> 0.143 | -0.010 -> -0.020 | 1285.000 -> 827.000 | positive -> positive | 0.120 -> 0.064 | 0.002 -> 0.001 | 19.83 | 1.40 |
| 2026-06-15 | E009-9a, E009-9b | 10:05 PUT 7495 | 11:05 PUT 7510 | 60 | 3/5 | 3/5 | E009-9a 3/5, E009-9b 3/5 | none | none | 10.34 | 0.140 | 0.103 -> 0.207 | -0.010 -> -0.070 | 1285.000 -> 828.000 | positive -> positive | 0.120 -> 0.199 | 0.002 -> 0.001 | 17.81 | -3.86 |
| 2026-06-17 | E009-9a, E009-9b | 14:05 CALL 7485 | 14:10 CALL 7500 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | 15.40 | 0.359 | -0.630 -> -0.382 | 0.710 -> 0.540 | -531.000 -> -514.000 | positive -> positive | -0.528 -> -0.380 | 0.007 -> 0.008 | 10.28 | 58.14 |
| 2026-06-17 | E003a, E007 | 14:05 CALL 7485 | 14:20 CALL 7515 | 15 | 5/1 | 7/1 | E003a 6/0, E007 6/1 | call-up-exhaustion F->T | none | 25.47 | 0.594 | -0.630 -> -0.228 | 0.710 -> 1.640 | -531.000 -> -361.000 | positive -> positive | -0.528 -> -0.250 | 0.007 -> 0.008 | 35.33 | 68.21 |
| 2026-06-22 | E009-9b | 10:00 PUT 7475 | 10:05 PUT 7470 | 5 | 3/5 | 3/5 | E009-9b 3/5 | none | none | -3.05 | -0.040 | 0.107 -> 0.058 | -0.030 -> -0.290 | 197.000 -> 142.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -45.22 | -52.13 |
| 2026-06-23 | E005 | 10:00 PUT 7325 | 10:30 PUT 7350 | 30 | 1/5 | 0/6 | E005 0/6 | call-add-weak T->F, put-add-strong F->T | none | 17.96 | 0.205 | 0.384 -> 0.452 | -0.640 -> -1.080 | -259.000 -> 104.000 | negative -> negative | n/a -> 0.243 | n/a -> 0.002 | -44.23 | -51.95 |
| 2026-06-23 | E009-9b | 10:00 PUT 7325 | 10:05 PUT 7335 | 5 | 1/5 | 1/5 | E009-9b 1/5 | none | none | 8.37 | 0.096 | 0.384 -> 0.453 | -0.640 -> -0.720 | -259.000 -> -215.000 | negative -> negative | n/a -> 0.579 | n/a -> 0.003 | -14.44 | -42.36 |
| 2026-06-23 | E007 | 10:00 PUT 7325 | 10:15 PUT 7345 | 15 | 1/5 | 0/6 | E007 0/5 | call-add-weak T->F, put-add-strong F->T | none | 18.15 | 0.207 | 0.384 -> 0.516 | -0.640 -> -0.720 | -259.000 -> 88.000 | negative -> negative | n/a -> 0.555 | n/a -> 0.003 | -28.89 | -52.14 |
| 2026-06-26 | E005 | 10:00 PUT 7255 | 10:30 PUT 7295 | 30 | 0/6 | 0/6 | E005 0/6 | none | none | 26.71 | 0.299 | 0.231 -> 0.327 | -0.180 -> -1.130 | 264.000 -> 604.000 | negative -> negative | n/a -> 0.364 | n/a -> 0.003 | 12.06 | -8.61 |
| 2026-06-26 | E009-9b | 10:00 PUT 7255 | 10:05 PUT 7270 | 5 | 0/6 | 0/6 | E009-9b 0/6 | none | none | 13.68 | 0.153 | 0.231 -> 0.338 | -0.180 -> -0.060 | 264.000 -> 367.000 | negative -> negative | n/a -> n/a | n/a -> n/a | 5.82 | 4.42 |
| 2026-06-29 | E005 | 10:00 CALL 7450 | 10:30 CALL 7450 | 30 | 6/2 | 7/1 | E005 7/1 | call-vix-rising F->T, put-vix-falling T->F | none | -6.70 | -0.083 | -0.175 -> -0.037 | -0.160 -> 1.200 | -3.000 -> -92.000 | positive -> positive | n/a -> -0.091 | n/a -> 0.005 | -16.23 | -49.81 |
| 2026-06-29 | E009-9a, E009-9b | 10:00 CALL 7450 | 10:25 CALL 7425 | 25 | 6/2 | 5/1 | E009-9a 5/1, E009-9b 5/1 | call-vix-rising F->T, call-short-above-wall T->F, put-vix-falling T->F | none | -26.86 | -0.333 | -0.175 -> -0.321 | -0.160 -> 0.660 | -3.000 -> -180.000 | positive -> positive | n/a -> -0.650 | n/a -> 0.005 | -25.51 | -69.97 |
| 2026-06-29 | E003b | 10:00 CALL 7450 | 10:20 CALL 7420 | 20 | 6/2 | 5/1 | E003b 5/1 | call-vix-rising F->T, call-short-above-wall T->F, put-vix-falling T->F | none | -32.04 | -0.397 | -0.175 -> -0.417 | -0.160 -> 0.390 | -3.000 -> -313.000 | positive -> positive | n/a -> -0.706 | n/a -> 0.005 | -33.71 | -75.15 |
| 2026-07-01 | E005 | 10:05 PUT 7425 | 10:30 PUT 7445 | 25 | 1/5 | 1/5 | E005 1/5 | none | none | 14.57 | 0.192 | 0.207 -> 0.280 | -0.080 -> -0.600 | 598.000 -> 725.000 | positive -> positive | n/a -> 0.209 | n/a -> 0.001 | 24.52 | -12.88 |
| 2026-07-01 | E009-9a, E009-9b | 10:05 PUT 7425 | 10:10 PUT 7435 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 6.85 | 0.090 | 0.207 -> 0.272 | -0.080 -> -0.300 | 598.000 -> 699.000 | positive -> positive | n/a -> 0.414 | n/a -> 0.002 | 15.54 | -5.16 |
| 2026-07-02 | E009-9b | 10:00 PUT 7485 | 10:05 PUT 7485 | 5 | 3/5 | 3/5 | E009-9b 3/5 | none | none | 0.76 | 0.010 | 0.219 -> 0.214 | -0.190 -> -0.340 | 1260.000 -> 1062.000 | positive -> positive | n/a -> 0.285 | n/a -> 0.002 | -47.93 | -52.51 |
| 2026-07-06 | E009-9a, E009-9b | 10:00 CALL 7560 | 10:05 CALL 7560 | 5 | 5/3 | 5/3 | E009-9a 5/3, E009-9b 5/3 | none | none | 0.58 | 0.008 | -0.045 -> -0.035 | -0.160 -> -0.240 | 355.000 -> 280.000 | positive -> positive | n/a -> -0.110 | n/a -> 0.002 | -17.09 | -25.88 |
| 2026-07-07 | E005 | 10:05 CALL 7555 | 10:30 CALL 7535 | 25 | 5/1 | 5/3 | E005 5/3 | put-short-below-wall F->T | none | -18.60 | -0.259 | -0.128 -> -0.266 | 0.060 -> 0.470 | -49.000 -> -156.000 | positive -> positive | -0.114 -> -0.292 | 0.002 -> 0.002 | 3.60 | -10.85 |
| 2026-07-07 | E009-9a, E009-9b | 10:05 CALL 7555 | 10:10 CALL 7555 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | -2.93 | -0.041 | -0.128 -> -0.159 | 0.060 -> 0.210 | -49.000 -> -112.000 | positive -> positive | -0.114 -> -0.181 | 0.002 -> 0.002 | 17.08 | 4.82 |
| 2026-07-08 | E009-9a, E009-9b | 10:30 CALL 7505 | 10:35 CALL 7510 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | 1.19 | 0.016 | -0.089 -> -0.067 | 0.040 -> 0.160 | -1246.000 -> -1268.000 | positive -> positive | -0.120 -> -0.062 | 0.002 -> 0.002 | 26.79 | -23.07 |
| 2026-07-09 | E005 | 10:00 PUT 7460 | 10:30 PUT 7455 | 30 | 3/5 | 3/5 | E005 3/5 | none | none | -7.48 | -0.099 | 0.039 -> 0.026 | -0.150 -> -0.050 | 346.000 -> 550.000 | positive -> positive | n/a -> -0.100 | n/a -> 0.003 | 18.68 | 37.30 |
| 2026-07-09 | E009-9b | 10:00 PUT 7460 | 10:05 PUT 7460 | 5 | 3/5 | 3/5 | E009-9b 3/5 | none | none | -0.01 | -0.000 | 0.039 -> 0.035 | -0.150 -> -0.110 | 346.000 -> 402.000 | positive -> positive | n/a -> n/a | n/a -> n/a | 1.61 | 29.83 |
| 2026-07-13 | E005 | 10:00 PUT 7510 | 10:30 PUT 7505 | 30 | 3/5 | 3/5 | E005 3/5 | none | none | -4.85 | -0.065 | 0.089 -> 0.064 | -0.170 -> -0.270 | 590.000 -> 177.000 | positive -> positive | n/a -> -0.064 | n/a -> 0.003 | -7.06 | -41.57 |
| 2026-07-15 | E003a | 10:00 CALL 7615 | 11:00 CALL 7600 | 60 | 5/3 | 6/2 | E003a 5/1 | call-vix-rising F->T, put-vix-falling T->F | none | -9.71 | -0.131 | -0.017 -> -0.118 | -0.040 -> 0.060 | 939.000 -> 971.000 | positive -> positive | n/a -> -0.151 | n/a -> 0.002 | 8.09 | -12.03 |
| 2026-07-16 | E005 | 10:00 PUT 7490 | 10:30 PUT 7520 | 30 | 2/6 | 1/5 | E005 1/5 | call-vix-rising T->F, put-vix-falling F->T, put-short-below-wall T->F | none | 25.01 | 0.333 | 0.004 -> 0.263 | 0.260 -> -0.200 | 348.000 -> 545.000 | positive -> positive | n/a -> 0.331 | n/a -> 0.002 | -6.03 | -36.28 |
| 2026-07-16 | E009-9a, E009-9b | 10:00 PUT 7490 | 10:05 PUT 7500 | 5 | 2/6 | 2/6 | E009-9a 2/6, E009-9b 2/6 | none | none | 7.97 | 0.106 | 0.004 -> 0.101 | 0.260 -> 0.320 | 348.000 -> 412.000 | positive -> positive | n/a -> 0.084 | n/a -> 0.002 | 9.17 | -19.24 |
| 2026-07-16 | E003b | 10:00 PUT 7490 | 10:20 PUT 7515 | 20 | 2/6 | 1/5 | E003b 1/5 | call-vix-rising T->F, put-vix-falling F->T, put-short-below-wall T->F | none | 19.65 | 0.262 | 0.004 -> 0.220 | 0.260 -> -0.090 | 348.000 -> 455.000 | positive -> positive | n/a -> 0.391 | n/a -> 0.002 | -2.97 | -30.92 |
| 2026-07-20 | E005, E009-9a, E009-9b | 10:15 CALL 7530 | 10:30 CALL 7535 | 15 | 5/1 | 5/1 | E005 5/1, E009-9a 5/1, E009-9b 5/1 | none | none | 7.77 | 0.096 | -0.268 -> -0.111 | 0.120 -> 0.060 | -445.000 -> -462.000 | positive -> positive | -0.493 -> -0.007 | 0.002 -> 0.001 | -1.49 | 39.55 |
| 2026-07-23 | E009-9a, E009-9b | 12:30 PUT 7370 | 12:35 PUT 7365 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | -2.64 | -0.040 | 0.106 -> 0.069 | -0.040 -> -0.020 | -1343.000 -> -1310.000 | negative -> negative | 0.221 -> 0.142 | 0.001 -> 0.001 | -9.99 | -7.48 |
| 2026-07-24 | E009-9a, E009-9b | 10:10 PUT 7350 | 10:15 PUT 7350 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 1.63 | 0.019 | 0.090 -> 0.098 | 0.070 -> 0.120 | 702.000 -> 794.000 | negative -> negative | 0.038 -> 0.098 | 0.004 -> 0.004 | 23.72 | -7.10 |
| 2026-07-28 | E009-9a, E009-9b | 10:30 PUT 7335 | 10:45 PUT 7345 | 15 | 2/6 | 2/6 | E009-9a 2/6, E009-9b 2/6 | none | none | 6.06 | 0.074 | 0.031 -> 0.106 | 0.390 -> 0.030 | 517.000 -> 549.000 | positive -> positive | 0.164 -> 0.236 | 0.002 -> 0.002 | 38.47 | 22.82 |
| 2026-07-28 | E003b | 10:30 PUT 7335 | 11:00 PUT 7350 | 30 | 2/6 | 1/7 | E003b 1/5 | call-vix-rising T->F, put-vix-falling F->T | none | 10.04 | 0.123 | 0.031 -> 0.133 | 0.390 -> -0.130 | 517.000 -> 541.000 | positive -> positive | 0.164 -> 0.136 | 0.002 -> 0.002 | 36.12 | 18.84 |
| 2026-07-29 | E009-9a, E009-9b | 13:05 PUT 7335 | 13:35 PUT 7340 | 30 | 2/6 | 2/6 | E009-9a 2/6, E009-9b 2/6 | none | none | -0.08 | -0.001 | 0.012 -> 0.006 | 0.960 -> 0.350 | -892.000 -> -902.000 | negative -> negative | 0.324 -> -0.001 | 0.002 -> 0.002 | 10.61 | -65.48 |
| 2026-08-03 | E009-9a, E009-9b | 10:30 PUT 7520 | 10:35 PUT 7520 | 5 | 3/5 | 3/5 | E009-9a 3/5, E009-9b 3/5 | none | none | -0.12 | -0.002 | 0.197 -> 0.179 | -0.100 -> -0.130 | 1264.000 -> 1221.000 | positive -> positive | 0.114 -> 0.147 | 0.001 -> 0.001 | 8.25 | 30.86 |
| 2026-08-04 | E009-9a, E009-9b | 14:10 CALL 7765 | 14:15 CALL 7770 | 5 | 6/4 | 6/4 | E009-9a 6/4, E009-9b 6/4 | none | none | 3.18 | 0.074 | 0.591 -> 0.624 | 0.960 -> 0.970 | 975.000 -> 984.000 | positive -> positive | 0.001 -> -0.010 | 0.002 -> 0.002 | -7.36 | 9.47 |
| 2026-08-05 | E005 | 10:05 CALL 7835 | 10:30 CALL 7820 | 25 | 6/2 | 5/3 | E005 5/3 | call-vix-rising T->F, put-vix-falling F->T | none | -9.37 | -0.117 | -0.034 -> -0.148 | 0.240 -> -0.010 | 113.000 -> 74.000 | positive -> positive | -0.068 -> -0.246 | 0.002 -> 0.002 | 30.63 | 48.46 |
| 2026-08-05 | E009-9a, E009-9b | 10:05 CALL 7835 | 10:25 CALL 7830 | 20 | 6/2 | 6/2 | E009-9a 6/2, E009-9b 6/2 | none | none | -0.11 | -0.001 | -0.034 -> -0.034 | 0.240 -> 0.190 | 113.000 -> 159.000 | positive -> positive | -0.068 -> -0.009 | 0.002 -> 0.002 | 34.31 | 57.72 |
| 2026-08-06 | E005 | 10:00 PUT 7680 | 10:35 PUT 7685 | 35 | 1/5 | 1/5 | E005 1/5 | none | none | 0.04 | 0.001 | 0.069 -> 0.028 | -0.210 -> -0.470 | 19.000 -> 151.000 | positive -> positive | n/a -> -0.041 | n/a -> 0.002 | -22.46 | -22.10 |
| 2026-08-06 | E009-9a, E009-9b | 10:00 PUT 7680 | 10:05 PUT 7685 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 3.18 | 0.043 | 0.069 -> 0.103 | -0.210 -> -0.260 | 19.000 -> 174.000 | positive -> positive | n/a -> 0.145 | n/a -> 0.002 | -8.70 | -25.24 |
| 2026-08-07 | E005 | 10:20 PUT 7695 | 10:30 PUT 7705 | 10 | 1/5 | 1/5 | E005 1/5 | none | none | 12.99 | 0.190 | 0.086 -> 0.227 | -0.250 -> -0.350 | 680.000 -> 838.000 | positive -> positive | 0.009 -> 0.265 | 0.003 -> 0.003 | 5.46 | 3.10 |
| 2026-08-07 | E009-9a, E009-9b | 10:20 PUT 7695 | 10:25 PUT 7695 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 2.69 | 0.039 | 0.086 -> 0.111 | -0.250 -> -0.340 | 680.000 -> 766.000 | positive -> positive | 0.009 -> 0.007 | 0.003 -> 0.003 | 14.87 | 13.40 |
| 2026-08-11 | E005 | 10:00 PUT 7705 | 10:30 PUT 7715 | 30 | 3/5 | 3/5 | E005 3/5 | none | none | 2.62 | 0.036 | 0.028 -> 0.049 | -0.010 -> -0.110 | 757.000 -> 519.000 | positive -> positive | n/a -> 0.034 | n/a -> 0.001 | -14.59 | -33.99 |
| 2026-08-11 | E009-9a, E009-9b | 10:00 PUT 7705 | 10:20 PUT 7710 | 20 | 3/5 | 3/5 | E009-9a 3/5, E009-9b 3/5 | none | none | -0.62 | -0.008 | 0.028 -> 0.009 | -0.010 -> -0.090 | 757.000 -> 566.000 | positive -> positive | n/a -> 0.088 | n/a -> 0.001 | -11.39 | -30.75 |
| 2026-08-12 | E005, E009-9a, E009-9b | 10:25 PUT 7705 | 10:30 PUT 7705 | 5 | 1/5 | 1/5 | E005 1/5, E009-9a 1/5, E009-9b 1/5 | none | none | -2.19 | -0.033 | 0.031 -> 0.002 | -0.160 -> -0.180 | 209.000 -> 143.000 | positive -> positive | 0.043 -> 0.007 | 0.001 -> 0.001 | -4.81 | -1.97 |
| 2026-08-13 | E009-9a, E009-9b, E003a, E003b, E007 | 10:45 CALL 7850 | 10:50 CALL 7840 | 5 | 5/3 | 7/1 | E009-9a 7/1, E009-9b 7/1, E003a 6/0, E003b 5/1, E007 6/1 | call-below-vwap F->T, put-above-vwap T->F | none | -9.33 | -0.143 | 0.108 -> -0.014 | 0.330 -> 0.300 | -47.000 -> -47.000 | positive -> positive | 0.004 -> -0.120 | 0.001 -> 0.001 | 17.25 | 0.60 |
| 2026-08-17 | E009-9a, E009-9b | 12:05 CALL 7805 | 12:30 CALL 7805 | 25 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | 0.47 | 0.008 | -0.019 -> -0.012 | 0.020 -> 0.020 | -846.000 -> -808.000 | positive -> positive | -0.001 -> -0.009 | 0.001 -> 0.000 | 17.16 | 28.49 |
| 2026-08-18 | E005 | 10:05 PUT 7655 | 10:30 PUT 7655 | 25 | 3/5 | 3/5 | E005 3/5 | none | none | -2.00 | -0.027 | 0.035 -> 0.015 | 0.010 -> 0.070 | -291.000 -> -395.000 | positive -> positive | 0.058 -> 0.028 | 0.001 -> 0.001 | -8.04 | -15.20 |
| 2026-08-18 | E009-9a, E009-9b | 10:05 PUT 7655 | 10:25 PUT 7660 | 20 | 3/5 | 2/6 | E009-9a 2/6, E009-9b 2/6 | call-vix-rising T->F, put-vix-falling F->T | none | -1.07 | -0.015 | 0.035 -> 0.029 | 0.010 -> -0.040 | -291.000 -> -314.000 | positive -> positive | 0.058 -> 0.035 | 0.001 -> 0.001 | -11.64 | -16.13 |
| 2026-08-18 | E003a | 10:05 PUT 7655 | 10:20 PUT 7655 | 15 | 3/5 | 2/6 | E003a 1/5 | call-vix-rising T->F, put-vix-falling F->T | none | -3.19 | -0.044 | 0.035 -> 0.002 | 0.010 -> -0.070 | -291.000 -> -365.000 | positive -> positive | 0.058 -> 0.016 | 0.001 -> 0.001 | -10.79 | -14.01 |
| 2026-08-25 | E005 | 10:00 CALL 7725 | 10:35 CALL 7705 | 35 | 7/3 | 6/4 | E005 6/4 | call-vix-rising T->F, put-vix-falling F->T | none | -14.49 | -0.197 | -0.068 -> -0.086 | 0.030 -> -0.050 | -134.000 -> -44.000 | positive -> positive | n/a -> -0.139 | n/a -> 0.001 | -7.07 | -15.30 |
| 2026-08-25 | E009-9b | 10:00 CALL 7725 | 10:05 CALL 7720 | 5 | 7/3 | 6/3 | E009-9b 6/3 | call-vix-rising T->F | none | -3.81 | -0.052 | -0.068 -> -0.058 | 0.030 -> 0.000 | -134.000 -> -203.000 | positive -> positive | n/a -> -0.174 | n/a -> 0.001 | 10.59 | -4.62 |
| 2026-08-26 | E009-9b | 10:00 PUT 7635 | 10:05 PUT 7635 | 5 | 3/7 | 3/7 | E009-9b 3/7 | none | none | 0.62 | 0.009 | 0.139 -> 0.138 | -0.200 -> -0.140 | 179.000 -> 243.000 | positive -> positive | n/a -> 0.163 | n/a -> 0.001 | -7.95 | -11.86 |
| 2026-08-28 | E005, E003b | 10:00 CALL 7780 | 10:30 CALL 7770 | 30 | 6/2 | 7/1 | E005 7/1, E003b 5/1 | call-add-weak F->T, put-add-strong T->F | none | -6.56 | -0.096 | -0.029 -> -0.062 | 0.090 -> 0.220 | 643.000 -> -94.000 | positive -> positive | n/a -> -0.085 | n/a -> 0.002 | -37.55 | 18.61 |
| 2026-08-28 | E009-9b | 10:00 CALL 7780 | 10:05 CALL 7780 | 5 | 6/2 | 6/2 | E009-9b 6/2 | none | none | -1.02 | -0.015 | -0.029 -> -0.041 | 0.090 -> 0.080 | 643.000 -> 436.000 | positive -> positive | n/a -> -0.040 | n/a -> 0.001 | -32.13 | 24.15 |
| 2026-08-31 | E005 | 10:00 CALL 7725 | 10:30 CALL 7710 | 30 | 5/1 | 5/1 | E005 5/1 | none | none | -12.30 | -0.172 | -0.002 -> -0.125 | 0.100 -> 0.010 | -915.000 -> -1005.000 | positive -> positive | n/a -> -0.160 | n/a -> 0.001 | -10.03 | -19.13 |
| 2026-08-31 | E009-9a, E009-9b | 10:00 CALL 7725 | 10:05 CALL 7720 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | -3.55 | -0.050 | -0.002 -> -0.044 | 0.100 -> 0.070 | -915.000 -> -886.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -0.43 | -10.38 |

### same-direction replacements: Reference

| Date | Experiments | Original | Replacement | Delay | control scores original | control scores replacement | candidate scores replacement | rules TRUE/FALSE changed | other rule changes | SPX move pts | SPX move EM | spxVsVwapPct | vixChange | add | gammaRegime | change30mPct | realizedVol30m | continued 60 min pts | continued close pts |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-09-01 | E005 | 10:00 PUT 7585 | 10:30 PUT 7605 | 30 | 2/6 | 2/6 | E005 2/6 | none | none | 17.70 | 0.242 | 0.011 -> 0.170 | -0.140 -> -0.410 | -702.000 -> -327.000 | positive -> positive | n/a -> 0.232 | n/a -> 0.001 | -1.04 | -22.32 |
| 2026-09-01 | E009-9a, E009-9b | 10:00 PUT 7585 | 10:05 PUT 7585 | 5 | 2/6 | 2/6 | E009-9a 2/6, E009-9b 2/6 | none | none | 2.34 | 0.032 | 0.011 -> 0.035 | -0.140 -> -0.220 | -702.000 -> -602.000 | positive -> positive | n/a -> n/a | n/a -> n/a | 9.04 | -6.96 |
| 2026-09-02 | E009-9b | 10:00 PUT 7595 | 10:05 PUT 7600 | 5 | 0/6 | 0/6 | E009-9b 0/6 | none | none | 6.75 | 0.092 | 0.086 -> 0.160 | -0.300 -> -0.200 | 529.000 -> 721.000 | negative -> negative | n/a -> 0.163 | n/a -> 0.002 | 17.33 | 12.94 |
| 2026-09-03 | E005 | 10:00 CALL 7755 | 10:30 CALL 7745 | 30 | 5/3 | 5/3 | E005 5/3 | none | none | -7.73 | -0.111 | -0.018 -> -0.047 | -0.070 -> -0.070 | 676.000 -> 218.000 | positive -> positive | n/a -> -0.100 | n/a -> 0.002 | -42.17 | -44.19 |
| 2026-09-03 | E009-9b, E003a | 10:00 CALL 7755 | 10:05 CALL 7740 | 5 | 5/3 | 6/2 | E009-9b 6/2, E003a 5/1 | call-vix-rising F->T, put-vix-falling T->F | none | -13.53 | -0.194 | -0.018 -> -0.174 | -0.070 -> 0.020 | 676.000 -> 477.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -22.49 | -49.99 |
| 2026-09-04 | E005 | 10:05 CALL 7775 | 10:30 CALL 7765 | 25 | 6/2 | 5/3 | E005 5/3 | call-add-weak T->F, put-add-strong F->T | none | -8.03 | -0.122 | -0.039 -> -0.096 | -0.030 -> -0.090 | -533.000 -> 63.000 | positive -> positive | n/a -> -0.161 | n/a -> 0.001 | 17.57 | 9.41 |
| 2026-09-04 | E009-9a, E009-9b | 10:05 CALL 7775 | 10:10 CALL 7775 | 5 | 6/2 | 6/2 | E009-9a 6/2, E009-9b 6/2 | none | none | -3.78 | -0.058 | -0.039 -> -0.082 | -0.030 -> -0.070 | -533.000 -> -403.000 | positive -> positive | n/a -> -0.111 | n/a -> 0.001 | 19.92 | 13.66 |
| 2026-09-04 | E003b | 10:05 CALL 7775 | 11:00 CALL 7750 | 55 | 6/2 | 7/1 | E003b 5/1 | call-vix-rising F->T, put-vix-falling T->F | none | -25.31 | -0.386 | -0.039 -> -0.256 | -0.030 -> 0.020 | -533.000 -> -149.000 | positive -> positive | n/a -> -0.224 | n/a -> 0.001 | -4.60 | -7.87 |
| 2026-09-08 | E005 | 10:00 CALL 7735 | 10:30 CALL 7725 | 30 | 5/1 | 5/1 | E005 5/1 | none | none | -8.54 | -0.117 | -0.103 -> -0.138 | 0.290 -> 0.230 | -398.000 -> -490.000 | positive -> positive | n/a -> -0.111 | n/a -> 0.001 | -11.50 | 8.85 |
| 2026-09-08 | E009-9b | 10:00 CALL 7735 | 10:05 CALL 7730 | 5 | 5/1 | 5/1 | E009-9b 5/1 | none | none | -6.70 | -0.092 | -0.103 -> -0.176 | 0.290 -> 0.150 | -398.000 -> -483.000 | positive -> positive | n/a -> -0.273 | n/a -> 0.002 | -8.30 | 10.69 |
| 2026-09-09 | E005 | 10:00 PUT 7605 | 10:30 PUT 7605 | 30 | 2/6 | 2/6 | E005 2/6 | none | none | -1.87 | -0.025 | 0.044 -> 0.048 | -0.030 -> -0.200 | -965.000 -> -972.000 | positive -> positive | n/a -> -0.024 | n/a -> 0.002 | -24.75 | -17.99 |
| 2026-09-09 | E009-9a, E009-9b | 10:00 PUT 7605 | 10:05 PUT 7600 | 5 | 2/6 | 2/6 | E009-9a 2/6, E009-9b 2/6 | none | none | -3.14 | -0.042 | 0.044 -> 0.003 | -0.030 -> -0.040 | -965.000 -> -966.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -10.10 | -16.72 |
| 2026-09-10 | E009-9a, E009-9b | 10:40 PUT 7550 | 10:45 PUT 7545 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | -4.68 | -0.062 | 0.145 -> 0.080 | -0.360 -> -0.240 | -1126.000 -> -1212.000 | negative -> negative | 0.322 -> 0.182 | 0.002 -> 0.002 | 5.85 | -9.75 |
| 2026-09-16 | E009-9b | 10:00 PUT 7555 | 10:05 PUT 7555 | 5 | 3/5 | 3/5 | E009-9b 3/5 | none | none | -5.30 | -0.068 | 0.121 -> 0.042 | 0.240 -> 0.090 | 602.000 -> 487.000 | negative -> negative | n/a -> n/a | n/a -> n/a | 7.43 | -56.93 |
| 2026-09-17 | E005 | 10:00 CALL 7670 | 10:50 CALL 7665 | 50 | 5/1 | 5/1 | E005 5/1 | none | none | 0.88 | 0.012 | -0.063 -> -0.032 | 0.320 -> 0.220 | 1205.000 -> 1056.000 | negative -> negative | n/a -> -0.014 | n/a -> 0.001 | -10.01 | -13.56 |
| 2026-09-17 | E009-9b | 10:00 CALL 7670 | 10:05 CALL 7665 | 5 | 5/1 | 5/1 | E009-9b 5/1 | none | none | -5.60 | -0.077 | -0.063 -> -0.127 | 0.320 -> 0.240 | 1205.000 -> 1078.000 | negative -> negative | n/a -> -0.104 | n/a -> 0.001 | 0.03 | -20.04 |
| 2026-09-21 | E005 | 10:15 PUT 7660 | 10:30 PUT 7675 | 15 | 3/5 | 3/5 | E005 3/5 | none | none | 12.22 | 0.180 | 0.118 -> 0.191 | -0.010 -> -0.120 | 388.000 -> 570.000 | positive -> positive | 0.128 -> 0.161 | 0.001 -> 0.001 | 8.09 | 43.98 |
| 2026-09-21 | E009-9a, E009-9b | 10:15 PUT 7660 | 10:20 PUT 7665 | 5 | 3/5 | 3/5 | E009-9a 3/5, E009-9b 3/5 | none | none | 6.11 | 0.090 | 0.118 -> 0.176 | -0.010 -> -0.010 | 388.000 -> 474.000 | positive -> positive | 0.128 -> 0.187 | 0.001 -> 0.001 | 17.21 | 50.09 |
| 2026-09-22 | E005 | 10:00 CALL 7810 | 10:30 CALL 7805 | 30 | 6/2 | 5/3 | E005 5/3 | call-vix-rising T->F, put-vix-falling F->T | none | -2.13 | -0.031 | -0.095 -> -0.091 | 0.080 -> -0.230 | 512.000 -> 338.000 | positive -> positive | n/a -> -0.027 | n/a -> 0.001 | 2.64 | 1.81 |
| 2026-09-22 | E009-9b | 10:00 CALL 7810 | 10:05 CALL 7815 | 5 | 6/2 | 6/2 | E009-9b 6/2 | none | none | 2.94 | 0.042 | -0.095 -> -0.053 | 0.080 -> 0.020 | 512.000 -> 645.000 | positive -> positive | n/a -> -0.098 | n/a -> 0.001 | 5.90 | 6.88 |
| 2026-09-23 | E005 | 10:05 CALL 7775 | 10:30 CALL 7760 | 25 | 5/1 | 5/1 | E005 5/1 | none | none | -16.78 | -0.252 | -0.088 -> -0.186 | 0.020 -> 0.340 | -1370.000 -> -1365.000 | positive -> positive | n/a -> -0.250 | n/a -> 0.001 | -1.91 | 12.09 |
| 2026-09-23 | E009-9a, E009-9b | 10:05 CALL 7775 | 10:10 CALL 7770 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | -5.41 | -0.081 | -0.088 -> -0.141 | 0.020 -> 0.070 | -1370.000 -> -1295.000 | positive -> positive | n/a -> -0.298 | n/a -> 0.001 | 0.19 | 23.46 |
| 2026-09-24 | E005 | 10:00 PUT 7630 | 10:30 PUT 7640 | 30 | 2/6 | 2/6 | E005 2/6 | none | none | 6.35 | 0.087 | 0.105 -> 0.127 | -0.200 -> -0.320 | -625.000 -> -925.000 | positive -> positive | n/a -> 0.083 | n/a -> 0.001 | -23.76 | 14.11 |
| 2026-09-24 | E009-9b | 10:00 PUT 7630 | 10:05 PUT 7640 | 5 | 2/6 | 2/6 | E009-9b 2/6 | none | none | 6.28 | 0.086 | 0.105 -> 0.175 | -0.200 -> -0.180 | -625.000 -> -584.000 | positive -> positive | n/a -> 0.172 | n/a -> 0.001 | -16.07 | 14.18 |
| 2026-09-28 | E009-9a, E009-9b | 10:55 CALL 7710 | 11:00 CALL 7715 | 5 | 5/1 | 5/1 | E009-9a 5/1, E009-9b 5/1 | none | none | 2.08 | 0.030 | -0.364 -> -0.312 | 0.050 -> 0.260 | -1372.000 -> -1466.000 | positive -> positive | -0.484 -> -0.422 | 0.002 -> 0.002 | -13.45 | -12.63 |
| 2026-09-29 | E005 | 10:00 CALL 7725 | 10:30 CALL 7725 | 30 | 5/1 | 5/1 | E005 5/1 | none | none | 6.27 | 0.085 | -0.104 -> -0.009 | 0.160 -> 0.050 | -332.000 -> -244.000 | positive -> positive | n/a -> 0.082 | n/a -> 0.001 | 24.30 | 11.95 |
| 2026-09-29 | E009-9b | 10:00 CALL 7725 | 10:05 CALL 7725 | 5 | 5/1 | 5/1 | E009-9b 5/1 | none | none | 1.97 | 0.027 | -0.104 -> -0.073 | 0.160 -> 0.170 | -332.000 -> -155.000 | positive -> positive | n/a -> -0.073 | n/a -> 0.001 | 6.03 | 7.65 |
| 2026-10-01 | E009-9a, E009-9b | 12:30 PUT 7600 | 13:25 PUT 7635 | 55 | 2/6 | 3/5 | E009-9a 3/5, E009-9b 3/5 | call-up-exhaustion F->T, call-add-weak T->F, put-down-exhaustion T->F, put-add-strong F->T | none | 23.45 | 0.388 | 0.021 -> 0.309 | 0.700 -> 0.460 | -264.000 -> 128.000 | mixed -> mixed | 0.087 -> 0.359 | 0.001 -> 0.002 | 3.62 | 1.09 |
| 2026-10-05 | E005 | 10:00 PUT 7685 | 10:35 PUT 7700 | 35 | 4/6 | 4/6 | E005 4/6 | none | none | 10.69 | 0.144 | 0.013 -> 0.048 | -0.200 -> -0.440 | -904.000 -> -339.000 | positive -> positive | n/a -> 0.099 | n/a -> 0.002 | 12.12 | 27.05 |
| 2026-10-05 | E009-9a, E009-9b | 10:00 PUT 7685 | 10:05 PUT 7685 | 5 | 4/6 | 4/6 | E009-9a 4/6, E009-9b 4/6 | none | none | 3.03 | 0.041 | 0.013 -> 0.049 | -0.200 -> -0.180 | -904.000 -> -635.000 | positive -> positive | n/a -> n/a | n/a -> n/a | 17.39 | 34.71 |
| 2026-10-05 | E003b | 10:00 PUT 7685 | 10:20 PUT 7705 | 20 | 4/6 | 3/5 | E003b 1/5 | call-add-weak T->F, put-add-strong F->T, put-short-below-wall T->F | none | 17.29 | 0.233 | 0.013 -> 0.173 | -0.200 -> -0.300 | -904.000 -> 34.000 | positive -> positive | n/a -> 0.250 | n/a -> 0.001 | 1.53 | 20.45 |
| 2026-10-06 | E005, E009-9a, E009-9b | 10:25 CALL 7865 | 10:30 CALL 7860 | 5 | 6/2 | 6/2 | E005 6/2, E009-9a 6/2, E009-9b 6/2 | none | none | -6.34 | -0.090 | -0.011 -> -0.089 | 0.170 -> 0.150 | 610.000 -> 567.000 | positive -> positive | 0.025 -> -0.125 | 0.001 -> 0.001 | -25.05 | -1.86 |
| 2026-10-07 | E005 | 10:00 CALL 7820 | 10:30 CALL 7815 | 30 | 5/1 | 5/1 | E005 5/1 | none | none | -3.61 | -0.049 | -0.061 -> -0.050 | 0.030 -> 0.050 | -1614.000 -> -1656.000 | positive -> positive | n/a -> -0.046 | n/a -> 0.001 | -3.79 | -29.82 |
| 2026-10-07 | E009-9b | 10:00 CALL 7820 | 10:05 CALL 7820 | 5 | 5/1 | 5/1 | E009-9b 5/1 | none | none | -2.31 | -0.031 | -0.061 -> -0.084 | 0.030 -> 0.060 | -1614.000 -> -1591.000 | positive -> positive | n/a -> -0.139 | n/a -> 0.002 | 5.28 | -28.52 |
| 2026-10-08 | E005 | 10:00 PUT 7730 | 10:30 PUT 7745 | 30 | 4/6 | 4/6 | E005 4/6 | none | none | 11.32 | 0.155 | 0.035 -> 0.119 | -0.020 -> -0.150 | -126.000 -> -312.000 | positive -> positive | n/a -> 0.145 | n/a -> 0.001 | -17.24 | -26.87 |
| 2026-10-08 | E009-9a, E009-9b | 10:00 PUT 7730 | 10:05 PUT 7730 | 5 | 4/6 | 4/6 | E009-9a 4/6, E009-9b 4/6 | none | none | 2.31 | 0.032 | 0.035 -> 0.059 | -0.020 -> -0.100 | -126.000 -> -149.000 | positive -> positive | n/a -> n/a | n/a -> n/a | -3.00 | -17.86 |
| 2026-10-09 | E005 | 10:00 PUT 7735 | 10:30 PUT 7745 | 30 | 4/6 | 3/7 | E005 3/7 | call-vix-rising T->F, put-vix-falling F->T | none | 6.35 | 0.089 | 0.002 -> 0.066 | 0.020 -> -0.090 | 333.000 -> 253.000 | positive -> positive | n/a -> 0.082 | n/a -> 0.001 | 6.24 | 18.57 |
| 2026-10-09 | E009-9a, E009-9b | 10:00 PUT 7735 | 10:15 PUT 7740 | 15 | 4/6 | 3/7 | E009-9a 3/7, E009-9b 3/7 | call-vix-rising T->F, put-vix-falling F->T | none | 1.99 | 0.028 | 0.002 -> 0.029 | 0.020 -> -0.170 | 333.000 -> 224.000 | positive -> positive | n/a -> 0.075 | n/a -> 0.001 | 10.13 | 22.93 |
| 2026-10-09 | E003b | 10:00 PUT 7735 | 10:10 PUT 7735 | 10 | 4/6 | 3/7 | E003b 1/5 | call-vix-rising T->F, put-vix-falling F->T | none | 1.19 | 0.017 | 0.002 -> 0.020 | 0.020 -> -0.010 | 333.000 -> 252.000 | positive -> positive | n/a -> -0.084 | n/a -> 0.002 | 6.97 | 23.73 |
| 2026-10-12 | E005 | 10:00 CALL 7860 | 10:30 CALL 7850 | 30 | 6/4 | 6/4 | E005 6/4 | none | none | -7.11 | -0.098 | -0.031 -> -0.070 | -0.040 -> -0.060 | -224.000 -> -7.000 | positive -> positive | n/a -> -0.091 | n/a -> 0.001 | -0.99 | -1.03 |
| 2026-10-12 | E009-9b | 10:00 CALL 7860 | 10:05 CALL 7855 | 5 | 6/4 | 6/4 | E009-9b 6/4 | none | none | -1.40 | -0.019 | -0.031 -> -0.045 | -0.040 -> -0.050 | -224.000 -> -242.000 | positive -> positive | n/a -> n/a | n/a -> n/a | 1.89 | 4.68 |
| 2026-10-14 | E005 | 10:00 CALL 7805 | 10:30 CALL 7800 | 30 | 6/4 | 7/3 | E005 7/3 | call-vix-rising F->T, put-vix-falling T->F | none | -2.90 | -0.040 | -0.225 -> -0.150 | -0.140 -> 0.090 | -1680.000 -> -1661.000 | positive -> positive | n/a -> -0.037 | n/a -> 0.001 | 13.05 | 36.34 |
| 2026-10-14 | E009-9b | 10:00 CALL 7805 | 10:05 CALL 7805 | 5 | 6/4 | 6/4 | E009-9b 6/4 | none | none | 0.77 | 0.011 | -0.225 -> -0.182 | -0.140 -> -0.390 | -1680.000 -> -1799.000 | positive -> positive | n/a -> n/a | n/a -> n/a | 14.73 | 40.01 |
| 2026-10-14 | E003b | 10:00 CALL 7805 | 10:15 CALL 7800 | 15 | 6/4 | 7/3 | E003b 5/1 | call-vix-rising F->T, put-vix-falling T->F | none | -2.97 | -0.041 | -0.225 -> -0.186 | -0.140 -> 0.070 | -1680.000 -> -1785.000 | positive -> positive | n/a -> -0.301 | n/a -> 0.003 | 14.02 | 36.27 |
| 2026-10-15 | E005 | 10:05 PUT 7635 | 10:30 PUT 7640 | 25 | 1/5 | 1/5 | E005 1/5 | none | none | 4.67 | 0.057 | 0.128 -> 0.149 | 0.160 -> 0.050 | 1004.000 -> 1065.000 | negative -> negative | 0.172 -> 0.267 | 0.004 -> 0.002 | 29.98 | 44.52 |
| 2026-10-15 | E009-9a, E009-9b | 10:05 PUT 7635 | 10:10 PUT 7635 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 4.27 | 0.052 | 0.128 -> 0.173 | 0.160 -> 0.530 | 1004.000 -> 1105.000 | negative -> negative | 0.172 -> 0.022 | 0.004 -> 0.003 | 30.60 | 44.92 |
| 2026-10-16 | E005 | 10:00 CALL 7785 | 10:30 CALL 7780 | 30 | 5/3 | 5/3 | E005 5/3 | none | none | -5.74 | -0.077 | -0.074 -> -0.116 | 0.120 -> 0.270 | 1012.000 -> 864.000 | mixed -> mixed | n/a -> -0.074 | n/a -> 0.001 | 21.36 | 75.08 |
| 2026-10-16 | E009-9b | 10:00 CALL 7785 | 10:05 CALL 7785 | 5 | 5/3 | 5/3 | E009-9b 5/3 | none | none | 0.15 | 0.002 | -0.074 -> -0.066 | 0.120 -> 0.010 | 1012.000 -> 986.000 | mixed -> mixed | n/a -> -0.122 | n/a -> 0.002 | 5.03 | 80.97 |
| 2026-10-19 | E005, E009-9a, E009-9b | 10:15 PUT 7645 | 10:30 PUT 7650 | 15 | 1/5 | 1/5 | E005 1/5, E009-9a 1/5, E009-9b 1/5 | none | none | 0.64 | 0.008 | 0.172 -> 0.122 | -0.190 -> -0.530 | -545.000 -> -503.000 | negative -> negative | 0.158 -> 0.234 | 0.002 -> 0.002 | 16.46 | -18.99 |
| 2026-10-20 | E009-9b | 10:00 PUT 7635 | 10:05 PUT 7635 | 5 | 1/5 | 0/6 | E009-9b 0/6 | call-vix-rising T->F, put-vix-falling F->T | none | -0.01 | -0.000 | 0.275 -> 0.240 | 0.160 -> -0.170 | 1086.000 -> 961.000 | negative -> negative | n/a -> 0.288 | n/a -> 0.003 | 32.75 | 8.24 |
| 2026-10-21 | E005 | 10:00 PUT 7675 | 10:45 PUT 7675 | 45 | 1/5 | 1/5 | E005 1/5 | none | none | -4.14 | -0.052 | 0.023 -> 0.033 | 0.080 -> 0.270 | 483.000 -> 251.000 | negative -> negative | n/a -> 0.196 | n/a -> 0.001 | 23.46 | 28.90 |
| 2026-10-21 | E009-9b | 10:00 PUT 7675 | 10:50 PUT 7685 | 50 | 1/5 | 1/5 | E009-9b 1/5 | none | none | 3.08 | 0.039 | 0.023 -> 0.123 | 0.080 -> 0.140 | 483.000 -> 376.000 | negative -> negative | n/a -> 0.279 | n/a -> 0.002 | 18.44 | 21.68 |
| 2026-10-22 | E005 | 10:00 PUT 7630 | 11:00 PUT 7595 | 60 | 0/6 | 3/5 | E005 3/5 | call-below-vwap F->T, call-vix-rising F->T, put-above-vwap T->F, put-down-exhaustion F->T, put-vix-falling T->F | none | -37.03 | -0.442 | 0.056 -> -0.237 | -0.090 -> 1.150 | 372.000 -> 168.000 | mixed -> mixed | n/a -> 0.005 | n/a -> 0.001 | 13.48 | 4.52 |
| 2026-10-22 | E009-9a, E009-9b | 10:00 PUT 7630 | 10:05 PUT 7635 | 5 | 0/6 | 1/5 | E009-9a 1/5, E009-9b 1/5 | call-vix-rising F->T, put-vix-falling T->F | none | 3.64 | 0.043 | 0.056 -> 0.096 | -0.090 -> 0.080 | 372.000 -> 416.000 | mixed -> mixed | n/a -> 0.027 | n/a -> 0.002 | -45.65 | -36.15 |
| 2026-10-23 | E005 | 10:00 PUT 7555 | 10:55 PUT 7580 | 55 | 1/5 | 1/5 | E005 1/5 | none | none | 16.87 | 0.181 | 0.099 -> 0.300 | -0.040 -> -0.240 | -1026.000 -> -1027.000 | negative -> negative | n/a -> 0.461 | n/a -> 0.002 | 0.66 | -28.72 |
| 2026-10-23 | E009-9a, E009-9b | 10:00 PUT 7555 | 10:05 PUT 7550 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | -3.63 | -0.039 | 0.099 -> 0.047 | -0.040 -> -0.080 | -1026.000 -> -1083.000 | negative -> negative | n/a -> 0.106 | n/a -> 0.002 | 16.97 | -8.22 |
| 2026-10-26 | E009-9a, E009-9b | 10:05 PUT 7595 | 10:10 PUT 7595 | 5 | 0/6 | 0/6 | E009-9a 0/6, E009-9b 0/6 | none | none | -2.38 | -0.028 | 0.053 -> 0.022 | -0.400 -> -0.580 | 791.000 -> 791.000 | negative -> negative | n/a -> -0.025 | n/a -> 0.003 | 35.37 | 16.92 |
| 2026-10-27 | E009-9a, E009-9b | 10:40 PUT 7640 | 10:45 PUT 7640 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | call-vix-rising T->F, call-add-weak F->T, put-vix-falling F->T, put-add-strong T->F | none | -1.04 | -0.013 | 0.093 -> 0.078 | 0.170 -> -0.020 | 11.000 -> -30.000 | negative -> negative | 0.196 -> 0.203 | 0.002 -> 0.002 | 31.09 | 24.91 |
| 2026-10-28 | E005 | 10:00 PUT 7670 | 10:30 PUT 7675 | 30 | 1/5 | 1/5 | E005 1/5 | call-vix-rising T->F, call-add-weak F->T, put-vix-falling F->T, put-add-strong T->F | none | 2.14 | 0.026 | 0.032 -> 0.037 | 0.200 -> -0.050 | 11.000 -> -322.000 | mixed -> mixed | n/a -> 0.028 | n/a -> 0.001 | 1.74 | 14.53 |
| 2026-10-28 | E009-9a, E009-9b | 10:00 PUT 7670 | 10:35 PUT 7680 | 35 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | call-vix-rising T->F, call-add-weak F->T, put-vix-falling F->T, put-add-strong T->F | none | 3.28 | 0.040 | 0.032 -> 0.049 | 0.200 -> -0.140 | 11.000 -> -279.000 | mixed -> mixed | n/a -> -0.006 | n/a -> 0.001 | 2.89 | 13.39 |
| 2026-10-29 | E005 | 10:00 PUT 7655 | 10:30 PUT 7665 | 30 | 1/5 | 0/6 | E005 0/6 | call-vix-rising T->F, put-vix-falling F->T | none | 4.95 | 0.062 | 0.096 -> 0.105 | 0.060 -> -0.080 | 1081.000 -> 1000.000 | mixed -> mixed | n/a -> 0.064 | n/a -> 0.002 | 7.98 | 2.74 |
| 2026-10-29 | E009-9a, E009-9b | 10:00 PUT 7655 | 10:05 PUT 7665 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 9.08 | 0.115 | 0.096 -> 0.196 | 0.060 -> 0.190 | 1081.000 -> 1087.000 | mixed -> mixed | n/a -> n/a | n/a -> n/a | -4.35 | -1.39 |
| 2026-11-02 | E005 | 10:00 PUT 7555 | 10:30 PUT 7595 | 30 | 1/5 | 2/6 | E005 2/6 | call-vix-rising T->F, call-short-above-wall F->T, put-vix-falling F->T | none | 30.78 | 0.350 | 0.086 -> 0.329 | 0.050 -> -0.670 | 1388.000 -> 1390.000 | negative -> negative | n/a -> 0.403 | n/a -> 0.002 | -35.76 | -117.45 |
| 2026-11-02 | E009-9b | 10:00 PUT 7555 | 10:05 PUT 7555 | 5 | 1/5 | 0/6 | E009-9b 0/6 | call-vix-rising T->F, put-vix-falling F->T | none | -2.72 | -0.031 | 0.086 -> 0.041 | 0.050 -> -0.160 | 1388.000 -> 1326.000 | negative -> negative | n/a -> n/a | n/a -> n/a | 9.25 | -83.95 |
| 2026-11-03 | E005 | 10:10 PUT 7480 | 10:30 PUT 7490 | 20 | 1/5 | 1/5 | E005 1/5 | none | none | 4.37 | 0.046 | 0.035 -> 0.068 | -0.080 -> -0.340 | -541.000 -> -379.000 | negative -> negative | 0.044 -> 0.090 | 0.002 -> 0.001 | 12.83 | -0.00 |
| 2026-11-03 | E009-9a, E009-9b | 10:10 PUT 7480 | 10:15 PUT 7485 | 5 | 1/5 | 1/5 | E009-9a 1/5, E009-9b 1/5 | none | none | 2.78 | 0.029 | 0.035 -> 0.067 | -0.080 -> -0.130 | -541.000 -> -414.000 | negative -> negative | 0.044 -> -0.007 | 0.002 -> 0.001 | 19.23 | 1.59 |
| 2026-11-05 | E005 | 10:00 CALL 7630 | 10:30 CALL 7575 | 30 | 5/3 | 5/3 | E005 5/3 | none | none | -67.60 | -0.760 | -0.511 -> -0.944 | 2.520 -> 5.700 | -303.000 -> -916.000 | positive -> positive | n/a -> -0.894 | n/a -> 0.004 | 15.40 | 139.06 |
| 2026-11-05 | E009-9a, E009-9b | 10:00 CALL 7630 | 10:05 CALL 7610 | 5 | 5/3 | 5/3 | E009-9a 5/3, E009-9b 5/3 | none | none | -16.13 | -0.181 | -0.511 -> -0.642 | 2.520 -> 2.520 | -303.000 -> -303.000 | positive -> positive | n/a -> -1.289 | n/a -> 0.006 | 128.80 | 190.53 |
| 2026-11-05 | E003a, E007 | 10:00 CALL 7630 | 11:00 CALL 7530 | 60 | 5/3 | 7/3 | E003a 6/2, E007 6/3 | call-up-exhaustion F->T | none | -122.57 | -1.377 | -0.511 -> -1.201 | 2.520 -> 7.720 | -303.000 -> -1168.000 | positive -> positive | n/a -> -0.733 | n/a -> 0.007 | -3.13 | 84.09 |
| 2026-11-06 | E005 | 10:00 PUT 7305 | 10:50 PUT 7305 | 50 | 1/5 | 0/6 | E005 0/6 | call-add-weak T->F, put-add-strong F->T | none | -4.46 | -0.040 | 0.209 -> 0.134 | -2.050 -> -1.340 | -211.000 -> 212.000 | negative -> negative | n/a -> -0.070 | n/a -> 0.004 | -4.24 | -49.45 |
| 2026-11-06 | E009-9b | 10:00 PUT 7305 | 10:05 PUT 7290 | 5 | 1/5 | 1/5 | E009-9b 1/5 | none | none | -14.34 | -0.129 | 0.209 -> 0.002 | -2.050 -> -2.050 | -211.000 -> -240.000 | negative -> negative | n/a -> n/a | n/a -> n/a | 2.14 | -39.57 |
| 2026-11-06 | E007 | 10:00 PUT 7305 | 10:15 PUT 7320 | 15 | 1/5 | 0/6 | E007 0/5 | call-add-weak T->F, put-add-strong F->T | none | 3.85 | 0.035 | 0.209 -> 0.239 | -2.050 -> -2.710 | -211.000 -> 291.000 | negative -> negative | n/a -> 0.302 | n/a -> 0.004 | -23.58 | -57.76 |
| 2026-11-23 | E009-9a, E009-9b | 11:05 CALL 7350 | 11:10 CALL 7360 | 5 | 5/3 | 5/3 | E009-9a 5/3, E009-9b 5/3 | none | none | 12.98 | 0.119 | 0.152 -> 0.324 | 0.010 -> 0.010 | 1628.000 -> 1653.000 | negative -> negative | -0.456 -> -0.396 | 0.004 -> 0.004 | 13.41 | 20.34 |
| 2026-11-23 | E007 | 11:05 CALL 7350 | 11:40 CALL 7325 | 35 | 5/3 | 6/4 | E007 6/3 | call-below-vwap F->T, call-vix-rising T->F, put-above-vwap T->F, put-down-exhaustion F->T, put-vix-falling F->T | none | -16.22 | -0.149 | 0.152 -> -0.126 | 0.010 -> -0.250 | 1628.000 -> 1729.000 | negative -> negative | -0.456 -> -0.402 | 0.004 -> 0.004 | -20.27 | -8.86 |

## Classification (rules 1-5; pooled unique dates; 60-minute horizon)

| Contrast | Measure | claimed sign | development pts +/-/tie, median non-zero | development EM +/-/tie, median non-zero | reference pts +/-/tie, median non-zero | leave-one-family-out development pts +/- | Result | reason |
|---|---|---|---|---|---|---|---|---|
| observed RR - OO, same-direction pairs | 60 min | negative | 23/40/0, -5.79 | 24/39/0, -0.048 | 13/26/0, -6.36 | E005 21/41, E009 12/31, E003a 23/39, E003b 23/40, E007 23/40 | inconclusive | rule 2: no clear direction in development points (23 positive / 40 negative / 0 tied, median of non-zero -5.785) |
| observed RR - OO, opposite-direction pairs | 60 min | negative | 14/14/0, -1.11 | 14/14/0, 0.009 | 4/9/0, -14.54 | E005 12/14, E009 14/14, E003a 14/14, E003b 11/12, E007 11/7 | inconclusive | rule 2: no clear direction in development points (14 positive / 14 negative / 0 tied, median of non-zero -1.110) |
| timing RO - OO (RO hypothetical), same-direction pairs | 60 min | negative | 23/40/0, -5.79 | 24/39/0, -0.048 | 13/26/0, -6.36 | E005 21/41, E009 12/31, E003a 23/39, E003b 23/40, E007 23/40 | inconclusive | rule 2: no clear direction in development points (23 positive / 40 negative / 0 tied, median of non-zero -5.785) |
| direction RR - RO (RO hypothetical), opposite-direction pairs | 60 min | negative | 13/15/0, -2.00 | 13/15/0, -0.031 | 5/8/0, -17.12 | E005 13/13, E009 14/14, E003a 13/15, E003b 11/12, E007 9/9 | inconclusive | rule 2: no clear direction in development points (13 positive / 15 negative / 0 tied, median of non-zero -2.000) |
| direction OR - OO (OR hypothetical), opposite-direction pairs | 60 min | negative | 15/13/0, 8.76 | 15/13/0, 0.121 | 7/6/0, 3.08 | E005 13/13, E009 15/13, E003a 15/13, E003b 11/12, E007 12/6 | inconclusive | rule 2: no clear direction in development points (15 positive / 13 negative / 0 tied, median of non-zero 8.760) |
| C: initial distance RR - OO, all pairs | initial distance | negative | 17/51/0, -2.89 | 23/45/0, -0.010 | 10/31/0, -2.71 | E005 17/51, E009 11/44, E003a 17/51, E003b 18/50, E007 16/52 | inconclusive | rule 3: points and EM disagree (EM direction none: 23 positive / 45 negative / 0 tied, median of non-zero -0.010) |
| C: adverse move to 60 min RR - OO, all pairs (worse = positive) | adverse move to 60 min | positive | 36/32/0, 1.63 | 36/32/0, 0.018 | 28/13/0, 4.52 | E005 39/29, E009 34/21, E003a 36/32, E003b 37/31, E007 37/31 | inconclusive | rule 2: no clear direction in development points (36 positive / 32 negative / 0 tied, median of non-zero 1.630) |


