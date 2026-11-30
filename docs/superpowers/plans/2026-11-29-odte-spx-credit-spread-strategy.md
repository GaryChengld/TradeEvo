# ODTE-SPX Credit Spread Strategy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A TradeEvo strategy class that scores SPX 0DTE call/put credit spreads every 5 minutes, backtests them over the raw daily files, and answers a one-time real-time question with the same `evaluate` function.

**Architecture:** One package, `com.tradeevo.strategies.odtespx`, in `tradeevo-app`. A parsed day (`DayData`) is cut at time T into a `MarketView` (facts plus data quality). `Evaluator.evaluate(view, state)` returns a `Decision`. `BacktestReplay` drives it over each day, and the strategy class formats the results. The pricing package gains a single-leg delta. `tradeevo-core` does not change.

**Tech Stack:** Java 25, Spring Boot 3.5, Jackson, JUnit 5, AssertJ. Build with `./mvnw`, with `JAVA_HOME="C:\Program Files\Java\jdk-25.0.4.1"`, from Bash with `< /dev/null`.

**Spec:** `docs/superpowers/specs/2026-11-29-odte-spx-credit-spread-strategy-design.md` (v2). Section numbers below (§) refer to it.

## Global Constraints

- **Do not commit or push.** The user asked for the work to stay uncommitted (CLAUDE.md). Skip every "commit" step that a skill adds.
- `tradeevo-core` stays unchanged. Existing pricing results must not move: `ModelComparisonTest` and `ZeroDteOptionPricerTest` pins stay green.
- **Times:** exchange time (America/New_York), `HH:mm`.
- **Candles:** a candle is usable at T only if `t ≤ T − 5 min`. A history point is usable if `time ≤ T` and `time < 16:00`. `daily_stats` is never read.
- **GEX:** usable only if `market_summary.timestamp`, converted to New York time, has the file's date and a time ≤ T.
- **Settings defaults (§9):**
  - Session: entryStart 10:00, entryEnd 15:00 (both inclusive), exitBy 15:45, stepMinutes 5, maxEntriesPerDay 1.
  - Entry: scoreThreshold 5, shortDelta 0.10, width 10, strikeStep 5, minCredit 0.75, enforceMinCredit false.
  - Exits and costs: takeProfitFraction 0.25, stopLossMultiple 2.0, slippage 0.05, commission 0.
  - Data: maxSpx/Vix/AddAgeMinutes 10, trace false.
  - `points` is required. Unknown settings keys are errors.
- **Results:** every price and delta is labelled a model estimate in `assumptions` and in the real-time `warnings`.
- **Strategy contract:** a singleton with no per-run fields, no randomness and no wall clock (`Strategy` Javadoc).

## Review Focus

1. **Free-text `gamma_regime`:** from mid-year it is prose, such as "Predominantly negative modeled dealer gamma…". The `gammaRegime` fact must be normalized to `positive`, `negative` or `mixed` so that `positive-gamma` keeps working. The test goes in Task 3.
2. **History that stops mid-day:** 04-02 has history only to 12:23. Later T values must report `vix`/`add: STALE` and open nothing. An open position then follows the §8.4 fallback, not a crash. Tests go in Tasks 3 and 5.
3. **Evaluation request without `settings.asOf`:** T comes from the data (§5.3), and the latest candle is not usable until T ≥ t + 5. The test goes in Task 6.
4. **An open real position whose `strike` is in the wrong order or malformed:** for example a put given as "6490/6500". Parse it by option type, as in `trades.py`: short = lower strike for a call, higher for a put. Anything unparseable is a clear `IllegalArgumentException` naming `positions[i].strike`. The test goes in Task 6.
5. **No strike within reach:** with a huge VIX, no strike reaches delta ≤ 0.10 within 200 steps. Strike selection then returns empty, and the side gets no wall points and no entry. Do not loop forever or throw. The test goes in Task 4.

---

### Task 1: Single-leg delta in the pricing package

