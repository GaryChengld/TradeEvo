# ODTE-SPX Credit Spread Strategy

**Version:** V000, historical (formerly version 3; config in [`history/V000.json`](history/V000.json)). The current
strategy is [V002](../spx-v002/V002.json). Text below and earlier research records that say "version 3" mean V000.
**Class:** `com.tradeevo.strategies.odtespx.OdteSpxCreditSpreadStrategy`
**Design:** `docs/superpowers/specs/2026-11-29-odte-spx-credit-spread-strategy-design.md` (in Chinese, with full detail)

## What it does

The strategy sells SPX same-day-expiry (0DTE) credit spreads: a bear call spread above the market or a bull put
spread below it. It scores both sides every 5 minutes and opens the side whose score reaches the threshold.

- It is advisory. It never places orders, and the user decides whether to trade.
- Backtest and real-time mode share one decision function. A backtest replays each trading day as a series of
  real-time evaluations, 5 minutes apart.
- Version 1 is a deliberately simple baseline to backtest, diagnose and improve. It is not tuned to be profitable.
  Every score item, point value, threshold, time window, delta, width and exit limit is set in the JSON.

## Running it

```
java -jar tradeevo-app/target/tradeevo.jar backtest \
     --config strategies/odte-spx-credit-spread/history/V000.json \
     --from 2026-04-01 --to 2026-11-24 --data-dir /home/gary/RawData/ODTE-SPX
```

The `--data-dir` value is an example for the current development machine; use the directory that holds `rawdata/` on
yours.

The result JSON goes to `--out`, or to `tradeevo.results-dir` when `--out` is omitted; there is no default. Set the
property as a JVM option (`java -Dtradeevo.results-dir=... -jar ...`) or as the environment variable
`TRADEEVO_RESULTSDIR`. Arguments after `backtest` go to the command, so `--tradeevo.…` does not work there. On the
current development machine the directory is `/home/gary/Data/ODTE-SPX/backtest-results`.

The config's `dataset` is `rawdata`, so days are read from `{data-dir}/rawdata/yyyy-MM-dd.json`. With
`"trace": true` the result file is about 28 MB for the full date range.

In real-time mode (the engine's one-shot evaluation), the request body carries today's file up to now.
`settings.asOf` (`HH:mm`) sets the evaluation time; set it to the time of the request. Without it, the
evaluation time is the later of two values, the latest candle time plus 5 minutes and the latest intraday point,
and the result carries a warning. Taking the later one means a feed that stopped early shows as `STALE`. Neither
choice can detect both feeds stalling together, which only `asOf` can.

Real time knows only whether a position is open at T (user, 2026-12-02). With one open it advises HOLD or CLOSE;
without one it evaluates the entry, and the user decides whether to open. There is no daily entry count in real time.
A position counts as open at T if it was entered at or before T and still had contracts open then: its open quantity
now, plus any exits after T. `positions` missing, null or `[]` means no position; any other type is an error (the
request fails, HTTP 422). The `exitTime` values end in
`Z`, but they are New York time and are read that way.

## Input data

There is one JSON file per trading day. All times are New York exchange time. These are the parts the strategy
reads:

| Path | Used for |
|---|---|
| `market_data.spx.candles_5m[]` | SPX price, day high/low, VWAP (the `vwap` field is the cumulative intraday VWAP) |
| `market_data.other_indexes_history[]` | VIX and NYSE ADD snapshots, about every 5 minutes |
| `market_summary.gex_data` | `call_wall`, `put_wall`, `gamma_regime` |
| `market_summary.timestamp` | Decides whether the GEX data was available at the evaluation time |
| `positions[]` | Real-time mode only: the position open at T (from `entryTime`, `quantityRemaining` and `exits[]`). The backtest does not read it (real trades are ignored) |

`daily_stats` is never used, because it is written after the close.

### No look-ahead

At evaluation time T, the strategy may use only the following:

- **Candles** with `t ≤ T − 5 min`. A candle's `t` is the **start** of its 5-minute bar (confirmed 2026-12-02, see
  "Timestamp conventions" below), so the bar labelled `t` is complete at `t + 5`. The rule therefore uses exactly the
  bars complete by T: at 10:00 the last one is labelled 09:55 (09:55–10:00), whose close is the price at 10:00. Using
  `t ≤ T` would look 5 minutes ahead.
