# ODTE-SPX Strategy v3 (Diagnostic Facts) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the v3 diagnostic facts, full-horizon trade observations, `entryFacts`, fact coverage, `pricingHash` and a regression-compare script, without changing any v2 decision, trade, fact or metric.

**Architecture:** New calculations live in two new focused classes: `DiagnosticFacts` (per-step facts, called from `MarketView`) and `Horizon` (per-trade observation, called from `BacktestReplay.trade`). `FactCoverage` accumulates availability in `BacktestReplay` and is written to `details.factCoverage`. Existing code paths only gain appended output; no existing value is computed differently.

**Tech Stack:** Java 25, Spring Boot 3.5 multi-module Maven (`./mvnw`), JUnit 5 + AssertJ, Jackson; Python 3 standard library for the compare script (`unittest`).

**Spec:** `docs/superpowers/specs/2026-11-30-odte-spx-v3-diagnostic-facts-design.md` (Chinese; sections cited as §n below).

## Global Constraints

- **Never commit.** CLAUDE.md: "Never commit (or push) until the user explicitly asks." Every "commit" point in this plan is "leave uncommitted". The official v3 run (Task 8) needs a clean commit, so it waits for the user's permission.
- Build: `export JAVA_HOME="/c/Program Files/Java/jdk-25.0.4.1"` then `./mvnw` from the repo root. The default `java` on PATH is 17.
- No change to any existing fact, rule, score, threshold, gate, time window, strike selection, exit parameter, VIX validation or candle-availability rule (§2 非目标). Existing tests keep their expected values.
- New facts are **absent** from `facts` when they cannot be computed; new trade fields are JSON `null`. No NaN or Infinity anywhere in output (§4.5).
- Candle availability for facts stays `t ≤ T − 5`; history `time ≤ T`; VIX only `vixUsable()` points (§4).
- Lookback tolerance is fixed at 5 minutes, window `[S − N − 5, S − N]` inclusive, last point wins, measured from the current observation's own time S (§4.1).
- New-fact candle validity (§4.5): `h`, `l`, `c` finite and > 0, `h ≥ l`, `l ≤ c ≤ h`. Applies only to new calculations.
- Exact field names (spec is binding): facts `vixChange15mPct`, `vixChange30mPct`, `addChange15m`, `addChange30mStrict`, `spxChange30mPts`, `spxChange30mEm`, `trendEfficiency30m`, `realizedVol30m`, `realizedVsImplied30m`, `openingRangeHigh`, `openingRangeLow`, `openingRangePts`, `openingRangeEm`; trade fields `entryEmPts`, `horizonExpectedBars`, `horizonObservedBars`, `horizonComplete`, `horizonBreached`, `horizonMinDistancePts`, `horizonMinDistanceEm`, `horizonMaePts`, `horizonMaeEm`, `horizonMfePts`, `horizonMfeEm`, `distanceAt30mEm`, `distanceAt60mEm`, `distanceAt120mEm`, `nearShortBarCount`, `closeDistancePts`, `closeDistanceEm`, `closeOtm`, `entryFacts`; details `factCoverage`; assumptions `pricingHash`.
- Near-short threshold is the constant 0.25 × `entryEmPts` (§5.3), not a setting.
- Official v2 baseline: `C:\Workspaces\sharedData\ODTE-SPX\backtest-results\20261130-041421-81f7c529.json`. Every run and analysis is a new file; indexes only gain rows.

## Review Focus

1. A VIX point that is rejected must never be the current value or the reference of `vixChange*` → pinned in Task 1 (`rejectedReferenceIsSkipped`).
2. A missing candle *outside* a trade's interval must not mark the horizon incomplete (08-14 13:15 case, §7) → pinned in Task 3 (`missingCandleBeforeEntryKeepsHorizonComplete`).
3. A flat price path must give `trendEfficiency30m = 0` and `realizedVol30m = 0`, not absent (§4.3) → pinned in Task 2 (`flatPricesGiveZeroNotMissing`).
4. `entryFacts` must not change when the trade is later held/closed, and must exist with `trace: false` → pinned in Task 3 (`entryFactsExistWithTraceOffAndEqualTheOpenStep`).
5. The compare script must fail on a changed *type* of an existing value (e.g. `1` vs `1.0`) and on a duplicate trace key → pinned in Task 6 (`test_type_change_fails`, `test_duplicate_trace_key_fails`).