**Files:**
- Modify: `tradeevo-app/src/main/java/com/tradeevo/pricing/BlackScholes.java`, `ZeroDteOptionPricer.java`, `BlackScholesSpreadPricer.java`
- Create: `tradeevo-app/src/main/java/com/tradeevo/pricing/OptionDeltas.java`
- Test: `tradeevo-app/src/test/java/com/tradeevo/pricing/BlackScholesTest.java`, `ZeroDteOptionPricerTest.java`

**Interfaces:**
- Produces:
  - `static double BlackScholes.delta(double spot, double strike, double sigma, double years, double rate, double dividend, OptionType type)`
  - `double ZeroDteOptionPricer.delta(double spx, double strike, double vix, LocalTime now, OptionType type)`
  - `public interface OptionDeltas { double delta(double spx, double strike, double vix, LocalTime now, OptionType type); }`, implemented by `BlackScholesSpreadPricer`. The empirical pricer does not implement it.

- [ ] **Step 1: Write failing tests.**
  - `BlackScholesTest.deltaMatchesClosedForm`: S=5000, K=5050, sigma=0.15, years=60/(252·390), r=q=0. The call delta equals `N(d1)` within 1e-12, and put delta = call delta − 1.
  - `deltaAtExpiryIsZeroOrOne`: with years=0, a call with S>K gives 1 and with S<K gives 0; a put with S<K gives −1 and with S>K gives 0.
  - `deltaWithZeroSigmaIsForwardIntrinsicStep`: with sigma=0, a call with S>K gives 1.
  - `ZeroDteOptionPricerTest.deltaUsesTheSameSigmaAsPrice`: with `SHIPPED_BS`, SPX 6000, VIX 20, 12:00 and K=6050, the call delta equals `BlackScholes.delta` with the sigma implied by `price`. Find that sigma by bisecting `BlackScholes.price` to the pricer's price, and match within 1e-6. Also add a check that the call delta at K=6050 is greater than at K=6100.
- [ ] **Step 2: Run the tests and confirm they fail.** Run `./mvnw -q -pl tradeevo-app -am test -Dtest='BlackScholesTest,ZeroDteOptionPricerTest' -Dsurefire.failIfNoSpecifiedTests=false < /dev/null`. Expected: compile errors because `delta` is not defined.
- [ ] **Step 3: Implement.**
  - Use the same input checks as `price`, and `d1` as in `price`.
  - Call delta = `e^{-q·years}·N(d1)`; put delta = `e^{-q·years}·(N(d1)−1)`.
  - When years ≤ 0 or sigma = 0, return the step function of the (forward) intrinsic.
  - In `ZeroDteOptionPricer`, move the sigma expression into a private `sigma(spx, strike, vix, now, years)` used by both `price` and `delta`.
- [ ] **Step 4: Run the whole pricing test package.** Expected: everything passes, including the unchanged `ModelComparisonTest` pins.

### Task 2: Settings, validation and the strategy skeleton

**Files:**
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/OdteSettings.java`, `OdteSpxCreditSpreadStrategy.java`
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/OdteSettingsTest.java`

**Interfaces:**
- Produces:
  - `record OdteSettings(...)`. It has one component per Global Constraints setting, using `LocalTime` for times, plus `Map<String, Integer> points`, `JsonNode pricing` and `LocalTime asOf` (nullable).
  - `static OdteSettings parse(JsonNode settings)`: applies the defaults. It assumes `errors()` returned nothing.
  - `static List<String> errors(JsonNode settings)`: every §8.5 rule. Messages are prefixed `settings.<key>: `.
  - Action constants in `OdteSpxCreditSpreadStrategy`: `GATE`, `SCORE_CALL`, `SCORE_PUT`, `SCORE_BOTH`, `CLOSE`.
  - `@Component public class OdteSpxCreditSpreadStrategy implements Strategy`, with constructor `(SpreadPricers pricers)`.
  - `validate(config)` returns, in order:
    - `OdteSettings.errors`;
    - rule checks (§7.1): unknown action → `rules[i].action: must be one of GATE, SCORE_CALL, SCORE_PUT, SCORE_BOTH, CLOSE`; a SCORE rule without points → `settings.points.<name>: required for rule <name>`; an extra key → `settings.points.<key>: no SCORE rule with this name`;
    - `pricers.validate(settings.pricing, "settings.pricing")`;
    - if the resolved model is not `black-scholes`: `settings.pricing.model: must be black-scholes (strike selection needs option deltas)`.
  - `run` throws `UnsupportedOperationException` until Task 6.

