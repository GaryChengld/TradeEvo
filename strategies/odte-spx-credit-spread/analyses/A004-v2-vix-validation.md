# A004 — Version 2: central VIX validation (E001)

All P&L figures are per one-lot spread, in dollars, on model prices (not real fills). Figures marked
*(computed)* come from `details.trades` and `details.trace`.

## 1. Metadata

- Analysis ID: A004
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 2 (version 1 + `vixMin` 5, `vixMax` 100, `maxVixStepChange` 0.5)
- Strategy Hash: `2401322c41b2…` (see the manifest)
- Run ID: `20261130-041421-81f7c529`
  (`C:\Workspaces\sharedData\ODTE-SPX\backtest-results\20261130-041421-81f7c529.json`)
- Parent / Baseline Run ID: `20261130-033108-8ec0c9cf` (v1 official baseline, A003)
- Experiment ID: E001
- Dataset: `rawdata`
- Dataset Hash: `cd4d8831d7be397909a5a3802888d7a90ee6701cdd4b8b56faea6c1734e00291` (unchanged)
- Backtest Period: 2026-04-01 to 2026-11-24
- Engine Version / Commit: 0.1.0-SNAPSHOT, `61354af`
- Working Tree Status: clean (`engineDirty: false`)
- Pricing Model: black-scholes, parameters unchanged (`manifest.assumptions.pricing`)
- Analysis Date: 2026-11-29
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001, A002, A003. Reviews: R001, R002

## 2. Executive Summary

E001 meets all 12 acceptance criteria. Central VIX validation rejects 29 implausible points. Five trades change,
and each change is traced to a rejected point. Nothing else changes. The official run is identical, field by
field, to the provisional run recorded in E001.

Version 2 is still no proven edge: 111 trades, 69% wins, net +286, profit factor 1.10. The improvement over v1
(+6) comes from correcting two fabricated exits and one corrected day, not from a strategy change, and one
corrected trade got worse.

**Recommendation: accept E001 and make version 2 the official baseline (human decision pending).** Then
diagnostic capability, followed by E004, E005 and E009.

## 3. Data Quality & Reliability

Coverage is unchanged: 146 valid days, 2 skipped, 17 trading days without data.

- VIX: 29 points rejected (27 `OUT_OF_RANGE`, 2 `JUMP`, 0 `NEW_LEVEL`), listed in `details.vixRejections`. 20
  evaluation steps used an earlier accepted value because their latest point was rejected
  (`dataQuality.vix.REJECTED`). `INVALID` fell from 8 to 0: negative values are now rejected and skipped instead of
  blocking the step.
- Root cause: the bad values are another index (ADD or TICK) written into the `vix` field (R002 response). ADD is
  unaffected at those points.
- ADD and walls: unchanged (walls missing on 11 days).
- Holding: 4 hold steps used an earlier VIX; 0 hold steps were blocked by missing data. No TIME_LATE,
  SETTLED_AT_CLOSE or unresolved trades.

Reliability:
- Data reliability: MEDIUM → **MEDIUM-HIGH**. The known VIX problem is handled. Walls are still missing on 11 days,
  and the collector still writes bad values at the source.
- Pricing reliability: **LOW** (unchanged; model/real median 1.71 on 20 real trades).
- Statistical confidence: **LOW** (111 trades).
- Reproducibility: **HIGH** (clean commit; identical to the provisional run).

## 4. Performance Analysis

### Overall Performance

| Metric | v2 | v1 baseline | Change |
|--------|---------|----------|--------|
| Trading Days | 146 | 146 | 0 |
| Total Trades | 111 (49 call, 62 put) | 110 (48, 62) | +1 (07-07 call) |
| Win Rate | 69.4% | 69.1% | +0.3 pt |
| Net P&L | +286 | +6 | +280 |
| Expectancy | +2.58 | +0.05 | +2.53 |
| Profit Factor | 1.10 | 1.00 | +0.10 |
| Average Win | +42.5 | +42.3 | +0.2 |
| Average Loss | −87.7 | −94.4 | +6.7 |
| Max Loss | −190 | −307 | +117 |
| Max Drawdown | 1,058 | 1,385 | −327 |
| Max Losing Streak | 4 | 4 | 0 |
| Average Holding Time | 88 min | 87 min | +1 |
| Short Strike Breach Rate | 0.9% | 0.9% | 0 |
| Unresolved Trades | 0 | 0 | 0 |
| Per valid trading day | +1.96 | +0.04 | +1.92 |

Break-even win rate *(computed)*: 67.4% (v1 69.1%).

### Paired comparison (same days)

106 trades are identical in both versions. The differences:

| Day | v1 | v2 | Cause |
|---|---|---|---|
| 05-04 | PUT, TAKE_PROFIT 10:30, +45.8 | PUT, STOP_LOSS 11:20, −84.6 | VIX 1.0 at 10:30 rejected; the fake take-profit is gone |
| 06-23 | PUT, STOP_LOSS 10:25, −307.1 | PUT, TAKE_PROFIT 12:30, +40.4 | VIX 154 at 10:25 rejected; the fake stop-loss is gone |
| 06-29 | CALL, TAKE_PROFIT 10:20, +52.8 | CALL, TAKE_PROFIT 10:15, +61.5 | VIX −240 at 10:15: v1 held unpriced, v2 priced at the 10:10 value |
| 07-02 | PUT entered 10:05, −129.0 | PUT entered 10:00, −123.9 | VIX −63 at 10:00: v1 blocked the entry, v2 used the 09:55 value |
| 07-07 | no trade | CALL 10:05, TAKE_PROFIT 10:35, +49.6 | `vixOpen` 15.87 (09:35) instead of 483; the call score reached 5 |