---

### Task 1: P1 lookback facts (VIX/ADD) and the `DiagnosticFacts` skeleton

**Files:**
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/DiagnosticFacts.java`
- Modify: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/MarketView.java` (end of `computeFacts`, two new accessors)
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/DiagnosticFactsTest.java`

**Interfaces:**
- Produces (package-private, used by Tasks 2–4):
  - `static final List<String> DiagnosticFacts.NAMES` — the 13 fact names in the order of Global Constraints.
  - `static final Set<String> DiagnosticFacts.LOOKBACK` = `vixChange15mPct, vixChange30mPct, addChange15m, addChange30mStrict, spxChange30mPts, spxChange30mEm`.
  - `static final Set<String> DiagnosticFacts.SPX_HISTORY` = the 4.3 and 4.4 facts (`spxChange30m*`, `trendEfficiency30m`, `realizedVol30m`, `realizedVsImplied30m`, `openingRange*`).
  - `static boolean DiagnosticFacts.validBar(Candle c)` — the §4.5 check.
  - `record DiagnosticFacts.Result(Map<String,Object> facts, Map<String,Long> lookbackMinutes, Set<String> notYetAvailable)`; `lookbackMinutes` maps a fact name to S − reference time in minutes, only for facts present.
  - `static Result DiagnosticFacts.compute(List<Candle> candles, List<Point> points, DataPoint spx, DataPoint vix, DataPoint add, Double emDay)` — `candles`/`points` are MarketView's already-cut lists.
  - `Map<String,Long> MarketView.lookbackMinutes()`, `Set<String> MarketView.notYetAvailable()` (copies).

- [ ] **Step 1: Write the failing tests** in `DiagnosticFactsTest`, using `OdteFixtures` (`day()`, `point`, `flatPoints`, `flatCandles`, `parse`, `defaults()`, `t`) and `MarketView.at(parse(day), t(at), defaults(), LocalTime.of(16,0)).facts()`:

```java
@Test void vixChange15mUsesTheReferenceInsideTheToleranceWindow() {
    // flat VIX 20 every 5 min 09:30..10:20, then 10:25 = 22; at T=10:30 S=10:25, window [10:05,10:10] -> 10:10 (20)
    assertThat(facts.get("vixChange15mPct")).isEqualTo(10.0);
    assertThat(view.lookbackMinutes().get("vixChange15mPct")).isEqualTo(15L);
}
@Test void referenceExactlyAtTheEarliestPermittedTimeIsUsed()   // only 10:05 exists in [10:05,10:10] -> lookback 20
@Test void referenceOutsideTheToleranceGivesNoFact()            // points only at 10:00 and 10:25 -> vixChange15mPct absent
@Test void rejectedReferenceIsSkipped()                          // 10:10 VIX 60 (rejected step jump), 10:05 = 20 -> uses 10:05, lookback 20
@Test void rejectedLatestVixUsesTheEarlierAcceptedValueAsCurrent()
@Test void staleCurrentValueGivesNoFact()                        // last VIX 10:10, T=10:30 (maxVixAge 10) -> absent
@Test void vixAndAddUseTheirOwnSourceTimes()                     // add last at 10:20, vix last at 10:25 -> different references
@Test void addChange30mStrictIgnoresReferencesOlderThanTheWindow() {
    // add only at 09:30 (=100) and 10:25 (=300); T=10:30
    assertThat(facts.get("addChange30m")).isEqualTo(200.0);       // existing definition unchanged
    assertThat(facts).doesNotContainKey("addChange30mStrict");
}
@Test void existingFactsAreUnchanged()   // a full flat day: every key/value of v2's facts (computed by the old keys list) is identical
```

- [ ] **Step 2: Run to verify they fail**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest=DiagnosticFactsTest -Dsurefire.failIfNoSpecifiedTests=false`
Expected: compilation FAIL (`DiagnosticFacts`, `lookbackMinutes` not defined).

