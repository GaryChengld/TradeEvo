# M002 — Independent feature effectiveness: research design

- Status: **APPROVED for an implementation plan** (second review, 2026-12-02; revision 2 adds the raw-scale partial
  check, the undefined-value rules and REVERSED in the order, and the window boundaries as acceptance cases).
  Nothing is implemented or computed.
- From: the user's request of 2026-12-02 and the A015 decision.
  - "Predicting direction" and "predicting adverse moves" are two separate questions.
  - Each indicator's incremental information over simple benchmarks is measured at fixed times and horizons.
- Category: ENTRY_SIGNAL
- **Fixed:**
  - version 3 stays the official baseline, and neither v3 nor the pricing model is changed;
  - existing raw data only;
  - price paths only, with no option prices or P&L;
  - development dates only (2026-04-01..08-31);
  - the reference period and the data after 2026-11-24 stay sealed.
- **Run:** the v3 diagnostic baseline `20261202-184054-98cce0f1` for its trace facts (as of each step, computed by
  the engine), plus the raw files of development dates for the candles and the TICK points.

## Why M002, and what it does not repeat

M001 found no edge of v3's scoring over a random side, and v3 follows the VWAP side on 62 of 69 entries. Before any
new rule or a simplified strategy is designed, M002 asks which existing indicators carry information, and about
what.
- **Not repeated:**
  - D005's day-level facts;
  - E007/E008's rule ablations;
  - D010's realized-volatility association with spread outcomes.

  Realized volatility appears only as a control.
- **New:** each indicator's association with the SPX path itself at fixed times. It is split into direction and
  adverse move, and measured as increments over simple benchmarks.

## Timing: signal at T, outcome from T + 5