- **Intraday points** with `time ≤ T`. Points at or after 16:00 are ignored.
- **GEX** only if `market_summary.timestamp` is on the file's date and at or before T. Otherwise the walls and
  gamma regime count as missing.

### Timestamp conventions (confirmed 2026-12-02)

From the collector's code (`0DTE-Copilot`: `server/src/services/marketData.ts`, `fetchSpxReplayData`;
`tools/tv_feed.py`) and the archive 04-01..11-24:

| Data | `t` / `time` means | Value |
|---|---|---|
| SPX `candles_5m` | Start of the 5-minute bar (Yahoo Finance bar time, written unchanged). `09:30` = 09:30–09:35; `15:55` = 15:55–16:00, the last real bar | OHLC of the bar; `v` is SPY volume |
| SPX `16:00` candle | Not a 5-minute bar: the closing print after the close (tiny range, mostly volume 0) | Close = the day's close |
| `other_indexes_history` (VIX, ADD, TICK) | Start of a 1-minute TradingView bar, polled every 5 minutes at :x0:10 | Close of that bar at the poll: the minute label and the actual capture differ by about 10 seconds |
| `daily_stats.o` | The open of the Yahoo daily bar when that bar exists; otherwise the open of the first kept 5-minute bar; 0 when both are missing | Not a verified official open in every file: on a fallback day it equals the first kept bar's open (09:35 on days without the 09:30 bar) |

- **Alignment.** A point at `time` X matches the SPX close of the candle labelled X − 5 (or the open of the candle
  labelled X), not the candle labelled X, whose close is 5 minutes later. The engine's rules above align them.
- **Missing opening bar.** On 77 of 148 days the 09:30 candle is absent: the collector drops a bar whose ^GSPC volume
  is 0 or missing, so the first candle is 09:35–09:40. These days do not use another convention (D013a). The 09:35
  open is then not the session open (0 of 77 days equal `daily_stats.o`).
- **VWAP** is cumulative from the first kept candle, with SPY volume. On days without the 09:30 candle it starts at
  09:35.

**Data policy (user, 2026-12-02).** The current data format is accepted as it is, and unreasonable data is
ignored rather than repaired:
- Without a 09:30 candle, the 09:35 candle is the first candle (`spxOpen`, `emDay` and the day's extremes start
  there).
- A rejected VIX point (see "VIX validation") is skipped. The latest accepted point is used, which is normally the one
  5 minutes earlier, and it turns STALE after `maxVixAgeMinutes`.

No collector change is planned (D013).

**Freshness.** Each required input records when its value was produced. A value older than
`maxSpxAgeMinutes`, `maxVixAgeMinutes` or `maxAddAgeMinutes` (default 10) is `STALE`. Every input has one of
four statuses: `VALID`, `MISSING`, `STALE` or `INVALID` (not a finite number, or SPX ≤ 0).

### VIX validation (version 2)

The collector sometimes writes another index's value into the `vix` field (for example
`vix 478, add 498, tick 492`). Every VIX point of the day, pre-market points included, is checked once, in file
order, against itself and earlier points only:

| Check | Condition |
|---|---|
| `OUT_OF_RANGE` | below `vixMin` (5) or above `vixMax` (100) |
| `JUMP` | more than `maxVixStepChange` (0.5, that is 50%) away from the last accepted value |
| `NEW_LEVEL` | an in-range point within `maxVixStepChange` of the jump just before it: the jump is real, and the new level is used from this point on. The jump point itself stays rejected |
| `ACCEPTED` | everything else; the first point of the day is checked against the range only |