- [ ] **Step 3: Implement** `DiagnosticFacts` with `NAMES`, `LOOKBACK`, `SPX_HISTORY`, `validBar`, `Result`, `compute` (P1 part only), plus the helper `static Point reference(List<Point> points, LocalTime source, int minutes, Predicate<Point> usable)` returning the last usable point with time in `[source − minutes − 5, source − minutes]`, or null. VIX: current = `vix` when `valid()`, usable = `Point::vixUsable`, value `(cur − ref)/ref × 100`. ADD: current = `add` when `valid()`, usable = `p.add() != null`. In `MarketView.computeFacts`, after the existing facts, call `compute(candles, points, spx, vix, add, (Double) facts.get("emDay"))`, `facts.putAll(result.facts())`, keep `result` for the accessors. Every produced value passes `Double.isFinite` or is dropped.

- [ ] **Step 4: Run the new tests and the existing MarketView tests**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest='DiagnosticFactsTest,MarketViewTest' -Dsurefire.failIfNoSpecifiedTests=false`
Expected: PASS, with no change to `MarketViewTest`.

- [ ] **Step 5: Leave uncommitted.**

---

### Task 2: P2 SPX facts, opening range and `notYetAvailable`

**Files:**
- Modify: `DiagnosticFacts.java` (extend `compute`)
- Test: `DiagnosticFactsTest.java`

**Interfaces:**
- Consumes: Task 1's `compute`, `validBar`, `SPX_HISTORY`.
- Produces: the 4.3/4.4 facts in `Result.facts`; `Result.notYetAvailable` holds each `SPX_HISTORY` name that is absent **because** too little session has elapsed. The rule: with `first` = first usable candle and `last` = last usable candle (or none), 30-minute facts are not yet available when there is no candle or `last.t < first.t + 30`; opening-range facts when there is no candle or fewer than 6 usable candles. Absence for any other reason (gap, invalid bar, spx not VALID, missing `emDay`/`vix`) is not in the set.

Decisions the spec leaves to the builder, fixed here:
- 4.3 facts need `spx.valid()` and a `validBar` last candle (§4.1 "当前值必须 VALID"); the opening range does not depend on `spx` status.
- `spxChange30mPts` = `last.c − ref.c`, where `ref` = last usable valid candle with `t` in `[L − 35, L − 30]`; lookback minutes recorded under both `spxChange30mPts` and `spxChange30mEm`.
- ER and RV use candles labelled exactly `L−30, L−25, …, L` (all present and `validBar`); ER denominator 0 → `0.0`; RV = `sqrt(Σ ln(Pi/Pi−1)²)`.
- `realizedVsImplied30m` = `realizedVol30m / (vix/100 × sqrt(30.0/(252×390)))`, needs `vix.valid()`.
- Opening range from the first 6 usable candles: first label 09:30 or 09:35, labels first+0…first+25 step 5, all `validBar`; `openingRangeEm` also needs `emDay` finite > 0.

- [ ] **Step 1: Write the failing tests**

```java
@Test void straightRiseHasTrendEfficiencyOne()                // closes 6000,6005,...,6030 -> 1.0
@Test void choppyPathMatchesTheReviewExample() {
    // closes 6000,6020,5995,6025,6005,6035,6030 -> 30/130
    assertThat((Double) facts.get("trendEfficiency30m")).isCloseTo(30.0 / 130, within(1e-12));
}
@Test void flatPricesGiveZeroNotMissing()                     // both trendEfficiency30m and realizedVol30m == 0.0
@Test void realizedVolMatchesAKnownSeries()                   // sqrt(sum ln^2) computed in the test from the 7 closes
@Test void missingIntermediateCandleGivesNoTrendFacts()       // also not in notYetAvailable
@Test void invalidBarIsNotUsed()                              // a bar with h < l inside the 7 -> ER/RV absent
@Test void realizedVsImpliedDividesByTheVixThirtyMinuteVol()
@Test void spxChange30mEmNeedsEmDayButPtsDoesNot()
@Test void earlySessionAvailabilityFollowsTheTable() {
    // first candle 09:30: at 10:00 openingRange present, 30m facts absent and in notYetAvailable; at 10:05 all present
    // first candle 09:35: at 10:00 openingRange absent (notYet); at 10:05 present; 30m facts present only at 10:10
}
@Test void openingRangeNeedsAFirstCandleAt0930Or0935()        // first 09:40 -> all four absent, not in notYetAvailable
@Test void openingRangeWithAGapIsMissing()
@Test void openingRangeEmNeedsEmDay()                         // no usable opening VIX -> Pts present, Em absent
@Test void appendingLaterDataDoesNotChangeFactsAtT()          // facts at 10:30 equal with and without 10:30..11:00 data
```

- [ ] **Step 2: Run to verify they fail**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest=DiagnosticFactsTest -Dsurefire.failIfNoSpecifiedTests=false`
Expected: FAIL on the new tests (facts absent).