- [ ] **Step 1: Write failing tests**, each asserting `errors(...)` contains the exact message.
  - `defaultsApplyWhenOmitted`: `parse(json("{'points':{}}"))` gives exitBy 15:45, shortDelta 0.10, width 10, trace false.
  - `rejectsUnknownKey`: `settings.foo: unknown setting`.
  - Bad orderings:
    - `entryStart` 15:00 with `entryEnd` 10:00 gives `settings.entryEnd: must be after entryStart`.
    - `exitBy` before `entryEnd` gives `settings.exitBy: must be after entryEnd`.
    - `exitBy` after 16:00 gives `settings.exitBy: must be at or before 16:00`.
  - `widthMustBeAMultipleOfStrikeStep`: width 7, step 5 gives `settings.width: must be a multiple of strikeStep (5)`.
  - Range messages:

    | Setting | Bad value | Message |
    |---|---|---|
    | shortDelta | 0 or 0.5 | `must be > 0 and < 0.5` |
    | takeProfitFraction | 1 | `must be > 0 and < 1` |
    | stopLossMultiple | 1 | `must be > 1` |
    | slippage | −0.01 | `must be >= 0` |
    | stepMinutes | 0 | `must be > 0` |
    | maxEntriesPerDay | 0 | `must be >= 1` |
    | maxAddAgeMinutes | 0 | `must be > 0` |
    | entryStart | "10am" | `must be HH:mm` |
    | enforceMinCredit | "yes" | `must be a boolean` |
    | points.x | "two" | `must be an integer` |
    | points (missing) | — | `settings.points: required` |

  - Strategy validation tests in `OdteSettingsTest`, using `new OdteSpxCreditSpreadStrategy(new SpreadPricers(AppTestSupport.PRICING_FILE, MAPPER))`: one each for the three rule/points messages above and for the empirical-model message.
- [ ] **Step 2: Run and confirm they fail** (the classes are missing).
- [ ] **Step 3: Implement.** Use `ParamKind`-style parsing by hand: Jackson `isNumber`, `isBoolean`, and `LocalTime.parse` with a `HH:mm` formatter. Collect every error rather than stopping at the first. The `asOf` key is allowed here (§5.3) and is optional.
- [ ] **Step 4: Run and confirm they pass.**

### Task 3: Day parsing, the view at T, facts and data quality

**Files:**
- Create in `strategies/odtespx/`: `DayData.java`, `MarketView.java`, `Quality.java`, `GammaRegime.java`
- Test: `DayDataTest.java`, `MarketViewTest.java`, `GammaRegimeTest.java`