Rejected points keep their raw value and are listed in `details.vixRejections`. Every VIX-derived value uses only
accepted points:
- `vix` is the latest accepted point, with its own age, so it turns `STALE` after `maxVixAgeMinutes`;
- `vixOpen` is the first accepted point at or after 09:30, with its time in `vixOpenTime`;
- `vixChange` and `emDay` come from those, and strikes and prices use the same `vix`.

A check never changes when later points arrive, and `vixOpen` is never rewritten later in the day. Known limit: on
a day without pre-market points (6 of 147 days), an in-range bad first point would be accepted and would stay
`vixOpen`.

When a step's latest VIX point was rejected, the step's VIX quality says so (`"rejected": {time, value, reason}`).
With a position open, the spread is then priced at the last accepted VIX, or held as
`DATA_INSUFFICIENT: vix=STALE` if that value is too old.

**Data errors.** If a day has duplicate or out-of-order candle or intraday times, it is skipped and reported.
In the 2026 data this applies to 04-01 and 04-02. Times written as `9:30` or with a full-width colon (`09：35`)
are accepted.

## Facts computed at each step

These are the field names the JSON rules refer to.

| Fact | Definition |
|---|---|
| `spx`, `spxOpen`, `vwap` | Last usable candle close, first candle open, last usable cumulative VWAP |
| `spxVsVwapPct` | (spx − vwap) / vwap × 100 |
| `changeFromOpenPct`, `change30mPct` | % change from the open and from the candle 30 minutes earlier |
| `dayHigh`, `dayLow`, `minutesSinceHigh`, `minutesSinceLow` | Extremes so far, and minutes since each was set |
| `emDay` | Expected daily move at the open: spxOpen × vixOpen/100 × √(1/252) |
| `rallyFromLowEm`, `dropFromHighEm` | (spx − dayLow) / emDay and (dayHigh − spx) / emDay |
| `vix`, `vixOpen`, `vixOpenTime`, `vixChange` | Latest accepted VIX, first accepted VIX at or after 09:30 and its time, and the difference |
| `add`, `addChange30m` | Latest NYSE ADD, and its change over 30 minutes |
| `callWall`, `putWall`, `distCallWallPts`, `distPutWallPts` | GEX walls and the SPX distance to each |
| `gammaRegime` | `positive`, `negative` or `mixed`, normalized from the free-text `gamma_regime` |
| `callShortStrike`, `putShortStrike`, `callCredit`, `putCredit` | Candidate short strikes and model credits for both sides |
| `callShortAboveWall`, `putShortBelowWall` | Short call ≥ call wall; short put ≤ put wall |
| `time`, `minutesToClose` | T as `HH:mm`, and the minutes left to the close |

A missing fact makes the rules that use it UNKNOWN, and an UNKNOWN rule scores nothing.

## Diagnostic facts (version 3)

Version 3 adds diagnostic output only. No rule uses the new facts, so no decision, trade or P&L changes from
version 2. Verified: the official v3 run `20261201-032900-a25a579d` (commit `55d93eb`) matches the official v2 run
in every existing field (`scripts/compare-diagnostic-runs.py`, A005). Version 3 is the official baseline since
2026-11-30. Design:
`docs/superpowers/specs/2026-11-30-odte-spx-v3-diagnostic-facts-design.md`. A new fact is left out when it cannot be
computed (the same as an existing missing fact), and it is never NaN or Infinity.

**Look-back rule.** "N minutes ago" is measured from the actual time S of the current value (not from T): the last
usable point with time in `[S − N − 5, S − N]`. If there is none, the fact is missing; no earlier point stands in.
Rejected VIX points are never used as a reference. The 5-minute tolerance is fixed.

| Fact | Definition |
|---|---|
| `vixChange15mPct`, `vixChange30mPct` | % change of the accepted VIX over 15 and 30 minutes |
| `addChange15m` | Change of NYSE ADD over 15 minutes |
| `addChange30mStrict` | Change of ADD over 30 minutes with the strict look-back above. The existing `addChange30m` is unchanged and can use a much earlier reference point |
| `spxChange30mPts`, `spxChange30mEm` | SPX change over 30 minutes, in points and divided by `emDay` |
| `trendEfficiency30m` | \|P6 − P0\| / Σ\|Pi − Pi−1\| over seven consecutive 5-minute closes; 0 (not missing) on a flat window. It has no direction |
| `realizedVol30m` | √Σ ri² of the six log returns of the same seven closes; not annualized |
| `realizedVsImplied30m` | `realizedVol30m` / (vix/100 × √(30 / (252 × 390))). Descriptive only |
| `openingRangeHigh`, `openingRangeLow`, `openingRangePts`, `openingRangeEm` | High, low and range of the first six 5-minute candles, and the range divided by `emDay` |

