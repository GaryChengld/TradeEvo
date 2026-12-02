# Ignore Real Trades Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- The backtest stops parsing and reading `positions` and stops writing `details.realTrades`.
- Real-time evaluation uses `positions` only to find the open position. It has no daily entry count, and a
  wrongly typed `positions` is an error (HTTP 422).

**Architecture:**
- `DayData.parse` gains a `readPositions` flag. The backtest (`OdteSpxCreditSpreadStrategy` line 252) passes false
  and the real-time path (line 134) passes true.
- `OdteSpxCreditSpreadStrategy`: `stateAt` gives `entriesToday` 0; `compareRealTrades` and the backtest's positions
  warning are removed.
- `ResultJson`: no `entriesToday` in the real-time details.
- `DayData`: `entriesAtOrBefore` is removed, and `positions` must be missing, null or an array.
- `compare-diagnostic-runs.py` gains a `real-trades` mode.

Execution: inline (B), then one independent whole-change review.

**Tech Stack:** Java 25 (`./mvnw`, JUnit 5, AssertJ, Spring MockMvc), Python 3.12 (`unittest`).

**Spec:** `docs/superpowers/specs/2026-12-02-ignore-real-trades-design.md`.

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md).
- No rule, price, exit or backtest decision changes. The backtest's own `maxEntriesPerDay` is unchanged.
- The raw data format and the data hash are unchanged.
- The D015 baseline `20261202-184054-98cce0f1` stays the v3 diagnostic baseline.

**Rulings during implementation:**
- **Parity test** (`realTimeMatchesReplayOnGrid`).
  - Exact equality holds until the replay first reports `MAX_ENTRIES_REACHED`. After that, real time keeps
    evaluating entries by design, so its confirmation history differs, even at steps outside the entry window.
    From then on the test checks only that real time never reports `MAX_ENTRIES_REACHED`.
  - The guards: more than 150 exact steps, more than 150 after-limit steps, and more than 500 in total. The old guard
    was more than 500 exact steps.
- **API test.** The test context had no pricing file (`tradeevo.pricing-file`), and the ODTE strategy needs one.
  The property is added there.
- **Final review** (no critical or important issues). All minors were taken except one:
  - the old positions warning ("… (real trades not compared)") is dropped from the baseline before the
    other-warnings check;
  - a missing trace or a non-object `ruleResults` fails the check instead of crashing;
  - real-trades mode prints counts;
  - the unused `pricer` parameter and `RealPosition.index` are removed, and the `TradingState` Javadoc is updated;
  - added tests: two trades today (closed, then open) and the backtest with a wrongly typed `positions`. Both
    passed on their first run, so they pin behaviour that already works;
  - the README is updated.
  - **Not taken:** exact parity on after-limit steps outside the entry window. Those steps were exactly where the
    confirmation history differs (15:05 in the first failure).

## Review Focus

- Real time with two real trades today, the first closed and the second open: the state is the open one.
- Real time with a real trade closed earlier today: entry evaluation, not `MAX_ENTRIES_REACHED`.
- Real-time entry confirmation (`decideAt`, steps > 1): its reset on a held position still uses the open position
  at the earlier step.
- Backtest with `positions` as an object, a string or malformed entries: no warning, no read (the parse layer
  skips the field).
- The comparison mode: a candidate whose `ruleStats` do not match its own trace fails, even when the baseline is
  consistent.

---

### Task 1: Engine

**Files:**
- `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/DayData.java`
- `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/OdteSpxCreditSpreadStrategy.java`
- `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/ResultJson.java`

**Tests:** `DayDataTest`, `OdteSpxCreditSpreadStrategyTest` and `ApiIntegrationTest`.

**Interfaces:** `static DayData parse(LocalDate date, JsonNode content, VixValidation.Limits vixLimits, boolean
readPositions)`. The existing three-argument `parse` keeps reading positions (true), so the real-time callers and
the tests are unchanged.

- [ ] Tests first:
  - `DayDataTest`:
    - `positionsSkippedWhenNotRead`: `readPositions` false with malformed `positions` gives an empty list and a null
      `positionsError`;
    - `positionsMissingNullOrEmptyMeanNoPosition`;
    - `positionsOfWrongTypeIsAnError`: an object or a string gives `positionsError` "positions: must be an array";
    - remove the `entriesAtOrBefore` assertions.
  - `OdteSpxCreditSpreadStrategyTest`:
    - `realTimeIgnoresClosedRealTradesForEntry`: a real trade closed before T and none open → an entry evaluation,
      not `MAX_ENTRIES_REACHED`;
    - `realTimeWithOpenPositionEvaluatesExit`: HOLD or CLOSE;
    - `realTimeDetailsHaveNoEntriesToday` (replaces the assertion at line 194);
    - `backtestHasNoRealTrades` (replaces lines 235–237);
    - `backtestIgnoresWrongTypePositions`: no warning;
    - `backtestRuleStatsCountOnlyReplaySteps`: each rule's evaluation count equals the number of trace rows.
  - `ApiIntegrationTest`: `POST /api/evaluations` with the ODTE strategy:
    - `positions` as an object → 422 with a FAILED record;
    - `positions` as `[]` → 200.
- [ ] RED; implement; `./mvnw -pl tradeevo-app -am test` → all green.

### Task 2: Comparison mode `real-trades`

**Files:** `scripts/compare-diagnostic-runs.py` and `scripts/test_compare_diagnostic_runs.py`.

The mode `--mode real-trades` requires all of the following:
- **realTrades:** `details.realTrades` is present in the baseline and absent in the candidate.
- **ruleStats:** the candidate's `ruleStats` equal the counts recomputed from its `details.trace[*].ruleResults`
  (TRUE → matched, FALSE → notMatched, UNKNOWN → unknown), for every rule. A missing or extra rule fails.
- **Warnings:**
  - the candidate's UNKNOWN warnings (the ones starting "rule '") equal the warnings generated from those counts
    in the engine's format: `rule '<name>' was UNKNOWN for <unknown> of <total> evaluations (missing or
    incompatible facts)`, in `ruleStats` order;
  - the baseline's other warnings equal the candidate's other warnings, in order.
- **Everything else** is compared strictly by the existing walk: decisions, trades, metrics, settings, data hash
  and the rest. Only `ruleStats` and `warnings` are checked by the rules above, and only the existing metadata
  changes are allowed.
- **Output:** counts only (rules recomputed, warnings regenerated).

Tests:
- `test_real_trades_mode_passes`;
- `test_real_trades_mode_requires_realtrades_removed`;
- `test_real_trades_mode_rulestats_mismatch_fails`;
- `test_real_trades_mode_other_warning_change_fails`;
- `test_real_trades_mode_trade_change_fails`;
- `test_default_mode_rejects_missing_realtrades`.

### Task 3 (after the user's commit): regression run and records

- [ ] Rebuild the JAR from the clean commit. Run version 3 unchanged with `--out` to the results folder. Capture
  stdout to a file and do not read it.
- [ ] `python scripts/compare-diagnostic-runs.py <D015 baseline> <new run> --mode real-trades` → PASS.
- [ ] Record:
  - the run in the results index;
  - the README changes (no real-trade comparison; real time uses the open position only);
  - an index note.

  No baseline change unless the user decides.