**Interfaces:**
- Produces:
  - `record Candle(LocalTime t, double o, double h, double l, double c, double vwap)`, nested in `DayData`.
  - `record Point(LocalTime time, Double vix, Double add)`. A field is null when it is absent, null or non-numeric.
  - `record Gex(Double callWall, Double putWall, String regimeText, OffsetDateTime timestamp)`, which may be all null.
  - `record OpenPosition(OptionType type, double shortStrike, double longStrike, double entryPrice, int quantity, LocalTime entryTime)`.
  - `record DayData(LocalDate date, List<Candle> candles, List<Point> history, Gex gex, List<RealPosition> positions, String dataError)`, where `record RealPosition(int index, LocalTime entryTime, boolean open, OpenPosition position)`. It exposes:
    - `int entriesAtOrBefore(LocalTime t)`
    - `Optional<OpenPosition> openPosition()`
    - `String dataError()`: null when fine, otherwise for example `"candles_5m: duplicate or out-of-order t at index 12"`.
  - `static DayData parse(LocalDate date, JsonNode content)`. When `date` is null (evaluation), use the first 10 characters of the top-level `timestamp` if they parse as `yyyy-MM-dd`, else null.
    - Candles keep only entries where o, h, l, c and vwap are finite numbers. The others are dropped, and dropping them makes nothing INVALID at day level.
    - Times `HH:mm`; history points with time ≥ 16:00 are dropped.
    - A `market_summary` that is not an object, or has no `gex_data`, gives an empty `Gex`.
  - `enum Quality { VALID, MISSING, STALE, INVALID }`.
  - `record DataPoint(Quality status, Double value, LocalTime sourceTime)`.
  - `static String GammaRegime.normalize(String text)`:
    - null or blank → null;
    - lower-cased, trimmed text starting with `mixed` or `neutral` → `mixed`;
    - otherwise whichever of `positive` / `negative` appears first;
    - neither → `mixed`.
  - `final class MarketView`, built by `static MarketView at(DayData day, LocalTime t, OdteSettings s, LocalTime close)`:
    - `DataPoint spx()`, `vix()`, `add()`
    - `Quality walls()`: VALID only if both walls are present and the GEX timestamp passes the GEX rule. MISSING otherwise, including when the date is null.
    - `Map<String, Object> facts()`: every §6 fact except the strike, credit and wall-comparison facts, which Task 4 adds. Omit a fact when an input is not VALID. `time` is a `"HH:mm"` string, `minutesToClose` uses `close`, and `gammaRegime` is normalized.
    - `boolean requiredForEntryValid()`
    - `Map<String, Object> qualityReport()`: per item `{status, ageMinutes}`.
    - `List<Candle> usableCandles()`
  - Field rules:
    - SPX: value = last usable candle `c`, source time = its `t`; age = T − t.
    - VIX and ADD: last usable point with the field set; age = T − time.
    - Age > max gives STALE, no usable value gives MISSING, and a value ≤ 0 gives INVALID (SPX and VIX only).
    - `vixOpen` = first point with time ≥ 09:30 that has `vix`.
    - `change30mPct` and `addChange30m` use the latest observation at or before (source time − 30 min). Omit them if there is none.

- [ ] **Step 1: Write failing tests.** Build small in-memory JSON days with `AppTestSupport.json`.
  - `vwapIsTakenFromTheLastUsableCandleNotReweighted`: two candles with vwap 100 and 102 and volumes 1 and 3. At T = second t + 5, `facts.vwap` is 102.
  - `candleIsUsableOnlyFiveMinutesAfterItsLabel`: a candle t=10:00; at T=10:04 there is no `spx` (MISSING); at T=10:05 `spx` is VALID with age 5.
  - `staleWhenOlderThanMax`: last ADD at 12:23; at T=12:34 it is STALE with age 11.
  - `pointsAfterTAreIgnored` (the no-look-ahead test): change every candle and point after T in a copy of the day; `facts()` and `qualityReport()` at T are equal.
  - `gexAfterTIsMissing`: timestamp `2026-04-02T10:30:00-04:00` gives walls MISSING at 10:25 and VALID at 10:30. A timestamp on a different date gives MISSING all day.
  - `marketSummaryAsStringGivesMissingWalls`.
  - `duplicateCandleTimeIsADataError`, and the same for out-of-order history.
  - `GammaRegimeTest`, one input per line:
    - `"positive"` → positive
    - `"Predominantly negative modeled…"` → negative
    - `"mixed/model-dependent; positive…"` → mixed
    - `"neutral/uncertain"` → mixed
    - `"positive gamma near premarket spot; … mixed"` → positive
    - `null` → null
  - `exhaustionFacts`: candles rising from low 100 to high 130 and then 3 lower candles. Check `minutesSinceHigh = 15` and `rallyFromLowEm = (spx − 100)/emDay`, with emDay as defined in §6.