- [ ] **Step 3: Implement** the 4.3/4.4 part of `compute` per the decisions above.

- [ ] **Step 4: Run**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest='DiagnosticFactsTest,MarketViewTest' -Dsurefire.failIfNoSpecifiedTests=false`
Expected: PASS.

- [ ] **Step 5: Leave uncommitted.**

---

### Task 3: Full-horizon observation, `entryEmPts` and `entryFacts` on trades

**Files:**
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/Horizon.java`
- Modify: `Trade.java` (append 3 components + Javadoc), `BacktestReplay.java` (`trade(...)`), `ResultJson.java` (`trade(...)`), `BacktestMetricsTest.java:19` (constructor call)
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/HorizonTest.java`, `BacktestReplayTest.java`

**Interfaces:**
- Consumes: `DiagnosticFacts.validBar`.
- Produces:
  - `record Horizon(int horizonExpectedBars, int horizonObservedBars, boolean horizonComplete, Boolean horizonBreached, Double horizonMinDistancePts, Double horizonMinDistanceEm, Double horizonMaePts, Double horizonMaeEm, Double horizonMfePts, Double horizonMfeEm, Double distanceAt30mEm, Double distanceAt60mEm, Double distanceAt120mEm, Integer nearShortBarCount, Double closeDistancePts, Double closeDistanceEm, Boolean closeOtm)`
  - `static Horizon Horizon.observe(List<Candle> dayCandles, LocalTime entryTime, LocalTime exitBy, LocalTime close, boolean call, double shortStrike, double entrySpx, double entryEmPts)`
  - `Trade` gains, at the end: `double entryEmPts, Horizon horizon, Map<String,Object> entryFacts`.
  - `ResultJson.trade` flattens `horizon` into the trade object (remove the `horizon` node, `setAll` its fields), so every spec name is a top-level trade field.

Definitions (§5, binding): interval = candles with `entryTime < t ≤ exitBy − 5`; expected labels = `entryTime+5, +10, … ≤ exitBy−5`; observed = expected labels that have a `validBar` candle; complete = expected > 0 and observed == expected. With no valid candle in the interval every price field is null and `horizonBreached` null. Breached: any valid bar with `h ≥ short` (call) / `l ≤ short` (put) → true; else complete → false; else null. MAE/MFE/min distance per the §5.3 table (non-negative MAE/MFE). EM fields divide by `entryEmPts`, null unless it is finite > 0. Fixed horizons per §5.4 (target ≤ exitBy, cutoff = target − 5, reference = last valid candle with `entryTime < t ≤ cutoff` and `t ≥ cutoff − 5`, distance from its close). Close per §5.5: the day's last valid candle with `close − 5 ≤ t ≤ close`; `closeOtm` = distance > 0. `entryFacts` = an unmodifiable `LinkedHashMap` copy of the OPEN decision's `facts()`; `entryEmPts` = the `em` already computed in `trade(...)`.

- [ ] **Step 1: Write the failing tests** in `HorizonTest` (direct calls to `observe` with hand-built `Candle` lists, entry 10:00, exitBy 15:45, close 16:00):

```java
@Test void callWithNoBreachOverACompleteInterval()      // labels 10:05..15:40: expected 68, observed 68, complete, breached false, MAE/MFE values
@Test void putWithNoBreachUsesLowsForMaeAndHighsForMfe()
@Test void touchingTheShortStrikeExactlyIsABreach()      // h == short -> true, minDistancePts == 0
@Test void breachInsideAnIncompleteIntervalIsTrue()
@Test void noBreachInsideAnIncompleteIntervalIsNull()
@Test void missingCandleBeforeEntryKeepsHorizonComplete()
@Test void missingCandleAfterExitByCutoffKeepsHorizonComplete()
@Test void invalidBarIsNotObserved()                     // h < l at 12:00 -> observed 67, complete false, bar ignored
@Test void noValidCandleGivesAllPriceFieldsNull()        // breached null, nearShortBarCount null
@Test void maeAndMfeAreZeroWhenPriceNeverMovesThatWay()
@Test void fixedHorizonUsesTheCandleFiveMinutesBeforeTheTarget() // 30m -> 10:25 close; 10:25 missing -> 10:20; both missing -> null
@Test void fixedHorizonEqualToExitByIsMeasuredAndBeyondIsNull()  // entry 13:45: 120m target 15:45 measured; entry 14:00: null
@Test void nearShortBarCountCountsBarsWithinAQuarterEm()
@Test void closeAcceptsOnlyLabelsFromCloseMinusFiveToClose()     // 15:55 ok, 16:00 ok, 15:50 null, 16:05 null, 13:00 null
```

and in `BacktestReplayTest`:

```java
@Test void horizonSeesABreachAfterTheTradeClosed()   // take profit at 10:30, then a candle above the short at 11:00:
                                                     // breached false, horizonBreached true