**Trade fields.** Each trade gains `entryFacts` (a copy of the facts at the opening step, available without
`trace`) and a full observation of the underlying from entry to `exitBy`, whatever the exit time. None of it uses
option prices.

| Field | Definition |
|---|---|
| `entryEmPts` | The trade's entry expected move in points; every EM field below divides by it |
| `horizonExpectedBars`, `horizonObservedBars`, `horizonComplete` | Candle labels expected from the first 5-minute grid point at or after entry to `exitBy − 5` (the bars that start at or after entry; D015), how many exist and are valid, and whether all do |
| `horizonMaePts`, `horizonMfePts` | Largest move against and toward the position, never negative. MAE: calls use the highest high, puts the lowest low; MFE: calls use the lowest low, puts the highest high. `…Em` versions too |
| `horizonMinDistancePts`, `horizonMinDistanceEm` | Smallest distance to the short strike (positive = out of the money, 0 = touched, negative = crossed) |
| `horizonBreached` | true if any candle touched or crossed the short strike; false only if the horizon is complete; otherwise null |
| `nearShortBarCount` | Candles whose distance is at most 0.25 × `entryEmPts` (a descriptive constant, not a parameter) |
| `distanceAt30mEm`, `distanceAt60mEm`, `distanceAt120mEm` | Distance to the short strike at entry + N minutes, in EM; null past `exitBy` |
| `closeDistancePts`, `closeDistanceEm`, `closeOtm` | Distance and out-of-the-money flag at the last candle of the day |

Run-level additions: `details.factCoverage` (each new fact as `{available, total, coverage}` for the entry window,
the eligible entry steps and the actual entries, plus look-back exact/extended counts and `notYetAvailable`) and
`manifest.assumptions.pricingHash` (SHA-256 of the effective pricing configuration).

**Limitations.**
- **Early-day gaps are structural.** By the `t ≤ T − 5` rule, the 30-minute SPX facts first exist at 10:05 (first
  candle 09:30) or 10:10 (first candle 09:35), and the opening range at 10:00 or 10:05. In version 2, 53.2% of
  trades opened at 10:00, so these facts are missing for many real entries. `notYetAvailable` separates this from
  data gaps. The opening range comes from the first six candles, not from the labels 09:30–09:55, because the first
  candle is 09:30 on some days and 09:35 on others. On the 09:35 days the opening bar is missing (D013a), so the
  range there covers 09:35–10:05.
- **Horizon window (D015).** Runs made before D015, including the official version 3 run
  `20261201-032900-a25a579d`, used labels in `(entry, exitBy − 5]`, which left out the bar starting at entry (for
  example 10:00–10:05). The engine now uses the bars starting at or after entry: from the first 5-minute grid point at
  or after entry, seconds included, to `exitBy − 5`. A corrected run becomes the diagnostic baseline only with the
  user's approval. `horizonComplete` means "every 5-minute bar in the window is present and valid", not "observed every
  minute".
- **Incomplete horizons.** MAE, MFE, minimum distance and `nearShortBarCount` describe only the candles observed. No
  valid candle means null, never "did not touch". `nearShortBarCount` counts 5-minute candles; it is not time spent
  near the strike. Candles with non-positive or non-finite prices, `high < low` or a close outside the range are not
  counted as observed (new facts only; existing facts are unchanged).
- **`realizedVsImplied30m`** scales a roughly 30-day implied volatility to 30 minutes. That is an approximation, not
  the 0DTE implied volatility, and it uses the current VIX, not the VIX from 30 minutes ago. A ratio above 1 does not
  mean options are cheap, and below 1 does not mean selling is favorable. It has no threshold.