- [ ] **Step 2: Run and confirm they fail.**
- [ ] **Step 3: Implement** to the interfaces above.
- [ ] **Step 4: Run and confirm they pass.**
- [ ] **Step 5: Spec note.** Add the `gammaRegime` normalization rule to §6 of the spec.

### Task 4: Strike selection, scoring and the entry decision

**Files:**
- Create in `strategies/odtespx/`: `StrikeSelector.java`, `Evaluator.java`, `Decision.java`, `TradingState.java`
- Test: `StrikeSelectorTest.java`, `EvaluatorEntryTest.java`

**Interfaces:**
- Consumes: `OptionDeltas`, `SpreadPricer`, `MarketView`, `OdteSettings`, `RuleSet`.
- Produces:
  - `record Candidate(SpreadDirection direction, double shortStrike, double longStrike, double shortDelta, double price)`.
  - `Optional<Candidate> StrikeSelector.select(SpreadDirection d, double spx, double vix, LocalTime t)`:
    - First strike: one grid step out of the money from `floor(spx/step)·step` for a call, or from `ceil(spx/step)·step` for a put.
    - Walk outward until |delta| ≤ shortDelta, for at most 200 steps.
    - The long strike is `width` further out.
    - If the spread price is not finite or not in [0, width], return empty.
  - `record TradingState(Optional<Position> position, int entriesToday)`, where `record Position(SpreadDirection direction, double shortStrike, double longStrike, double entryCredit, LocalTime entryTime)`.
  - `record Decision(String decision, SpreadDirection side, Candidate candidate, int callScore, int putScore, Map<String, String> ruleResults, String reason, List<String> warnings, Map<String, Object> facts, Map<String, Object> quality, Map<String, Candidate> candidates, Double markPrice, String exitReason)`:
    - `decision` is one of OPEN, NO_TRADE, HOLD, CLOSE.
    - `reason` is one of: `OUTSIDE_ENTRY_WINDOW`, `MAX_ENTRIES_REACHED`, `DATA_INSUFFICIENT: <item>=<status>,...`, `DATA_ERROR: ...`, `GATE_FAILED: <names>`, `BELOW_THRESHOLD`, `TIED_SCORES`, `INVALID_PRICE`, `MIN_CREDIT` (only when enforced), or null when opening.
  - `Evaluator(RuleSet rules, OdteSettings s, StrikeSelector selector, SpreadPricer pricer, LocalTime close)`, with `Decision evaluate(MarketView view, TradingState state)`.
    - Holding: delegate to the exit logic (Task 5; until then return HOLD).
    - Not holding: follow §7.3 steps 1–7 in that order.
      - Always compute the scores, even when steps 1–2 reject, so the trace keeps them.
      - `ruleResults` holds the raw Truth name per rule. A rule counts when it is TRUE, or UNKNOWN with `onUnknown` MATCH. FAIL throws `UnknownFactsException`.
      - Facts get the Task 3 facts plus `callShortStrike`, `putShortStrike`, `callCredit`, `putCredit`, `callShortAboveWall` and `putShortBelowWall` (the last two only when walls are VALID and a candidate exists).
      - The fill credit is `price − slippage`. If it is ≤ 0, reject with INVALID_PRICE.
      - If `price < minCredit`, add the warning `estimated credit X.XX is below minCredit 0.75`, formatted `%.2f`.