@Test void entryFactsExistWithTraceOffAndEqualTheOpenStep() // settings trace false vs true: trade.entryFacts()
                                                     // equals the OPEN Decision's facts(); contains no "horizon*" key
@Test void entryEmPtsEqualsTheEmBehindMaxMoveTowardShort()
```

- [ ] **Step 2: Run to verify they fail**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest='HorizonTest,BacktestReplayTest' -Dsurefire.failIfNoSpecifiedTests=false`
Expected: compilation FAIL (`Horizon` not defined).

- [ ] **Step 3: Implement** `Horizon.observe`, the `Trade` components, the `trade(...)` wiring in `BacktestReplay` (pass `day.candles()`, `s.exitBy()`, `close`), the flattening in `ResultJson.trade`, and update the `BacktestMetricsTest` helper to pass `0.0, null, Map.of()` (that test never serializes trades; production always sets `horizon`).

- [ ] **Step 4: Run the whole strategy package**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest='com.tradeevo.strategies.odtespx.*Test' -Dsurefire.failIfNoSpecifiedTests=false`
Expected: PASS; existing assertions unchanged.

- [ ] **Step 5: Leave uncommitted.**

---

### Task 4: `factCoverage`

**Files:**
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/FactCoverage.java`
- Modify: `BacktestReplay.java` (constructor keeps the 3-arg form and creates its own `FactCoverage`; loop records steps; `trade` paths record trades), `OdteSpxCreditSpreadStrategy.java` (`details.set("factCoverage", replay.coverage().toJson())`, regardless of `s.trace()`)
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/FactCoverageTest.java`, `OdteSpxCreditSpreadStrategyTest.java`

**Interfaces:**
- Consumes: `DiagnosticFacts.NAMES/LOOKBACK/SPX_HISTORY`, `MarketView.lookbackMinutes()/notYetAvailable()`, `Trade.horizon()`.
- Produces:
  - `void FactCoverage.step(Map<String,Object> facts, Map<String,Long> lookbackMinutes, Set<String> notYetAvailable, boolean eligible, boolean opened)`
  - `void FactCoverage.trade(Trade t)`
  - `ObjectNode FactCoverage.toJson()`
  - `FactCoverage BacktestReplay.coverage()`

In `replay`, keep the `MarketView` in a local, and for each step with `!t.isAfter(s.entryEnd())` call `step(d.facts(), view.lookbackMinutes(), view.notYetAvailable(), open == null && state.entriesToday() < s.maxEntriesPerDay(), OPEN.equals(d.decision()))` — `eligible` uses the state **before** this step's evaluation.

JSON shape (fixed here):

```json
"factCoverage": {
  "facts": {
    "vixChange15mPct": {
      "entryWindow":   {"available": 0, "total": 0, "coverage": null},
      "eligibleEntry": {"available": 0, "total": 0, "coverage": null},
      "actualEntry":   {"available": 0, "total": 0, "coverage": null},
      "lookbackExact": 0, "lookbackExtended": 0
    },
    "trendEfficiency30m": { "entryWindow": {}, "eligibleEntry": {}, "actualEntry": {}, "notYetAvailable": 0 }
  },
  "trades": {"total": 0, "horizonComplete": 0,
             "horizonBreached": {"true": 0, "false": 0, "unknown": 0}, "closeOtmAvailable": 0}
}
```

`lookbackExact/Extended` only for `LOOKBACK` facts, `notYetAvailable` only for `SPX_HISTORY` facts; both counted over `entryWindow` steps. `coverage` is `available/total`, JSON null when `total == 0`.

- [ ] **Step 1: Write the failing tests**

```java
@Test void zeroDenominatorGivesNullCoverage()
@Test void missingFactsLowerCoverageInEveryScope()
@Test void actualEntryTotalEqualsTheTradeCount()
@Test void lookbackCountsSplitExactFromExtended()
@Test void notYetAvailableIsCountedSeparatelyFromDataGaps()
@Test void tradeCountsSplitBreachedTrueFalseUnknown()
```
and in `OdteSpxCreditSpreadStrategyTest`:
```java
@Test void backtestReportsFactCoverageWithTraceOff()   // details.factCoverage.facts has all 13 names;
                                                       // trades.total == details.trades.size()
