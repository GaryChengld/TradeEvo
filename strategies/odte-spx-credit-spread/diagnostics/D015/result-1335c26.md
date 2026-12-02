# D015 corrected horizon - verification at engine commit 1335c26

- Design: [D015](../D015-horizon-first-bar.md), revision 1, approved for implementation; plan
  `docs/superpowers/plans/2026-12-02-d015-horizon-first-bar.md`, Task 6.
- Baseline: the official version 3 run `20261201-032900-a25a579d` (old window).
- Candidate: `20261202-184054-98cce0f1`. It is version 3 unchanged, run with the engine at commit `1335c26`
  (`engineDirty` false), 2026-04-01..2026-11-24, data dir `C:/Workspaces/sharedData/ODTE-SPX`, status COMPLETED,
  111 trades. The JAR was packaged from the clean commit with `-DskipTests`; the full Java (325) and Python (376)
  suites had passed on the same code before the commit.
- The backtest's standard output, which prints the metrics, was captured to a file and not read.
- Order: count preview, D015 comparison, parity. Every output below is unedited.
- The candidate becomes the diagnostic baseline only with the user's approval. D010 and D005 are not re-scored.

## 1. Count preview

`python scripts/d015-horizon-preview.py --baseline <baseline> --candidate <candidate> --raw-dir <rawdata>` (exit 0)

```
# D015 horizon preview (counts only)

Trades: 111
First bar after entry present and valid: 111 (raw candles unreadable: 0)
Complete horizon: baseline 111, candidate 111
Expected bars rose by 1: 111
Became complete: 0; became incomplete: 0
```

## 2. Comparison, D015 mode

`python scripts/compare-diagnostic-runs.py <baseline> <candidate> --mode d015` (exit 0)

```
Baseline Run ID: 20261201-032900-a25a579d
Candidate Run ID: 20261202-184054-98cce0f1
Mode: d015
Dataset Match: PASS
Pricing Configuration Match: PASS
Trading Configuration Match: PASS
Candidate Clean Commit: PASS
Baseline Horizon Summary Consistent: PASS
Candidate Horizon Summary Consistent: PASS
Bar Counts Change By 0 Or +1: PASS
Decision Differences: 0
Trade Differences: 0
Original Fact Differences: 0
Rule Result Differences: 0
Original Metric Differences: 0
Unexpected Field Differences: 0
Expected New Fields: 0
Expected Metadata Changes: 4
D015 Allowed Horizon Changes (counts only): 305
  horizonExpectedBars: 111
  horizonMaeEm: 16
  horizonMaePts: 16
  horizonMfeEm: 7
  horizonMfePts: 7
  horizonMinDistanceEm: 18
  horizonMinDistancePts: 18
  horizonObservedBars: 111
  nearShortBarCount: 1
Regression Result: PASS
```

## 3. Parity (111 trades, redacted)

`python scripts/d015-horizon-preview.py ... --parity` (exit 0)

```
# D015 horizon preview (counts only)

Trades: 111
First bar after entry present and valid: 111 (raw candles unreadable: 0)
Complete horizon: baseline 111, candidate 111
Expected bars rose by 1: 111
Became complete: 0; became incomplete: 0

Parity problems: 0
```