- [ ] **Step 1: Write failing tests.**
  - `StrikeSelectorTest.firstStrikeAtOrBelowTargetDelta`: shipped pricer, SPX 6000, VIX 20, 11:30. The call short strike has |delta| ≤ 0.10, and the strike one step closer has |delta| > 0.10. The long strike is short + 10. Do the same for the put (long = short − 10).
  - `StrikeSelectorTest.emptyWhenNoStrikeWithin200Steps`: VIX 2000 → empty.
  - `EvaluatorEntryTest` builds a view from a JSON day whose facts give call rules worth 6 and put rules worth 2, using the §9 rules parsed via `RuleFactory`. The cases:
    - opens CALL with callScore 6, putScore 2, reason null;
    - both sides at 6 → `TIED_SCORES`;
    - both sides at 4 → `BELOW_THRESHOLD`;
    - ADD STALE → reason starts with `DATA_INSUFFICIENT: add=STALE`;
    - T=15:00 opens, T=15:05 → `OUTSIDE_ENTRY_WINDOW`;
    - `entriesToday` 1 → `MAX_ENTRIES_REACHED` while scores are still computed;
    - credit 0.40 with enforceMinCredit false → OPEN plus the minCredit warning; with true → `MIN_CREDIT`;
    - a GATE rule `Compare vix < 10` that is false → `GATE_FAILED: <name>`.
- [ ] **Step 2: Run and confirm they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run and confirm they pass.**

### Task 5: Exits and the daily backtest replay

**Files:**
- Modify: `strategies/odtespx/Evaluator.java` (exit branch)
- Create: `strategies/odtespx/BacktestReplay.java`, `Trade.java`
- Test: `EvaluatorExitTest.java`, `BacktestReplayTest.java`

**Interfaces:**
- Produces:
  - Exit branch of `evaluate`, used when a position is held:
    - If SPX or VIX is not VALID, or the price is not finite in [0, width], return HOLD with reason `DATA_INSUFFICIENT…` or `INVALID_PRICE`.
    - Otherwise mark = price. Then: mark ≥ entryCredit × stopLossMultiple → CLOSE `STOP_LOSS`; else mark ≤ entryCredit × takeProfitFraction → CLOSE `TAKE_PROFIT`; else T ≥ exitBy → CLOSE `TIME`; else HOLD.
  - `record Trade(LocalDate date, SpreadDirection side, double shortStrike, double longStrike, LocalTime entryTime, double entryFill, double entryPrice, LocalTime exitTime, Double exitFill, String exitReason, Double netPnl, int callScore, int putScore, Map<String,String> ruleResults, double shortDelta, double spxAtEntry, double vixAtEntry, Map<String,Object> entryQuality, double mae, double mfe, boolean breached, Double exitDistanceEm, double maxMoveTowardShortEm, int lateMinutes)`.
  - `record DayResult(LocalDate date, List<Trade> trades, List<Decision> trace, String dataError, DaySummary summary)`, where `DaySummary(int maxCallScore, LocalTime maxCallAt, int maxPutScore, LocalTime maxPutAt, boolean opened, String mainReason)`. `mainReason` is the most frequent NO_TRADE reason, ties broken by first occurrence.
  - `DayResult BacktestReplay.replay(DayData day)`:
    - T runs from entryStart by stepMinutes to exitBy, inclusive.
    - If a position is still open after exitBy, keep stepping until `close`. The first CLOSE is reason `TIME_LATE`, with `lateMinutes` = T − exitBy.
    - Still open at close: settle at intrinsic from the last candle of the whole day (any t). Reason `SETTLED_AT_CLOSE`, exit fill = intrinsic (no slippage) and only 2 commission fills.
    - No candle after the entry time at all: `UNRESOLVED`, with exitFill and netPnl null.
    - The entry fill is price − slippage; a normal exit fill is `max(0, mark + slippage)`.
    - netPnl = (entryFill − exitFill)·100 − fills·commission, where fills is 4, or 2 for a settlement.
    - MAE/MFE are taken over the marks at each priced check, in dollars: `max(0, max(mark − entryFill))·100` and `max(0, max(entryFill − mark))·100`.
    - Breach, exit distance and max move use candles with entry T < t ≤ exit T. The EM at entry is `spx·vix/100·√(minutesLeft/(252·390))`.
    - A day with `dataError` returns no trades and no trace.

