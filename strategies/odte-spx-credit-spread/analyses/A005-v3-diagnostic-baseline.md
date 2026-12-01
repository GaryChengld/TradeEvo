# A005 — Version 3: diagnostic baseline and first reading of the new facts

All P&L figures are per one-lot spread, in dollars, on model prices (not real fills). Figures marked
*(computed)* come from `details.trades`, `details.trace`, `details.factCoverage` or the raw data, with scripts kept
outside the repository. Correlations are Spearman rank correlations (ρ) with the sample size n; with n below about
50 they are exploratory only.

## 1. Metadata

- Analysis ID: A005
- Strategy ID: `odte-spx-credit-spread`
- Strategy Version: 3 (version 2 plus diagnostic facts only; no decision change)
- Strategy Hash: `2401322c41b2…` (unchanged from v2: `version` is not part of the hash)
- Run ID: `20261201-032900-a25a579d`
  (`C:\Workspaces\sharedData\ODTE-SPX\backtest-results\20261201-032900-a25a579d.json`)
- Parent / Baseline Run ID: `20261130-041421-81f7c529` (v2 official baseline, A004)
- Experiment ID: none (diagnostic release; spec `docs/superpowers/specs/2026-11-30-odte-spx-v3-diagnostic-facts-design.md`)
- Dataset: `rawdata`
- Dataset Hash: `cd4d8831d7be397909a5a3802888d7a90ee6701cdd4b8b56faea6c1734e00291` (unchanged)
- Backtest Period: 2026-04-01 to 2026-11-24
- Engine Version / Commit: 0.1.0-SNAPSHOT, `55d93eb`
- Working Tree Status: clean (`engineDirty: false`)
- Pricing Model: black-scholes, parameters unchanged; `pricingHash` `c702a02074f5…` (new in v3)
- Analysis Date: 2026-11-30
- Analyst / LLM Model: Claude Opus 5.5 (`claude-opus-5-5`)
- Previous Analysis IDs: A001–A004. Reviews: R001–R005

## 2. Executive Summary

### Overall Assessment

Version 3 reproduces version 2 exactly. The compare script finds no difference in any decision, trade, existing
fact, rule result or metric, and only the expected new fields. It is fit to be the diagnostic baseline.

The new observations change where the losses appear to come from:

- **Exits, not entries, decide most losses.** 23 of the 34 stop-loss trades never touched the short strike before
  15:45, and 30 of 34 closed out of the money. Only 1 of the 34 had touched the strike while it was open. The
  stop fires on the model's mark well before the price threatens the strike.
- **That conclusion depends on the pricing model.** Holding every trade to the close would have made +2,855
  instead of +286 with model credits, but only +129 if real credits are 1.71× lower (D003). It also takes the tail
  risk of a full loss (06-10, −942).
- **The VIX and ADD changes (P1) show no association** with what the price did after entry (|ρ| ≤ 0.1 pooled, and
  the sign flips between periods). The descriptive evidence does not support the R003 P1 candidates (E010–E012) as
  the next step.
- **Realized volatility over the last 30 minutes** has a weak, same-direction association with later adverse
  movement (ρ 0.33, n 46). This is a hypothesis to test, not a finding.

### Key Strengths

- Exact behaviour preservation, verified field by field, from a clean commit.
- All 111 trades have a complete post-entry observation and a valid closing candle.
- The D009 volume problem did not change any entry decision (approximate check, section 3).

### Key Weaknesses

- The 30-minute SPX facts are missing at 59 % of entries, by design: most trades open at 10:00 (section 5).
- 111 trades on 111 different days; most subgroups are below 30.
- Pricing reliability is still LOW, and the main finding sits on it.

### Primary Research Priority

Pricing and exit before entry rules: E004 (pricing sensitivity) first, then the stop experiment E002 with the
new full-horizon fields as its pricing-independent check. E010–E012 are not recommended next.

## 3. Data Quality & Reliability

### Dataset Coverage

Unchanged from A004: 146 valid days, 2 skipped (data errors), 148 data dates, 90 dates without a file
(weekends, holidays and 17 trading days).

### Regression against v2 (R004-F14, R005-F06)

Command:

```
python scripts/compare-diagnostic-runs.py \
  C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261130-041421-81f7c529.json \
  C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json
```

| Check | Result |
|---|---|
| Dataset Match / Pricing Configuration Match / Trading Configuration Match | PASS / PASS / PASS |
| Candidate Clean Commit (added in `2b1bff9`, re-run on the same files) | PASS |
| Decision, trade, original fact, rule result, original metric differences | 0, 0, 0, 0, 0 |
| Unexpected field differences | 0 |
| Expected new fields / expected metadata changes | 131,460 / 5 (`runId`, `strategy.version`, `startedAt`, `finishedAt`, `manifest.engineCommit`) |
| Regression Result | **PASS** |