```

- [ ] **Step 2: Run to verify they fail**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest='FactCoverageTest,OdteSpxCreditSpreadStrategyTest' -Dsurefire.failIfNoSpecifiedTests=false`
Expected: compilation FAIL.

- [ ] **Step 3: Implement** `FactCoverage` and the wiring.

- [ ] **Step 4: Run**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest='com.tradeevo.strategies.odtespx.*Test' -Dsurefire.failIfNoSpecifiedTests=false`
Expected: PASS.

- [ ] **Step 5: Leave uncommitted.**

---

### Task 5: `pricingHash`

**Files:**
- Modify: `ResultJson.java` (`assumptions`: `a.put("pricingHash", CanonicalJson.sha256(pricer.parameters()))` right after `pricing`)
- Test: `OdteSpxCreditSpreadStrategyTest.java` (or a new `PricingHashTest.java` in the same package)

**Interfaces:**
- Consumes: `com.tradeevo.core.json.CanonicalJson.sha256(JsonNode)`; `SpreadPricers.create(JsonNode)` built as in `OdteSpxCreditSpreadStrategyTest` (`new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER)`).
- Produces: `manifest.assumptions.pricingHash` (hex string).

- [ ] **Step 1: Write the failing tests**

```java
@Test void pricingHashIsTheSha256OfTheResolvedPricing()  // == CanonicalJson.sha256(assumptions.pricing)
@Test void sameEffectiveConfigGivesTheSameHash()         // keys in a different order
@Test void explicitDefaultEqualsOmittedDefault()         // override ivMultiplier: 0.42 (the default) vs none
@Test void differentOverrideGivesADifferentHash()
@Test void differentModelGivesADifferentHash()           // black-scholes vs empirical
@Test void runMetadataDoesNotAffectTheHash()             // two runs of the same config -> equal hash
```

- [ ] **Step 2: Run to verify they fail**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest=OdteSpxCreditSpreadStrategyTest -Dsurefire.failIfNoSpecifiedTests=false`
Expected: FAIL (`pricingHash` missing).