- [ ] **Step 1: Write failing tests.**
  - `EvaluatorExitTest`, with entryCredit 1.00:
    - mark 3.00 → `STOP_LOSS`;
    - mark 0.30 → `TAKE_PROFIT`;
    - mark 0.50 at 15:45 → `TIME`;
    - mark 0.50 at 12:00 → HOLD;
    - SPX STALE → HOLD with `DATA_INSUFFICIENT: spx=STALE`.
  - `BacktestReplayTest` uses synthetic days built so that the call opens at 10:00. Pass a fixed `SpreadPricer` lambda and a fixed `OptionDeltas` lambda so the marks are exact.
    - `takeProfitTradeHasExactPnl`: price 1.00, then 0.25 at 10:30. entryFill 0.95, exitFill 0.30, netPnl 65.0 with commission 0. With commission 0.65, netPnl is 62.40.
    - `oneEntryPerDay`: after a 10:30 take-profit, nothing opens again.
    - `timeLateWhenDataMissingAtExitBy`: no candles between 15:35 and 15:50 → closes at 15:50 as `TIME_LATE` with lateMinutes 5.
    - `settledAtCloseWhenNeverPriceableAgain`: history ends at 12:23 → `SETTLED_AT_CLOSE` at intrinsic from the 16:00 candle.
    - `unresolvedWithoutLaterCandles` → netPnl null.
    - `dataErrorDaySkipped`.
    - `traceHasOneEntryPerStep`: 10:00–15:45 gives 70 decisions while holding nothing.
    - `backtestEqualsRealTimeAtSameT`: the backtest's decision at 11:30 equals a direct `evaluate` on a view cut at 11:30 with the same state.
- [ ] **Step 2: Run and confirm they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run and confirm they pass.**

### Task 6: Results, real-time mode and the real-trade comparison

**Files:**
- Modify: `strategies/odtespx/OdteSpxCreditSpreadStrategy.java` (`run`, `description`)
- Create: `strategies/odtespx/BacktestMetrics.java`, `ResultJson.java`
- Test: `BacktestMetricsTest.java`, `OdteSpxCreditSpreadStrategyTest.java`