Size and time (R004-F15): trace 18.9 MB → 23.5 MB (+24.6 %, target ≤ 30 %); whole result 28.4 MB → 34.6 MB
(+21.9 %); the backtest took 14 s including JVM start (an earlier preview measured 3.6 s for the run itself
against 4.0 s for v2).

### Fact coverage *(computed, `details.factCoverage`)*

| Fact | At the 111 entries | Entry-window steps | Not yet available (steps) |
|---|---|---|---|
| `vixChange15mPct` / `addChange15m` | 108 / 108 | 97 % / 97 % | — |
| `vixChange30mPct` / `addChange30mStrict` | 99 / 100 | 97 % / 97 % | — |
| `spxChange30mPts`, `trendEfficiency30m`, `realizedVol30m` | 46 | 97.5 % | 221 |
| `spxChange30mEm`, `realizedVsImplied30m` | 46 | 95 % | 221 |
| `openingRange*` (Em) | 82 | 99 % (97 %) | 75 |

- Lookbacks were exact in about 97 % of the cases where a fact was present (e.g. `vixChange15mPct` 8,369 exact,
  269 extended by up to 5 minutes); SPX lookbacks were exact in all but one.
- Every missing SPX-history fact in the entry window is the structural "not yet available" kind, none is a data
  gap (checked on the final-review preview run).
- Trades: `horizonComplete` 111 of 111; `closeOtm` available 111 of 111. The 08-14 missing 13:15 candle falls on a
  day without a trade.

### D009 — abnormal candle volume *(computed from the raw data)*

The end-of-day candles (15:50–16:00) regularly carry 10–25× the day's median volume; that is the closing auction,
not an error. Inside the session (09:35–15:45), candles with more than 20× the day's median volume appear on **19
days, all from 2026-08-17 on** and none before, which points to a collector or source change in mid-August.

Effect on decisions, recomputed with each spike capped at the day's median volume (an approximation: the true
volume is unknown, and the VWAP is rebuilt from typical prices and shifted onto the provider's VWAP):

- 13 of the 19 days had a trade. On 12 the spikes came after the entry; on 11-24 one spike came before it and did
  not change the sign of SPX − VWAP at entry (−22.0 vs −27.2).
- On the 7 days checked in detail (the 6 days without a trade and 11-24), 17 evaluation steps flip the VWAP rule.
  None of them reaches a score of 5, so no entry would have been added or removed.

So far D009 has not changed the trade sample. The rule results it changes are on steps that could not open, but
any future rule with a lower threshold or more weight on VWAP would be exposed to it. It still needs fixing at the
source.

### Known Limitations

- The candle time convention is still unconfirmed (72 days start at 09:30, 79 at 09:35 in the whole data; 71 and
  77 in the period). The full-horizon fields use the conservative label convention, so `horizonComplete` means
  "complete under that convention" and breaches are approximate. Trades on the two kinds of days look alike
  (median `horizonMaeEm` 0.285 vs 0.258; 6 vs 9 horizon breaches), so the convention does not visibly bias them.
- `closeOtm` is a closing-candle proxy, not the official settlement.
- `realizedVsImplied30m` scales a 30-day VIX to 30 minutes; it is descriptive only.
- D008 is unchanged: an in-range wrong VIX value can still reach the VIX change facts.

### Reliability Assessment

- Data Reliability: **MEDIUM-HIGH** (unchanged). D009 does not affect entries so far; D008 is handled downstream.
- Pricing Reliability: **LOW** (unchanged), and now the binding constraint: the exit conclusions below depend on it.
- Statistical Confidence: **LOW** (111 trades; the 30-minute SPX facts exist for 46).
- Reproducibility: **HIGH** (clean commit, exact regression).

## 4. Performance Analysis

Identical to A004 by construction: 111 trades (49 call, 62 put), win rate 69.4 %, net +286.18, expectancy +2.58,
profit factor 1.10, average win +42.5, average loss −87.7, max drawdown 1,058.5, max losing streak 4, average hold
88 min, 34 stop-losses and 77 take-profits. The A004 tables (side, period, month, rules) still apply.

## 5. Entry Quality Analysis

These are pricing-independent outcomes from the full horizon (entry to 15:45), the first layer of evaluation.
Trades are one per day, so trade-level comparisons are also day-level.

### Underlying price movement *(computed)*