Net effect of the five: +280. Correcting the two fabricated exits accounts for +217 (−130 on 05-04, +347 on
06-23); the other three add +63.

Changed evaluation steps occur only on days with a rejected point: whole days on 05-29, 06-25 and 07-07 (corrected
`vixChange` and `emDay`), the trade paths on 05-04 and 06-23, and 1–3 steps on the others. On 06-02, 06-10, 06-18
and 08-26 the rejected points are before 10:00 and change nothing.

### CALL vs PUT

| Side | Trades | Win rate | Net | Expectancy | Profit factor |
|---|---|---|---|---|---|
| CALL | 49 | 67% | +70 | +1.4 | 1.05 |
| PUT | 62 | 71% | +216 | +3.5 | 1.14 |

### By period and month *(computed)*

| Period | Trades | Win rate | Net | Expectancy | Profit factor |
|---|---|---|---|---|---|
| 04-01 to 08-31 | 69 | 62% | −475 | −6.9 | 0.79 |
| 09-01 to 11-24 | 42 | 81% | +761 | +18.1 | 2.10 |

| Month | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|
| Trades | 9 | 15 | 15 | 15 | 15 | 16 | 20 | 6 |
| Net | +140 | −361 | −449 | +21 | +174 | +138 | +356 | +268 |

## 5. Entry Quality Analysis

- 59 of 111 trades entered at 10:00 (expectancy +0.5), against +4.9 for later entries (52 trades).
- 35 days without a trade: 24 below the threshold, 11 data-insufficient (walls missing).
- Stop-losses: 30 of 34 were still out of the money at exitBy, and 12 more than 0.5 EM away.

## 6. Rule Effectiveness Analysis

The period split from A001, recomputed on v2 *(computed; expectancy per trade, both sides)*:

| Period | Wall TRUE | Wall not TRUE | Score 5 | Score ≥ 6 | Gamma TRUE | Gamma not TRUE |
|---|---|---|---|---|---|---|
| 04-01 to 08-31 | 36, +11.1 | 33, −26.5 | 50, −13.8 | 19, +11.3 | 56, −10.6 | 13, +9.1 |
| 09-01 to 11-24 | 35, +16.6 | 7, +25.6 | 25, +28.0 | 17, +3.6 | 21, +5.8 | 21, +30.4 |

- **Wall rule and score ≥ 6:** still positive in the first half and reversed in the second (on 7 trades for
  wall FALSE). D004 stays INCONCLUSIVE.
- **Positive gamma changed.** In v1, its first-half reading was the opposite (TRUE −9.6, not TRUE −17.7): the
  fabricated −307 trade sat in the "not TRUE" group. In v2, gamma TRUE is worse in both halves. One bad trade was
  enough to flip a rule's subgroup result. This makes the gamma ablation (E003) more interesting, but it is still
  an observation, not a contribution.

## 9. Diagnosis — status after E001

| ID | Title | Status before | Status now | Note |
|---|---|---|---|---|
| D001 | Impossible VIX values pass as valid | SUPPORTED | **CONFIRMED** | E001: all known points rejected; the two exits they decided are corrected |
| D002 | The 2× stop exits trades that would have recovered | SUSPECTED | SUSPECTED | 30 of 34 stops still out of the money at exitBy; untested |
| D003 | Model prices are about 1.7× real fills | SUSPECTED | SUSPECTED | unchanged (1.71 on 20 trades) |
| D004 | Rule effects reverse between periods | INCONCLUSIVE | INCONCLUSIVE | wall and score unchanged; gamma now consistent in direction (above) |
| D005 | Results depend on the period | SUSPECTED | SUSPECTED | first half −475, second +761; May and June are the losing months |
| D006 | Entries crowd at 10:00 | SUSPECTED | SUSPECTED | 59 of 111 at 10:00, +0.5 vs +4.9 |
| D007 | The opening VIX is not validated | SUPPORTED | **CONFIRMED** | E001: `vixOpen` from accepted points; 05-29, 06-25 and 07-07 corrected |

### Diagnosis D008 — The collector writes other indexes into the VIX field

- Category: DATA_QUALITY
- Severity: MEDIUM (handled by E001, but not at the source)
- Status: SUPPORTED
- Confidence: HIGH

#### Observation

At each rejected point, the `vix` value is close to the same point's `add` or `tick` (478/498/492, 154/159,
1224/1228). On 08-26 the `tick` field holds the VIX value (15.6) instead.

#### Impact

E001 catches the out-of-range cases, but a substituted value that happens to lie within 50% of the real VIX (for
example ADD near 20) would pass. The collector should be fixed at the source.

#### Verification Method

Check the collector code, outside TradeEvo.

## 11. Recommended Next Step

1. The user decides on E001 and on version 2 as the official baseline.
2. Diagnostic capability (no decision changes): full-horizon observation after exit, the entry and strike layers,
   no-trade day analysis, descriptive facts, a pricing hash in the manifest.
3. E004 with asymmetric price errors, then E005 and E009, each against v2.

## 13. Final Recommendation

**TEST_CANDIDATE** (E001 accepted as a data fix; next, the entry experiments on the v2 baseline)

### Human Decision

APPROVED (2026-11-29): E001 accepted; version 2 is the official baseline.
