# A003 — Clean v1 baseline and the opening VIX

## 1. Metadata

- Analysis ID: A003
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 1
- Strategy Hash: `8d4c8fcda2d75ab61d3eb9efd2d19153bed64e6918e2036e73c2c278b0c6244b`
- Run ID: `20261130-033108-8ec0c9cf`
  (`C:\Workspaces\sharedData\ODTE-SPX\backtest-results\20261130-033108-8ec0c9cf.json`)
- Parent / Baseline Run IDs: `20261130-031303-eebbeee9` (A002), `20261130-013644-fd1ec3ed` (A001)
- Experiment ID: none (baseline)
- Dataset: `rawdata`
- Dataset Hash: `cd4d8831d7be397909a5a3802888d7a90ee6701cdd4b8b56faea6c1734e00291`
- Backtest Period: 2026-04-01 to 2026-11-24
- Engine Version / Commit: 0.1.0-SNAPSHOT, `e3d817e`
- Working Tree Status: clean (`engineDirty: false`)
- Pricing Model: black-scholes, parameters as in A001 (`manifest.assumptions.pricing`, unchanged)
- Analysis Date: 2026-11-29
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001, A002. Review: R001

## 2. Executive Summary

The run rebuilds version 1 from a commit with a clean working tree. It is identical to the A001 and A002 runs,
field by field (metrics, rule statistics, trades, days, groups, data errors, data quality, real trades and the
full trace), so those results are now reproducible from `e3d817e`. **This run is the official v1 baseline.**

Checking R001's point about `vixOpen` found a second VIX problem (D007). The opening VIX is also unvalidated: on
three days it was impossible, and every VIX-derived fact on those days was wrong. No trade was opened on those
days, so the v1 trades and P&L are unchanged, but the scoring on those days was not.

## 3. Data Quality & Reliability

Coverage is as in A001: 146 valid days, 2 skipped, 17 trading days without data.

VIX problems known now. This is a minimum list for E001, not an exact one:

| Kind | Days | Effect |
|---|---|---|
| Intraday spikes passed as `VALID` (A001, D001) | 9 days, 9 steps | 2 trades decided by them (06-23 −307, 05-04 +46) |
| Opening VIX of 478 | 06-25 | `vixChange` about −459 all day, so `put-vix-falling` TRUE and `call-vix-rising` FALSE on 69 of 70 steps; `emDay` 2,230 instead of about 90, so the exhaustion rules could not fire. No trade: walls missing all day |
| Opening VIX of 483 | 07-07 | The same, on 69 of 70 steps. No trade: best scores 4 and 4, below the threshold. With correct facts the day might have traded |
| Negative opening VIX (about −417) | 05-29 | `vixOpen` is left out of the facts, but `vixChange` is still computed from it: +432.6 all day, so `call-vix-rising` TRUE on every step. No trade: walls missing |

11-05 also has an opening VIX (16.92) far from the day's median (25.25). The day's series rises steadily, so this
is treated as real, not as a bad print.

Reliability is unchanged from A001: data MEDIUM, pricing LOW, statistical confidence LOW. Reproducibility is now
HIGH: the same commit, config and data give the same result.

## 4. Performance Analysis

Identical to A001 (110 trades, 69.1% wins, net +6, profit factor 1.00, maximum drawdown 1,385).

## 9. Diagnosis

### Diagnosis D007 — The opening VIX is not validated

- Category: IMPLEMENTATION
- Severity: HIGH
- Status: SUPPORTED
- Confidence: HIGH

#### Observation

`MarketView` takes `vixOpen` from the first raw history point at or after 09:30 and checks only that it is > 0.
`vixChange` is computed whenever that raw value exists, even when it failed the > 0 check.

#### Evidence

- Run ID: `20261130-033108-8ec0c9cf`
- Trace facts on 06-25 (`vixOpen` 478.0, `vixChange` −459.2, `emDay` 2,229.7), 07-07 (`vixOpen` 483.0,
  `vixChange` −467.2, `emDay` 2,287.0) and 05-29 (`vixOpen` absent, `vixChange` 432.59).
- Code: `MarketView.java:86-89` (`vixOpen`), `:127-128` (`emDay`), `:136-137` (`vixChange`).

#### Hypothesis

Bad opening values corrupt four rules for a whole day (`call-vix-rising`, `put-vix-falling` and both exhaustion
rules, through `emDay`). On v1's data this changed no trade, but it could have changed the 07-07 decision.

#### Alternative Explanations

None for the code path: the trace values follow directly from the raw points.

#### Impact

No trade in v1. All VIX-derived facts are affected on 3 of 146 days.

#### Verification Method

Part of E001: validate VIX once, centrally, and derive `vix`, `vixOpen`, `vixChange` and `emDay` from validated
points only.

### Status changes from R001

- D002 is now SUSPECTED (was SUPPORTED in A001). The observation stands; the hypothesis that a wider stop
  performs better is untested, and the 2.0 stop stays.

## 11. Recommended Next Experiment

E001, as revised after R001 (`experiments/E001-vix-sanity-check.md`), compared against this run.

## 13. Final Recommendation

**FIX_DATA_QUALITY**

### Human Decision

PENDING