| Group | n | Breached by 15:45 | Median MAE (EM) | Median min. distance (EM) | Closed ITM |
|---|---|---|---|---|---|
| All | 111 | 15 | 0.27 | 0.47 | 7 |
| Winners | 77 | 4 | 0.15 | 0.55 | 3 |
| Losers | 34 | 11 | 0.57 | 0.10 | 4 |
| CALL | 49 | 6 | 0.27 | 0.43 | 1 |
| PUT | 62 | 9 | 0.28 | 0.49 | 6 |
| Development (04-01 to 08-31) | 69 | 11 | — | — | 5 |
| Reference (09-01 to 11-24) | 42 | 4 | — | — | 2 |

Fixed horizons (all 111 available, except 109 at 120 minutes): the median distance to the short strike stays near
0.72 EM at 30, 60 and 120 minutes and at the close. 16 trades were within 0.5 EM at 30 minutes, 28 at 120
minutes and 32 at the close; 33 trades had at least one 5-minute bar within 0.25 EM of the strike.

Winners and losers start at the same distance from the strike (median 0.71 vs 0.69 EM). What separates them is
the path after entry, not the strike placement.

### Entry timing *(computed)*

| Entry | n | Win rate | Net | Breached | Median MAE (EM) | Median distance at 60 min (EM) |
|---|---|---|---|---|---|---|
| 10:00 | 59 | 66 % | +30 | 7 | 0.32 | 0.70 |
| 10:05–10:55 | 38 | 79 % | +583 | 5 | 0.14 | 0.84 |
| 11:00 and later | 14 | 57 % | −327 | 3 | 0.34 | 0.65 |

The 10:00 entries have a longer horizon, so a larger full-horizon MAE is partly expected. But the fixed 60-minute
distance, which removes that effect, also favours 10:05–10:55. This supports D006 on pricing-independent data.
The 11:00+ group is too small to read.

### New entry facts against later movement *(computed; ρ with `horizonMaeEm`, positive = more adverse movement)*

| Fact | Side | n | ρ | Development / reference ρ |
|---|---|---|---|---|
| `vixChange15mPct` | CALL / PUT | 49 / 59 | 0.03 / 0.01 | consistent, near 0 |
| `vixChange30mPct` | CALL / PUT | 43 / 56 | −0.06 / 0.00 | near 0 |
| `addChange15m` | CALL / PUT | 48 / 60 | 0.07 / 0.08 | near 0 |
| `addChange30mStrict` | CALL / PUT | 44 / 56 | 0.08 / 0.08 | sign flips (CALL 0.19 / −0.20; PUT −0.13 / 0.23) |
| `realizedVol30m` | both | 46 | **0.33** | 0.45 (n 35) / 0.13 (n 11) |
| `realizedVsImplied30m` | both | 46 | **0.30** | 0.40 / 0.07 |
| `trendEfficiency30m` | both | 46 | 0.14 | 0.14 / 0.18 |
| `openingRangeEm` | both | 82 | 0.06 | 0.11 / −0.06 |
| `vix` (v2 fact, for comparison) | both | 111 | 0.18 | 0.26 / 0.03 |

- **VIX and ADD dynamics:** no association with later movement on either side, and the 30-minute ADD change
  reverses between periods. The winner and loser medians are also close. This is Level 1 evidence of absence; it
  does not prove the facts are useless as rules, but nothing here motivates them.
- **Realized volatility:** the only fact with a consistent direction. Split at the median of
  `realizedVsImplied30m`, the high half had 7 horizon breaches against 0 and a median MAE of 0.27 vs 0.19 EM, but a
  similar win rate (16 vs 17 of 23) and similar stop count (7 vs 6). The association does not show at the fixed
  30/60/120-minute distances (ρ ≈ 0), so it is about wider swings, not drift. It holds within 10:05–10:55 entries
  (ρ 0.31, n 32), so it is not just entry time. Level 2: a hypothesis (D010).
- **Selection bias (R005 12.3, 12.5):** all 46 trades with the 30-minute facts entered at 10:05 or later; none of
  the 59 10:00 entries has them. These trades were chosen by the v2 score, so the association may not hold for
  other entries.

### Missed Opportunities (no-trade days)

35 days without a trade: 24 below the threshold, 11 data-insufficient (walls missing). On 27 of them the best
score was 4, one point short. At 10:30, no-trade days had a flatter VIX (median 30-minute change −0.10 % vs
−0.62 %), weaker ADD and a wider opening range (0.34 vs 0.28 EM) than traded days. These are descriptive; no
hypothetical entries were simulated.

## 7. Loss Analysis

The 34 losses are all stop-losses.

