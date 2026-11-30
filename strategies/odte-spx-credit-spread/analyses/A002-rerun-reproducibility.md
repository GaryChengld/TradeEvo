# A002 — Re-run of version 1 (reproducibility check)

## 1. Metadata

- Analysis ID: A002
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 1
- Strategy Hash: `8d4c8fcda2d75ab61d3eb9efd2d19153bed64e6918e2036e73c2c278b0c6244b`
- Run ID: `20261130-031303-eebbeee9`
  (`C:\Workspaces\sharedData\ODTE-SPX\backtest-results\20261130-031303-eebbeee9.json`)
- Baseline Run ID: `20261130-013644-fd1ec3ed` (analyzed in A001)
- Dataset: `rawdata`
- Dataset Hash: `cd4d8831d7be397909a5a3802888d7a90ee6701cdd4b8b56faea6c1734e00291`
- Backtest Period: 2026-04-01 to 2026-11-24
- Engine Version / Commit: 0.1.0-SNAPSHOT, `f76ef0a`, dirty (the same working tree as the baseline run)
- Pricing Model: black-scholes, unchanged from A001
- Analysis Date: 2026-11-29
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001

## 2. Executive Summary

The run repeats version 1 with no change to the config, the data or the code. It is identical to the baseline
run: the same metrics, the same 110 trades, the same evaluation trace, the same rule statistics, data quality and
real-trade comparison. The engine is deterministic for this strategy and dataset.

Nothing in A001 changes. Its diagnoses, candidates and recommendation (FIX_DATA_QUALITY, experiment E001) stand.

## 3. Data Quality & Reliability

Unchanged from A001: 146 valid days, 2 skipped, 17 trading days without data, and the 9 implausible VIX prints
(D001) are still accepted. Reliability: data MEDIUM, pricing LOW, statistical confidence LOW.

## 4. Performance Analysis

| Metric | Current | Baseline | Change |
|--------|---------|----------|--------|
| Total Trades | 110 | 110 | 0 |
| Win Rate | 69.1% | 69.1% | 0 |
| Net P&L | +6 | +6 | 0 |
| Profit Factor | 1.00 | 1.00 | 0 |
| Average Win / Loss | +42.3 / −94.4 | +42.3 / −94.4 | 0 |
| Max Drawdown | 1,385 | 1,385 | 0 |
| Exits | 76 TP, 34 SL | 76 TP, 34 SL | 0 |

Compared field by field: `metrics`, `ruleStats`, and every part of `details` (trades, days, groups, dataErrors,
dataQuality, realTrades, trace) are equal.

## 6. Rule Effectiveness Analysis

Unchanged from A001, because the trace is identical.

## 9. Diagnosis

No new diagnosis. D001 to D006 keep their status.

## 11. Recommended Next Experiment

E001, unchanged. The run's manifest still shows a dirty engine; commit before E001 so the next baseline can be
rebuilt from a commit.

## 13. Final Recommendation

**FIX_DATA_QUALITY** (as A001)

### Human Decision

PENDING