- [ ] **Step 3: Implement** the one line.

- [ ] **Step 4: Run the full build**

Run: `./mvnw -q test`
Expected: BUILD SUCCESS, all modules.

- [ ] **Step 5: Leave uncommitted.**

---

### Task 6: Regression compare script

**Files:**
- Create: `scripts/compare-diagnostic-runs.py`, `scripts/test_compare_diagnostic_runs.py`

**Interfaces:**
- CLI: `python scripts/compare-diagnostic-runs.py BASELINE.json CANDIDATE.json` → prints the report below; exit 0 on PASS, 1 on any unexpected difference, 2 on a usage/IO error.
- Importable for tests via `importlib` (the file name has dashes): `compare(baseline: dict, candidate: dict) -> Report`, where `Report` has `passed: bool`, `lines: list[str]` and per-category lists.

Behavior (spec §8, binding):
- Preconditions, each PASS/FAIL: `manifest.dataHash` equal; `startDate`, `endDate` equal; `manifest.assumptions.pricing` equal; `strategy.settings` equal. (`strategy.version` is the only allowed strategy change.)
- Trace: index both `details.trace` by `(date, time)`; a duplicate key in either file is a failure. Missing or extra keys are failures.
- Recursive compare of every baseline path against the candidate: a missing path, a value change or a type change (Python `type()` after `json.load`, so `1` vs `1.0` differs) is unexpected. Candidate-only paths are allowed only if they match the allowlist; everything else is "unexpected new field".
- Allowlist, explicit paths with `*` for one list index or one fact key from a fixed list:
  - `details.trace[*].facts.<name>` for the 13 fact names
  - `details.trades[*].<name>` for the 19 trade field names in Global Constraints (incl. `entryFacts`)
  - `details.factCoverage`
  - value changes allowed at: `runId`, `startedAt`, `finishedAt`, `strategy.version`, `manifest.strategyHash`, `manifest.engineCommit`, `manifest.engineDirty`; new path allowed: `manifest.assumptions.pricingHash`
- Report lines: `Baseline Run ID`, `Candidate Run ID`, `Dataset Match`, `Pricing Configuration Match`, `Trading Configuration Match`, `Decision Differences`, `Trade Differences`, `Original Fact Differences`, `Rule Result Differences`, `Original Metric Differences`, `Unexpected Field Differences`, `Regression Result`; then up to 50 example differences with their paths. Category of a difference = by path prefix (`details.trace[*].decision|reason|callScore|putScore|side` → decision; `details.trace[*].facts` → fact; `details.trace[*].ruleResults` → rule; `details.trades` → trade; `metrics` → metric; anything else → unexpected field).

- [ ] **Step 1: Write the failing tests** (`unittest`, small dicts built in the test):

```python
def test_identical_runs_pass(self)
def test_allowed_new_fact_and_trade_fields_pass(self)
def test_allowed_metadata_changes_pass(self)
def test_dataset_hash_difference_fails(self)
def test_pricing_configuration_difference_fails(self)
def test_trading_setting_difference_fails(self)
def test_duplicate_trace_key_fails(self)
def test_missing_original_fact_fails(self)
def test_changed_original_fact_value_fails(self)
def test_type_change_fails(self)          # 1 -> 1.0
def test_unlisted_new_field_fails(self)   # details.trades[0].foo
def test_version_field_elsewhere_is_not_ignored(self)  # details.trades[0].version changed -> fail
def test_cli_exit_codes(self)             # subprocess: 0 on pass, 1 on fail
```

- [ ] **Step 2: Run to verify they fail**

Run: `python -m unittest discover -s scripts -p "test_*.py" -v`
Expected: FAIL / ERROR (module not found).