| Outcome after the stop | n |
|---|---|
| Never touched the short strike through 15:45, closed out of the money | 22 |
| Never touched it through 15:45, closed in the money (05-06 CALL, by 0.1 pt on the 16:00 candle) | 1 |
| Touched it later, closed out of the money | 8 |
| Touched it later, closed in the money (06-10 PUT by 23 pt, 06-22 PUT 2.1, 07-02 PUT 1.8) | 3 |

Hold-to-close comparison (entry credit from the model, value at the closing candle's intrinsic):

| Assumption | All trades | The 34 stops |
|---|---|---|
| Actual exits (v2/v3) | +286 | −2,983 |
| Hold to close, model credit | +2,855 | +579 |
| Hold to close, credit ÷ 1.71 (D003) | +129 | — |

The stop loses most of its value to marks that the price path does not confirm. Whether that is a stop that is
too tight (D002) or a model that over-prices the spread as SPX moves (D003) cannot be separated here: with real
credits 1.71× lower, holding to the close is roughly break-even and adds full-loss days like 06-10. That is exactly
what E004 and E002 are for, and the full-horizon fields give them a pricing-independent check.

Of the 77 take-profits, 4 touched the strike after the exit and 3 closed in the money. The take-profit avoided
those.

## 9. Diagnosis — status after A005

| ID | Title | Status before | Status now | Note |
|---|---|---|---|---|
| D002 | The 2× stop exits trades that would have recovered | SUSPECTED | **SUPPORTED** | 23 of 34 stops never touched the strike; 30 of 34 closed OTM; only 1 had touched it while open. Profitability still unproven: it depends on D003 |
| D003 | Model prices are about 1.7× real fills | SUSPECTED | SUSPECTED | Now decisive: it flips the hold-to-close result from +2,855 to +129 |
| D006 | Entries crowd at 10:00 | SUSPECTED | **SUPPORTED** | 10:00 entries have a smaller distance at 60 minutes (0.70 vs 0.84 EM) than 10:05–10:55 entries, at the same starting distance |
| D009 | Abnormal SPX candle volume makes cumulative VWAP jump | SUSPECTED | **CONFIRMED** (as a data issue) | 19 days from 08-17; no entry decision changed (approximate check); fix at the source |
| D001, D004, D005, D007, D008 | | | unchanged | |

### Diagnosis D010 — Higher recent realized volatility precedes larger adverse moves

- Category: MARKET_REGIME
- Severity: LOW (hypothesis)
- Status: SUSPECTED
- Confidence: LOW

#### Observation

`realizedVol30m` and `realizedVsImplied30m` at entry have ρ 0.33 and 0.30 with the full-horizon MAE (n 46), the
same direction in both periods, and the high half of `realizedVsImplied30m` had all 7 of its group's breaches.

#### Impact

If it holds, a volatility condition could avoid the entries that come closest to the strike. It is not yet linked
to P&L (win rates are similar).

#### Verification Method

Not on this data: 46 trades, all after 10:00. Define a rule and its acceptance criteria before running it, run it
as a full backtest, and judge it on data after 2026-11-24 (PENDING_VALIDATION until then).

## 11. Recommended Next Step

1. The user decides whether v3 becomes the official baseline (diagnostic only; regression PASS).
2. **E004 (pricing sensitivity) first.** The main loss mechanism now depends on the pricing model.
3. **E002 (stop multiple) next,** judged on P&L under the E004 scenarios and on the full-horizon fields.
4. E005 (`entryStart` 10:30) and E009 remain relevant given D006.
5. Not recommended now: E010–E012 (no descriptive support for the VIX/ADD change facts). E007/E008 stay DEFERRED;
   because the static VIX/ADD rules also show no association, the ablations are the cheaper question if the rules
   are revisited.
6. Fix the collector for D008 and D009 at the source.

## 13. Final Recommendation

**INVESTIGATE_PRICING** (v3 accepted as a diagnostic baseline; pricing and exit before new entry rules)

### Human Decision

APPROVED (2026-11-30):

1. Version 3 is the official diagnostic baseline (run `20261201-032900-a25a579d`, commit `55d93eb`, regression
   PASS). All future experiments branch independently from it.
2. E004 (pricing sensitivity) is the next experiment: symmetric and asymmetric entry/exit errors; entry
   decisions, directions, strikes and absolute slippage preserved; expiration intrinsic values not scaled;
   rules and exit parameters unchanged; no extensive parameter search.
3. E002 is deferred pending E004. E002, E005 and E009 are re-prioritized after E004; the main objective is
   entry signal quality, not simulated exit performance.
4. No new diagnostic facts or rule changes during E004; its analysis is reviewed before the next experiment.