**Interfaces:**
- Consumes: everything above. `ResolvedPricer` comes from `pricers.create(settings.pricing)`. Its `pricer()` is cast to `OptionDeltas`, which validate guarantees. `close` is `LocalTime.parse(parameters.time.expiration)`.
- Produces:
  - `static Map<String, Number> BacktestMetrics.of(List<DayResult> days)` with these keys. Resolved trades are those with netPnl non-null.

    | Group | Keys |
    |---|---|
    | Counts | `trades`, `callTrades`, `putTrades`, `tradesPerDay` |
    | Results | `winRate`, `netPnlTotal`, `expectancy`, `avgWin`, `avgLoss`, `profitFactor` (total wins / |total losses|; −1 when there are no losses, because metrics cannot hold infinity), `maxLoss`, `maxDrawdown`, `maxLosingStreak` |
    | Holding | `avgHoldMinutes`, `avgMae`, `avgMfe`, `breachRate` |
    | Exit reasons | `exits.STOP_LOSS`, `exits.TAKE_PROFIT`, `exits.TIME`, `exits.TIME_LATE`, `exits.SETTLED_AT_CLOSE`, `unresolved` |
    | Data quality | `daysWithDataErrors`, `entriesBelowMinCredit`, `stepsDataInsufficient` |

  - Grouped statistics go in `details.groups`, not metrics. Each group gives `{trades, winRate, avgPnl}` per bucket:
    - `byScore` (the opening side's score);
    - `byTime` (10–11, 11–12, 12–13, 13–14, 14–15, by entry hour);
    - `byVix` (<15, 15–20, 20–25, ≥25);
    - `bySide`.
  - BACKTEST `run`:
    - Parse each `DataFile` and call `replay`.
    - details:
      - `trades` (§10.2);
      - `days` (summaries);
      - `groups`;
      - `dataErrors` (`[{date, error}]`);
      - `dataQuality`: per item, counts of MISSING, STALE and INVALID over the steps;
      - `realTrades`: §11, per file position, as `{date, side, strikes, entryTime, realEntryPrice, modelPrice, modelToReal, callScore, putScore, strategyDecision, strategySide, sameSide}`, evaluated at the exact entry minute with an empty state;
      - `trace`: only when the trace setting is on.
    - `assumptions`: `pricing` (the `ResolvedPricer.parameters()`), `slippage`, `commission` ("per contract per leg per fill"), `quantity` 1, `candleRule` "t <= T - 5min", `gexRule`, `freshness` {...}, and `prices` "model estimates, not real fills".
    - warnings: one line per data-error day.
  - EVALUATION `run`:
    - Exactly one DataFile. T = `settings.asOf`, or else the earlier of (latest candle t + 5 min) and (latest history time).
    - State comes from `DayData` positions.
    - details are the §10.4 object. Add `markPrice` and `unrealizedPnl` = (entryPrice − (mark + slippage))·100·quantity when holding. The `warnings` array always contains `prices and deltas are model estimates`.
    - metrics: `callScore`, `putScore`.

- [ ] **Step 1: Write failing tests.**
  - `BacktestMetricsTest` on three hand-built trades (+65, −200, +40):
    - netPnlTotal −95, winRate 2/3, profitFactor 105/200, maxLosingStreak 1;
    - maxDrawdown 200 (the peak 65 falls to −135);
    - expectancy −31.666…;
    - one UNRESOLVED trade is counted in `unresolved` and excluded from all of the above.
  - `OdteSpxCreditSpreadStrategyTest`:
    - `evaluationWithoutPositionReturnsOpenOrNoTradeWithEstimatesWarning`: inline JSON day, asOf 11:30.
    - `evaluationWithOpenPositionReturnsHoldOrClose`: a position with strike "6490/6500" PUT counts short 6500 and long 6490. This covers Review Focus 4.
    - `evaluationCountsClosedTradesTowardMaxEntries`: one CLOSED position entered at 10:25 gives NO_TRADE `MAX_ENTRIES_REACHED` at 11:30.
    - `evaluationAsOfDefaultsFromData`: latest candle 11:25 and latest point 11:32 give T = 11:30.
    - `malformedStrikeNamesThePosition`: `"strike": "abc"` fails the run with a message containing `positions[0].strike`.
    - `backtestOverTwoSyntheticDaysProducesMetricsDetailsAndAssumptions`, run through `StrategyEngine.create(List.of(strategy))`.
- [ ] **Step 2: Run and confirm they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run and confirm they pass.**

### Task 7: Example config, a real-data run and the docs

**Files:**
- Create: `strategies/odte-spx-credit-spread/odte-spx-credit-spread.json`, the §9 config verbatim with `"trace": true`.
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/ExampleConfigTest.java`
- Modify: the spec, adding a §18 "实现说明" section with anything the implementation settled (normalization, `profitFactor` −1, the 200-step limit).

- [ ] **Step 1: Write the test.** `ExampleConfigTest.exampleConfigIsValid`: `engine.validate(config)` returns an empty list.
- [ ] **Step 2: Run the full build.** Run `./mvnw -q test < /dev/null` from the repo root. Expected: BUILD SUCCESS, with every existing test still green.
- [ ] **Step 3: Run the real data.**
  1. `./mvnw -q -pl tradeevo-app -am package -DskipTests < /dev/null`
  2. `java -jar tradeevo-app/target/tradeevo.jar backtest --config strategies/odte-spx-credit-spread/odte-spx-credit-spread.json --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out <scratchpad>/results`
  3. Expected: status COMPLETED, 17 missing dates warned, and `daysWithDataErrors` 0.
  4. Report the trade count, net P&L, exits by reason and the real-trade comparison summary to the user, as diagnostics, not conclusions.
- [ ] **Step 4: Leave everything uncommitted.** Run `git status` and confirm only the new and modified files are listed.