- **Close outcome.** The last candle counts only if its label is within `close − 5 ≤ t ≤ close` (15:55 or 16:00 by
  default); otherwise the three close fields are null, including on early-close days. `closeOtm` approximates expiry
  using the last candle. It is not the official settlement price, so it does not decide a trade's expiry P&L.
- **Data issues are not fixed here.** The VIX field errors (D008) still affect the VIX change facts, and abnormal
  volume on 2026-11-30 (D009) distorts cumulative VWAP, which may change which trades were selected. Both are
  recorded for A005.

## Entry

### Score items (version 1)

Each item is a rule in `rules`. Its `action` says which side it scores, and its points are set in
`settings.points`.

| Rule | Side | Condition | Points |
|---|---|---|---|
| `call-below-vwap` | call | `spxVsVwapPct < 0` | 2 |
| `call-up-exhaustion` | call | `rallyFromLowEm ≥ 0.5` and `minutesSinceHigh ≥ 20` | 2 |
| `call-vix-rising` | call | `vixChange > 0` | 1 |
| `call-add-weak` | call | `add < 0` | 1 |
| `call-short-above-wall` | call | `callShortAboveWall` is true | 2 |
| `put-above-vwap` | put | `spxVsVwapPct > 0` | 2 |
| `put-down-exhaustion` | put | `dropFromHighEm ≥ 0.5` and `minutesSinceLow ≥ 20` | 2 |
| `put-vix-falling` | put | `vixChange < 0` | 1 |
| `put-add-strong` | put | `add > 0` | 1 |
| `put-short-below-wall` | put | `putShortBelowWall` is true | 2 |
| `positive-gamma` | both | `gammaRegime` is `positive` | 1 |

Each side can score at most 9 points, and the threshold (`scoreThreshold`) is 5. Two more actions are allowed:
`GATE`, where every gate rule must hold before scoring, and `CLOSE`, an extra exit condition checked while a
position is held. Version 1 uses neither.

### Decision, in order

1. Do not open if T is outside the entry window `[entryStart, entryEnd]` (both ends included), a position is
   already open, or `maxEntriesPerDay` entries were already made today.
2. Do not open if SPX, VIX, ADD, the call wall or the put wall is not `VALID` (reason `DATA_INSUFFICIENT`), or a
   gate fails.
3. Score both sides. If only one side reaches the threshold, open it. If both do, open the higher score. On a
   tie, do not open.
4. Do not open if the model price is not a positive finite number, or the credit after slippage is ≤ 0.
5. A credit below `minCredit` adds a warning. It blocks the entry only when `enforceMinCredit` is true.

Scores are still computed and traced while a position is open, but they do not change the decision.

### Strikes

- **Short leg:** step away from the money by `strikeStep` and take the first strike whose |delta| ≤ `shortDelta`.
  The search stops after 200 steps.
- **Long leg:** `width` points further out.
- **Delta:** Black-Scholes, using the same volatility as the price model (VIX-scaled, with a time term and put
  skew).

## Pricing and costs

- **Prices:** every spread price comes from the shared pricing model (`config/pricing-models.json`, Black-Scholes
  plan B). `settings.pricing` can override its parameters. Only the Black-Scholes model is accepted, because
  strike selection needs delta.
- **Fills:** entry fill = model price − `slippage`; exit fill = model price + `slippage`, never below 0.
- **Commission:** per contract, per leg, per fill. A normal trade pays 4 × `commission`. A trade settled at the
  close pays 2 × `commission`.
- **Size and P&L:** one spread per trade. Net P&L = (entry fill − exit fill) × 100 − commission.

All prices and deltas are model estimates, not real quotes.

## Exits

A position is checked every 5 minutes. The first condition that holds closes it, checked in this order:

| Reason | Condition | Default |
|---|---|---|
| `STOP_LOSS` | spread price ≥ entry credit × `stopLossMultiple` | 2.0: the spread doubles, a loss of about one credit |
| `TAKE_PROFIT` | spread price ≤ entry credit × `takeProfitFraction` | 0.25: 75% of the credit is kept |
| `CLOSE_RULE: <rule>` | the first `CLOSE` rule that matches | none in version 1 |
| `TIME` | T ≥ `exitBy` | 15:45 |

After `exitBy` (when the spread could not be priced at `exitBy`), every exit is a time exit, recorded as
`TIME_LATE`, even if the price has crossed a stop-loss or take-profit limit by then.

**When the spread cannot be priced** (SPX or VIX not `VALID`, or the price is outside 0…width):

- **Before `exitBy`:** hold and try again at the next step.
- **At `exitBy`:** keep trying every 5 minutes until the close. The first successful price closes the trade as
  `TIME_LATE`, and the delay is recorded.
- **Still unpriced at the close:** settle at intrinsic value against the day's last candle close
  (`SETTLED_AT_CLOSE`).
- **No SPX at all after entry:** the trade is `UNRESOLVED`. It is listed separately and left out of P&L.

## Settings reference

| Setting | Default | Rule |
|---|---|---|
| `entryStart`, `entryEnd`, `exitBy` | 10:00, 15:00, 15:45 | `HH:mm`, entryStart < entryEnd < exitBy ≤ the pricing expiration |
| `stepMinutes` | 5 | > 0 and ≤ 390 |
| `maxEntriesPerDay` | 1 | ≥ 1; in real-time mode this counts today's real entries, closed ones included |
| `scoreThreshold` | 5 | > 0 |
| `shortDelta` | 0.10 | 0 < x < 0.5 |
| `width`, `strikeStep` | 10, 5 | > 0; width must be a multiple of strikeStep |
| `minCredit`, `enforceMinCredit` | 0.75, false | ≥ 0 |
| `takeProfitFraction` | 0.25 | 0 < x < 1 |
| `stopLossMultiple` | 2.0 | > 1 |
| `slippage`, `commission` | 0.05, 0 | ≥ 0 |
| `maxSpxAgeMinutes`, `maxVixAgeMinutes`, `maxAddAgeMinutes` | 10 | > 0 |
| `vixMin`, `vixMax` | 5, 100 | vixMin > 0, vixMax > vixMin. Data validation, not a trading parameter: do not tune it on P&L |
| `maxVixStepChange` | 0.5 | > 0 |
| `trace` | false (true in this config) | Record every evaluation step |
| `points` | (see the score table) | One entry for each SCORE rule, and no others |
| `pricing` | (shared model) | Optional pricing model overrides |
| `asOf` | (none) | Real-time mode only |

Unknown settings keys are rejected.

## Output

**Backtest metrics:**
- Trade count (call and put), win rate, net P&L, expectancy, average win and loss, profit factor, max loss,
  max drawdown, longest losing streak, average hold time, and exits by reason.
- Each trade's MAE and MFE.
- Price-free signal checks: how often the short strike was breached, and the distance to the short strike at
  `exitBy`, in expected-move units.
- VIX validation: `vixRejections` (rejected points), `stepsUsingEarlierVix` (steps whose latest VIX point was
  rejected), `holdStepsUsingEarlierVix` (those with a position open) and `holdStepsDataInsufficient` (steps that
  held a position because an input was missing or stale).

**Groups:** results are grouped by entry score, entry hour, VIX band and side.

**Details:**
- Every trade, with its score items and data sources.
- A one-line summary per day: best scores, whether it opened, and the main reason for not opening.
- A data-quality report; `dataQuality.vix.REJECTED` counts the steps that skipped a rejected VIX point.
- `vixRejections`: every rejected VIX point with its date, time, raw value, the reference it was compared with,
  and the reason.
- The assumptions: pricing parameters, slippage, commission unit and data-timing rules.
- The trace, when enabled.

**Real trades** are ignored by the backtest (user, 2026-12-02): `positions` is not parsed, and there is no
real-trade comparison. Runs before this change carry `details.realTrades` and 20 extra rule evaluations in
`ruleStats`; the decisions, trades and P&L are the same.