- [ ] **Step 3: Implement** the script, standard library only.

- [ ] **Step 4: Run**

Run: `python -m unittest discover -s scripts -p "test_*.py" -v`
Expected: all OK.

- [ ] **Step 5: Leave uncommitted.**

---

### Task 7: Version 3 config, documentation and research records

**Files:**
- Modify: `strategies/odte-spx-credit-spread/odte-spx-credit-spread.json` (`"version": 3`, nothing else)
- Modify: `strategies/odte-spx-credit-spread/README.md` (line 3 → `**Version:** 3`; a "Diagnostic facts (version 3)" section listing every new fact and trade field with one-line definitions and the limitations from spec §4.3, §4.4, §5.1, §5.2, §5.5)
- Modify: `docs/superpowers/specs/2026-11-29-odte-spx-credit-spread-strategy-design.md` (append `## 21. 第 5 版改动（策略第 3 版：只增加诊断指标）`, a short summary pointing to the v3 spec)
- Create: `strategies/odte-spx-credit-spread/reviews/R003-...md`, `R004-review-of-v3-design.md`, `R005-review-of-revised-v3-design.md` — the review texts verbatim plus a "Response" section (R004 response = spec §12 table; R005 response = the R005 table in §12). R003's text is in the session transcript `C:\Users\Gary\.claude\projects\C--Workspaces-TradeEvo\3725793c-cf47-4af4-bcaf-ed79a19697e2.jsonl` (the user message starting "let's start plan ODTE-SPX Credit Spread Strategy version"); follow the file naming of `R001`/`R002`.
- Modify: `strategies/odte-spx-credit-spread/research-index.md` — append rows only: reviews R003, R004, R005; diagnosis D009 (abnormal volume → VWAP jumps, 2026-11-30, indirect effect on the selected sample, spec §7); version 3 (diagnostic only, candidate pending official run); E007/E008 status `Not started` → `DEFERRED (reassess after A005; R004-F16)` — this is the one in-place status edit, matching how the index already tracks status; E010/E011/E012 as planned (VIX only / ADD only / both, branch from v3, not started).

- [ ] **Step 1:** Make the edits.
- [ ] **Step 2: Verify the example/config tests still pass**

Run: `./mvnw -q test`
Expected: BUILD SUCCESS (`ExampleConfigTest` reads the strategy JSON).

- [ ] **Step 3: Leave uncommitted.**

---

### Task 8: Official v3 run and regression report (needs the user's commit)

**Files:**
- Create: the new run file under `C:\Workspaces\sharedData\ODTE-SPX\backtest-results\` (written by the CLI). A005 is not written in this plan; it is the next, separate piece of work (spec §10).

- [ ] **Step 1: Ask the user to commit** (or for permission to commit) all changes from Tasks 1–7. Do not continue until the working tree is clean.
- [ ] **Step 2: Build the jar** — `./mvnw -q package -DskipTests` → `tradeevo-app/target/tradeevo.jar`.
- [ ] **Step 3: Run**

Run: `java -jar tradeevo-app/target/tradeevo.jar backtest --config strategies/odte-spx-credit-spread/odte-spx-credit-spread.json --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX` (same arguments as the README), timing it.
Expected: a new run file; `manifest.engineDirty` false.

- [ ] **Step 4: Compare**

Run: `python scripts/compare-diagnostic-runs.py C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261130-041421-81f7c529.json <new run file>`
Expected: `Regression Result: PASS`, all difference counts 0, exit 0. Any failure is a regression: debug it (superpowers:systematic-debugging), never widen the allowlist to make it pass without the user's agreement.

- [ ] **Step 5: Measure** trace bytes (`json.dumps(details.trace)` with the same serializer on both files), total file bytes, and run time; report growth percentages. Trace growth > 30% → report, investigate repetition, do not delete fields unasked.
- [ ] **Step 6: Report** the compare output, the sizes, the run time and the `factCoverage` headline numbers to the user, as input for A005.