- **Signal at T.**
  - The features are the engine's trace facts at the step T (and TICK, computed by the same as-of rule).
  - Intraday points (VIX, ADD, TICK) are labelled about 10 seconds before their actual capture (README, "Timestamp
    conventions"), so a point labelled T is in hand at about T + 10 s.
  - Features at T therefore include the point labelled T and anything derived from it.
- **Outcome from T + 5.**
  - Every outcome starts at the close of the candle labelled T, which ends at T + 5.
  - Everything the signal uses has arrived by then, so no information from the outcome window enters the signal.
- **SPX at T must be the candle ending at T.**
  - The engine's `spx` at T is the close of the last valid candle labelled ≤ T − 5. When it is VALID, it can still
    be an older candle.
  - A day enters a cell only if the candle labelled T − 5 exists and is valid **and** its close equals `facts.spx`
    at T. This way the normalization and the features use the same price.
  - The outcome's starting price is the close of the candle labelled T (at T + 5).
- **TICK** is computed with the engine's ADD rule: the latest point labelled ≤ T and at most 10 minutes old.
  `tickMean30m` is the mean of the points labelled in [T − 30, T] and needs at least 5 of the 7 grid points;
  otherwise it is missing.

## Cells (fixed times × horizons)

- **Times T:** 10:30, 11:00, 12:00 and 13:00. Each is analysed separately. 10:00 is left out, because its 30-minute
  look-backs are structurally missing.
- **Horizons H:**
  - 60 minutes (the outcome window runs from T + 5 to T + 65);
  - to `exitBy` (from T + 5 to 15:45).
- **Cells:** 4 × 2 = 8.

## Base sample and per-feature dates

- **Base sample of a time T:** the development days whose step T has `quality.spx` and `quality.vix` VALID and the
  SPX alignment above.
  - It does **not** require walls, ADD or the spread candidates. M002 studies the indicators themselves, so v3's
    entry requirements are not imposed.
- **Per-feature availability:**
  - ADD features need `quality.add` VALID;
  - wall and gamma features need `quality.walls` VALID;
  - TICK features need their own as-of rule;
  - every feature needs a finite value.
- **Common dates (point 3 of the review).** For each feature and cell, the analysis locks before scoring the days
  where four things are all valid:
  - the feature;
  - the outcome in both scales (below);
  - the control of the partial correlation;
  - the outcome's observability (candle validity only).

  The raw and partial correlations are both computed on exactly those days.

## Outcomes

**Two scales.** Every outcome is computed in both scales, because dividing by EM brings VIX into the outcome. On the
same points move, a higher VIX gives a smaller EM-scaled value.
- **The EM scale (primary):** EM_H = SPX_T × VIX_T / 100 × √(H / (252 × 390)), the implied move for the window.
- **The raw scale (check):** percent of SPX_T, with no VIX.

**Q1, direction.**
- R_H = the close of the candle ending at the window's end, minus SPX at T + 5, in EM_H. Positive means SPX rose.
- The end candle must exist and be valid, with no fall-back.
- R_pct is the same move in percent of SPX_T.

**Q2, adverse move (two-sided, direction-free).**
- X_H = max(highest high − SPX_{T+5}, SPX_{T+5} − lowest low) / EM_H, over the bars of the window. Every bar must
  exist and be valid.
- X_pct is the same excursion in percent of SPX_T.

**Window boundaries (exact; each is an acceptance test).**
- **The starting candle** is the one labelled T. It must exist and be valid for both questions. Its **close** is the
  starting price SPX_{T+5}. Its high and low are **not** part of X, since they happened before T + 5.
- **The window's bars** start at or after T + 5 and finish by the window's end: labels T + 5, T + 10, …, end − 5.
  - **Direction:** the end price is the close of the bar labelled end − 5.
  - **Risk:** X uses the highs and lows of exactly these bars.
- **H used for EM_H** is the window length, from T + 5 to the end.
- **Example, 10:30, 60 minutes:**
  - the start is the close of the 10:30 bar (at 10:35);
  - the window runs from 10:35 to 11:35;
  - the bars are labelled 10:35 … 11:30, and the last one is 11:30;
  - H = 60.
- **Example, 10:30, to 15:45:**
  - the window runs from 10:35 to 15:45;
  - the bars are labelled 10:35 … 15:40;
  - H = 310 minutes.

## Indicators (as of T; signs fixed in advance; + = bullish)

| Indicator | Direction features (signed) | Risk features (unsigned) |
|---|---|---|
| SPX | `spxChange30mEm`; `changeFromOpenPct`; `rallyFromLowEm` − `dropFromHighEm` | \|`spxChange30mEm`\|; `trendEfficiency30m`; `openingRangeEm` |
| VWAP | `spxVsVwapPct` (**the benchmark**, reported on its own) | \|`spxVsVwapPct`\| |
| VIX | −`vixChange`; −`vixChange15mPct`; −`vixChange30mPct` | `vix`; \|`vixChange30mPct`\| |
| ADD | `add`; `addChange15m`; `addChange30mStrict` | \|`add`\| |
| TICK | `tick`; `tickMean30m` | \|`tickMean30m`\| |
| Walls | wall skew = (\|`distCallWallPts`\| − \|`distPutWallPts`\|) / `emDay` | nearest wall distance = min(\|`distCallWallPts`\|, \|`distPutWallPts`\|) / `emDay` |
| Gamma | — | `gammaRegime` (positive / other): **descriptive only** |

- The engine's wall distances are signed (spot past a wall gives a negative value), so absolute distances are used.
- The gamma regime is reported as the median outcome per regime, with no classification.

## Measures and benchmarks

**Association.**
- In each locked cell, the Spearman rank correlation ρ between the feature and the outcome (R for direction, X for
  risk), on the common dates.
- **ρ̄:** the mean of ρ over the locked cells.
- **Uncertainty:** a day-level bootstrap of ρ̄ (2,000 resamples of days, seed 20261202). Each day's cells stay
  together, and **the locked cell set is fixed, not re-screened per resample.**

**Incremental information over simple benchmarks (partial Spearman on rank residuals, same common dates):**
- **Direction, baseline 1: no information.** The test is whether ρ̄ is different from 0.
- **Direction, baseline 2: the continuous VWAP deviation** (`spxVsVwapPct`). The partial ρ controlling for it
  measures what a feature adds beyond VWAP.
  - `spxVsVwapPct` itself is the benchmark row. It is reported with its raw ρ only, since a partial against itself
    is undefined.
  - A direction feature with |ρ| ≥ 0.95 against the VWAP deviation in a cell gives residuals too close to zero, so
    its partial is undefined in that cell.
- **Risk, baseline 1: the implied move.** It is built into the EM scale.
- **Risk, baseline 2: recent realized volatility.**
  - On the EM scale, the control is `realizedVsImplied30m`.
  - On the raw scale, the control is `realizedVol30m`, which carries no VIX.

**Undefined values.** A constant feature or control on a cell's common dates, residuals that are all zero, or a
correlation that cannot be computed makes that cell undefined for that measure.
- **At locking:** a cell that is undefined from feature or control values alone (known before outcomes) is not
  locked.
- **At scoring:**
  - If any **locked** cell has an undefined required correlation (raw or partial, either scale), the feature is
    **INSUFFICIENT**.
  - The cells that can be computed are still reported, with the undefined ones named.
- **In the bootstrap:**
  - A resample with any undefined cell among the fixed locked cells is discarded as a whole.
  - The interval is computed from the remaining resamples.
  - If more than 5 % are discarded, the feature is INSUFFICIENT.

**Scale check** (point 2 of the review). For every feature, ρ̄ and the partial ρ̄ are also computed on the raw
scale (R_pct, X_pct), on the same dates and cells. It is applied to all features: those built on VIX or EM (VIX
level and changes, `spxChange30mEm`, `rallyFromLowEm`/`dropFromHighEm`, `openingRangeEm`, the wall features) and
the others as well.

**Redundancy.** Within each time T, the Spearman correlations between all features of the same question. Pairs with
|ρ| ≥ 0.7 in at least 3 of 4 times are reported as redundant.

## Classification (exploratory, fixed before the run)

**Conditions** (each on the feature's locked cells and common dates):
- **EM strength (S):**
  - |ρ̄| ≥ 0.10;
  - the bootstrap 90 % interval of ρ̄ excludes 0;
  - ρ has the same sign in at least 6 locked cells;
  - the partial ρ̄ over the benchmark has the same sign as ρ̄, with |partial ρ̄| ≥ 0.05.
- **Raw-scale check (P):**
  - on the percent scale, ρ̄ has the same sign as the EM ρ̄, with |ρ̄| ≥ 0.05;
  - **and** the percent-scale partial ρ̄ (risk: controlling `realizedVol30m`; direction: controlling the VWAP
    deviation) has the same sign, with |partial ρ̄| ≥ 0.05.
- **Expected sign (E), direction only:** the sign of ρ̄ is the one fixed in advance (+ = a bullish feature predicts
  up). For risk, E always holds.

**Order** (the first matching row decides):

| Step | Result | Condition |
|---|---|---|
| 1 | INSUFFICIENT | Fewer than 6 locked cells (each with ≥ 60 common dates), an undefined required correlation in a locked cell, or more than 5 % discarded bootstrap resamples |
| 2 | CANDIDATE | S, P and E |
| 3 | REVERSED (direction only) | S and P, with the sign opposite to the expected one |
| 4 | SCALE-RELATED | S holds (either sign) but P fails. The report says which part of P failed: the raw-scale ρ̄, or the raw-scale partial. Risk changes both the outcome scale and the control, so a failure is not attributed to EM alone. Never promoted |
| 5 | WEAK | The same sign in at least 6 locked cells, but none of the above |
| 6 | NONE | Otherwise |

- **The VWAP benchmark row** uses the same order without any partial condition: raw ρ̄ only, on both scales. It is
  labelled as the benchmark.
- About 25 features are tested on one sample. A CANDIDATE is a hypothesis for M003 or for a simplified strategy,
  never a finding; it is confirmed only by a separately designed check.
- No threshold is changed after the run.

## Outputs

- **Per question and feature:**
  - the locked cells and their common-date counts;
  - ρ per cell, ρ̄ with its bootstrap interval;
  - the sign count;
  - the partial ρ̄;
  - the raw-scale ρ̄ and partial ρ̄;
  - the undefined counts;
  - the classification.
- **Direction:** the hit rate of sign(feature) against sign(R_H) per cell.
- **Risk:** the median X_H and X_pct in the top and bottom terciles per cell.
- **Gamma regime:** descriptive, the median outcomes by regime.
- The redundancy table, and a ranking of CANDIDATE and WEAK features per question.

## How it is computed

- **Script:** `scripts/m002-feature-effectiveness.py` and its tests. It reuses the M001 development guard
  (`dev_run`, `guarded_loaders`) and the D010/D012 candle helpers.
- **Development guard** (part of acceptance):
  - only a development-only copy reaches any outcome function;
  - both candle loaders and the raw TICK reader refuse dates after 2026-08-31, which is tested.
- **Checks:**
  - the SPX alignment (the T − 5 candle's close equals `facts.spx`) on every base-sample day;
  - the observability predicate (candle validity only) agrees with the outcome functions;
  - the locked cells and common dates are the same in the preview and in the scoring;
  - no read after 2026-08-31.
- **`--preview`** (entry conditions, candle validity and feature values only, no outcome):
  - the base sample per time, with the SPX alignment exclusions;
  - per feature and cell, the common dates and whether the cell is locked;
  - the undefined-at-locking cells;
  - TICK coverage.

  The test patches the outcome functions (R and X, both scales) to raise.
- **Output:** `research/M002/result-<commit>.md`, then an analysis with findings, evidence, limitations and rejected
  hypotheses, plus a lessons entry.

## Limitations

- **Small sample.** About 80 days per cell, so a ρ of about 0.1 has a wide interval. Most features will be WEAK or
  NONE unless the association is clear.
- **Multiple comparisons.** About 25 features × 8 cells. Sign consistency, the partial condition and the raw-scale
  check limit chance findings, but do not remove them.
- **Seen data.** The development period was used before, but these associations were not computed.
- **The engine's data policy applies:**
  - the first candle may be 09:35;
  - a rejected VIX point is replaced by the last accepted one;
  - days without walls lose only the wall features.
- **TICK** has no engine fact; its as-of rule is new and tested.
- **Labels with seconds.** The script floors point and candle labels to the minute, while the engine keeps the
  seconds when comparing with T (10:30:30 would count as 10:30 here). The development data has HH:MM labels only
  (implementation acceptance, 2026-12-02).

## Design calls for review

1. **Timing:** the signal at T (point labels about 10 seconds early, so the T point counts as in hand by T + 10 s);
   the outcomes from T + 5. SPX at T must be the close of the valid T − 5 candle, equal to `facts.spx`.
   `tickMean30m` needs at least 5 of 7 points.
2. **Two outcomes in two scales:** EM (primary) and percent of SPX (check). A result that holds only in the EM scale
   is SCALE-RELATED and is not promoted.
3. **Common dates per feature and cell:** the raw and partial correlations use the same days. The control is the
   continuous VWAP deviation; VWAP itself is the benchmark row.
4. **Cells:**
   - fewer than 6 locked cells gives INSUFFICIENT;
   - the cells are locked before scoring and not re-screened in the bootstrap;
   - the rules for undefined values are fixed.
5. **Sample:**
   - the base is the fixed-time days with valid SPX and VIX, and each feature uses its own availability; v3's entry
     requirements are not imposed;
   - the nearest wall uses absolute distances;
   - gamma regime is descriptive only.
6. **Data scope:** development only, guarded at both candle loaders and the TICK reader. The reference period and the
   data after 2026-11-24 stay sealed.

## First review (2026-12-02) — findings and changes

| # | Finding | Change |
|---|---|---|
| 1 | Signal time and outcome start not aligned; point labels ~10 s early; TICK mean needs a minimum | Signal at T, outcome from T + 5; SPX at T must be the valid T − 5 candle equal to `facts.spx`; `tickMean30m` needs at least 5 of 7 points |
| 2 | EM scaling brings VIX into the outcome and the control | Raw-scale check (percent of SPX) for every feature, with `realizedVol30m` as the raw control; EM-only results are SCALE-RELATED and not promoted |
| 3 | Raw and partial correlations on different dates; VWAP partial against itself | Common dates locked per feature and cell; the control is named the continuous VWAP deviation; VWAP is the benchmark row (raw only) |
| 4 | Cell coverage inconsistent with the 6-of-8 sign rule | Fewer than 6 locked cells gives INSUFFICIENT; cells locked before scoring, not re-screened per resample; undefined cases defined |
| 5 | Sample base and gamma | Base = valid SPX and VIX at the fixed time; per-feature availability; absolute wall distances; gamma regime descriptive |

## Second review (2026-12-02) — three rules added; approved for an implementation plan

| # | Point | Change |
|---|---|---|
| 1 | The percent check must also cover the partial correlation | P requires the raw-scale ρ̄ and the raw-scale partial ρ̄ (same sign, at least 0.05); the report names which part failed; a risk failure is not attributed to EM alone; the VWAP row keeps raw ρ̄ only |
| 2 | Undefined values after locking; REVERSED in the order | Any undefined required correlation in a locked cell gives INSUFFICIENT (computable cells still reported); resamples with an undefined cell are discarded and the interval uses the rest (more than 5 % gives INSUFFICIENT); REVERSED is step 3 and also needs P |
| 3 | Window boundaries as acceptance cases | The T-labelled bar must be valid; its close is the start but its high/low are not in X; the bars run T + 5 … end − 5; H = the window length (10:30 → 60 min: bars 10:35–11:30; to 15:45: H = 310) |