**Real-time result:** `OPEN`, `NO_TRADE`, `HOLD` or `CLOSE`, with the reason, side, strikes, estimated credit and
delta, both scores, each score item, the data quality and warnings. With an open position, it also gives the
current spread price.

Each entry in `items` explains one rule's result at T (the values below are illustrative):

```json
{
  "rule": "call-up-exhaustion", "action": "SCORE_CALL", "side": "call",
  "result": "UNKNOWN", "matched": false, "points": 2, "earned": 0, "onUnknown": "NO_MATCH",
  "condition": { "rule": "All", "params": { "rules": [
      { "rule": "Compare", "params": { "field": "rallyFromLowEm", "operator": ">=", "value": 0.5 } },
      { "rule": "Compare", "params": { "field": "minutesSinceHigh", "operator": ">=", "value": 20 } } ] } },
  "facts": { "minutesSinceHigh": 35, "rallyFromLowEm": null },
  "missingFacts": ["rallyFromLowEm"]
}
```

| Field | Meaning |
|---|---|
| `action`, `side` | The rule's action and the side it scores: `call`, `put`, `both`, or `gate` for a GATE rule |
| `result` | `TRUE`, `FALSE` or `UNKNOWN` |
| `matched` | Whether the rule counted, after applying `onUnknown` to an UNKNOWN result |
| `points`, `earned` | Points configured for the rule, and points it added to the score (null for a gate) |
| `condition` | The rule as written in the config |
| `facts` | The value of every fact the rule reads at T; null when the fact is not available |
| `missingFacts` | The facts that were not available, which is why a result is UNKNOWN |

For each side, the `earned` values add up to `callScore` or `putScore`.

## Baseline results (version 1, 2026-04-01 to 2026-11-24)

These are diagnostics on model prices, not real P&L.

| | |
|---|---|
| Trades | 110 (48 call, 62 put), on 110 of 146 usable days |
| Win rate | 69% |
| Exits | 76 take-profit, 34 stop-loss |
| Average win / loss | +42 / −94 |
| Net P&L | about +6, profit factor 1.00 |
| Max drawdown | 1,385 |
| Entry time | 96 of 110 trades open in the 10:00 hour; the threshold is reached early |

## Known limitations

- **Model prices run high for April–July.** On the user's real trades (measured before 2026-12-02; the comparison
  is no longer computed), the model price is about 1.7× the real fill, and the model's short-leg delta is higher than the user's (about 0.20 versus 0.10). P&L figures are only
  useful for comparing versions until the model is recalibrated.
- **Credits are small at delta 0.10.** The median model credit is about 0.64, so `minCredit` 0.75 is only a
  warning.
- **The sample is small.** There are 148 days and at most one trade per day. Tune on 2026-04-01 to 08-31 and keep
  09-01 to 11-24 as a holdout for scoring changes only. The pricing model, which picks strikes and sets fills and
  exits, was calibrated on 2026-11-02 to 11-19 quotes, inside that period. So the holdout is not out of sample for
  the whole strategy; that needs data after 2026-11-24 (or a pricing model calibrated without those days).
- **The exhaustion signal is crude.** It is only "0.5 EM off the low and no new high for 20 minutes".
- **The candle timestamp convention is unconfirmed.** The safe `t ≤ T − 5` rule delays data by 5 minutes on about
  half the days.

## Changing the strategy

Edit the JSON and raise `version` for each change that alters behavior, so the runs stay comparable. Change one
main idea at a time, and record what was tried and what it showed. Ideas to test next are in section 16 of the
design doc.

## Research

Analyses, diagnoses and experiments for this strategy are in this folder: start at
[research-index.md](research-index.md), with [lessons-learned.md](lessons-learned.md), `analyses/`,
`experiments/` and `reviews/`. The workflow and the analysis template are in [docs/research/](../../docs/research/README.md).
The first analysis, [A001](analyses/A001-baseline-analysis.md), found that impossible VIX values (such as 154)
pass as valid and decided two version 1 trades, including the largest loss.
