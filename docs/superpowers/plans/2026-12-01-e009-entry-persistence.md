# E009 Entry Persistence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add optional entry confirmation (`entryConfirmationSteps`, `entryConfirmationPreWindow`) to the ODTE-SPX strategy in backtest and real-time evaluation, plus the E009 configs and comparison script, with version 3 output unchanged by default.

**Architecture:** The evaluator keeps deciding whether a step would open ("eligible"); a small `EntryConfirmation` component turns a sequence of eligible decisions into a confirmed entry or an `AWAITING_CONFIRMATION` no-trade. The backtest replay carries the confirmation state through the day (starting one step early for 9a); real-time evaluation rebuilds it by re-evaluating the previous grid step(s) with the state at those times. Decisions gain an optional `confirmation` object that is omitted from JSON when null, so the default output is byte-identical in content.

**Tech Stack:** Java 25, Maven (`./mvnw`), JUnit 5 + AssertJ, Jackson; Python 3.12 stdlib (`unittest`).

**Spec:** `strategies/odte-spx-credit-spread/experiments/E009-entry-persistence.md` (binding: "How persistence interacts with timing", "Rules" incl. grid and real-time, "Trace", "Outcomes", "Day classification", "Acceptance criteria", "Checks", "Tests", "Runs", "Design review").

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Task 5 (official runs) waits for the user's commit.
- Build: `export JAVA_HOME="/c/Program Files/Java/jdk-25.0.4.1"`, then `./mvnw` from the repo root.
- Default (`entryConfirmationSteps` absent or 1) must reproduce version 3 exactly: all existing tests unchanged, and Task 5's control run must PASS `scripts/compare-diagnostic-runs.py` against `20261201-032900-a25a579d` (no new keys anywhere, including trace and `factCoverage`).
- Settings: `entryConfirmationSteps` integer ≥ 1, default 1; `entryConfirmationPreWindow` boolean, default false, allowed `true` only with steps > 1; both rejected in no other combination. Errors prefixed `settings.<key>:`.
- Eligible = the version 3 entry path would return OPEN at that step (window, daily limit, data, gates, threshold, tie, side, valid price). For 9a, the step `entryStart − stepMinutes` is evaluated with only the window-start check relaxed and never opens.
- Count rises on an eligible step with the same side as the previous step when the previous step is exactly `stepMinutes` earlier; an eligible step on the other side → 1; any ineligible step → 0; a new day → 0. Open when count ≥ steps, with strikes/credit from the current step only.
- Reasons: pending → `AWAITING_CONFIRMATION`; 9a pre-window step → `PRE_WINDOW_CONFIRMATION`; real-time off-grid entry with steps > 1 → `OFF_GRID_CONFIRMATION` (only when the step would otherwise open; other reasons unchanged; exits unaffected).
- `confirmation` on a decision (only when steps > 1): `confirmationCount`, `requiredConfirmationSteps`, `pendingEntryDirection`, `confirmationStatus` (`NOT_ELIGIBLE`, `PENDING`, `CONFIRMED`, `RESET`), `confirmationResetReason`. Omitted from JSON when null.
- The 9a pre-window step is not an entry-window step for `factCoverage` (coverage counts unchanged in meaning).
- Grid = `entryStart` + k × `stepMinutes` (k ≥ 0), plus `entryStart − stepMinutes` for 9a as a first confirmation only.
- Versions: 9a config `version` 5, 9b `version` 6. No other setting changes.

## Review Focus

1. Default behaviour identical to version 3, including JSON (no `confirmation: null` keys) → Task 1 `defaultDecisionJsonHasNoConfirmationKey`, Task 2 `defaultReplayEqualsVersion3`.
2. 9a must never open at 09:55, and 9a/9b must agree on days where 9a does not open at 10:00 → Task 2 `preWindowStepNeverOpens`, `nineANineBAgreeAfterTen`.
3. Real-time equals backtest at grid times given the same pre-decision state; off-grid (11:32) does not open → Task 3 `realTimeMatchesReplayOnGrid`, `offGridDoesNotOpen`.
4. No look-ahead: appending later data does not change a decision → Task 2 `noLookAhead`.
5. The E009 script pairs 11:00 vs 11:05 as one matched trade with a 5-minute delay and refuses a verdict without the full matrix → Task 4 tests.

---

### Task 1: Settings and the `confirmation` field

**Files:** Modify `OdteSettings.java` (two components at the end, `KEYS`, `parse`, `errors`), `Decision.java` (optional last component `Map<String, Object> confirmation` or a small record, annotated `@JsonInclude(JsonInclude.Include.NON_NULL)`; update all constructor calls), `ResultJson.realTime` (add `confirmation` when non-null). Tests: `OdteSettingsTest`, `ResultJson`-level or `OdteSpxCreditSpreadStrategyTest`.

**Produces:** `int OdteSettings.entryConfirmationSteps()`, `boolean OdteSettings.entryConfirmationPreWindow()`, `Decision.confirmation()`.

- [ ] Tests first: `confirmationSettingsDefault` (1, false); `confirmationSettingsParse` (2, true); `confirmationSettingsRejectBadValues` (0, −1, 1.5, "2", preWindow true with steps 1 → errors); `defaultDecisionJsonHasNoConfirmationKey` (a serialized trace entry and the real-time details have no `confirmation` key by default).
- [ ] Run them (expect compile failure), implement, run `./mvnw -q -pl tradeevo-app -am test`. Leave uncommitted.

### Task 2: Confirmation in the backtest

**Files:** Create `EntryConfirmation.java` (state + `Decision apply(Decision eligibleOrNot, LocalTime t)` producing the final decision and its `confirmation` object); modify `Evaluator.java` (a way to evaluate a step with the window-start check relaxed, e.g. an overload or a flag, used only for 9a's pre-window step), `BacktestReplay.java` (start at `entryStart − stepMinutes` when pre-window is on; apply `EntryConfirmation` to entry-side decisions while flat; reset per day; exclude the pre-window step from `factCoverage`). Tests: `BacktestReplayTest`, new `EntryConfirmationTest`.

**Consumes:** Task 1. **Produces:** `EntryConfirmation` reusable by Task 3 (same class, same rules).

- [ ] Tests first (fixture days via `OdteFixtures`): `defaultReplayEqualsVersion3` (steps 1: every Decision and Trade equal to the current code's output on fixture days, trace JSON identical); `twoCallStepsConfirm`, `twoPutStepsConfirm`; `sideReversalRestarts`; `belowThresholdResets`; `staleOrMissingDataResets`; `invalidPriceResets`; `gapLargerThanStepResets`; `endOfWindowStopsConfirmation`; `dailyLimitResets`; `newDayResets`; `strikesFromConfirmedStep` (strikes/credit equal a fresh selection at the confirming step); `preWindowStepNeverOpens` (9a: eligible 09:55 + 10:00 opens at 10:00; 09:55 alone never opens; trace reason `PRE_WINDOW_CONFIRMATION`); `nineBCannotUsePreWindow` (9b earliest entry 10:05); `nineANineBAgreeAfterTen`; `noLookAhead`; `traceRecordsConfirmation` (fields and statuses); `coverageExcludesPreWindowStep`.
- [ ] Run (expect failures), implement, run `./mvnw -q -pl tradeevo-app -am test`. Leave uncommitted.

### Task 3: Confirmation in real-time evaluation

**Files:** Modify `OdteSpxCreditSpreadStrategy.evaluation(...)`: when steps > 1 and the decision at T is an entry-side decision: if T is off the grid and the raw decision would open → `OFF_GRID_CONFIRMATION`; on the grid, re-evaluate the previous `steps − 1` grid steps (and 9a's pre-window step when it is one of them) with `MarketView.at(day, t', s, close)` and the state a real-time call at `t'` would build (`day.openPositionAt(t')`, `day.entriesAtOrBefore(t')`), feed them and T through `EntryConfirmation`, and return the final decision. Exits unchanged. Tests: `OdteSpxCreditSpreadStrategyTest`.

- [ ] Tests first: `realTimeMatchesReplayOnGrid` (for every grid T of a fixture day, with positions in the request reflecting the replay's pre-decision state at T — no fill at T — the real-time decision equals the replay's decision at T, for 9a and 9b); `realTimeHeldPositionBeforeT` (a position entered and closed earlier resets/limits as in the replay); `offGridDoesNotOpen` (11:32 → `OFF_GRID_CONFIRMATION`); `offGridExitStillEvaluated` (a held position at 11:32 still gets HOLD/CLOSE); `defaultRealTimeUnchanged` (steps 1: existing real-time tests unchanged).
- [ ] Run, implement, run `./mvnw -q test` (all modules). Leave uncommitted.

### Task 4: Configs and `scripts/e009-entry-persistence.py`

**Files:** Create `strategies/odte-spx-credit-spread/experiments/E009/odte-spx-credit-spread-v5-9a.json`, `...-v6-9b.json` (trace on), `v5-a{0.6,0.8,1.2}.json`, `v6-a{0.6,0.8,1.2}.json` (trace off, `priceScenario` a = b), `README.md` (the 12 run commands; the v3 identity run uses the v3 config; the v3 pricing cells reuse `experiments/E005/v3-a*.json`). Create `scripts/e009-entry-persistence.py` and `scripts/test_e009_entry_persistence.py`. Reuse computations from `scripts/compare-entry-candidate.py` by importing it (importlib) where they fit (rates, pairs, medians, criterion helpers); do not change that script's behaviour.

**CLI:** `python scripts/e009-entry-persistence.py --control V3 --candidate V5 --candidate V6 --cell FILE ...` (12 files in total). Output: checks, then per candidate and period: day classification (matched / removed / added / no trade from `details.days`), confirmation delays of matched trades, frequency, initial distance, fixed-horizon tables, matched-trade paired tables (EM and points, 30/60/120/close), removed-vs-kept table (version 3 outcomes), secondary full-horizon and P&L under the four cells, criteria 1–6, verdict per candidate. Exit 0 when checks pass, 1 on a failed check, 2 on usage/IO errors.

**Checks (spec "Checks"):** same commit, clean (`engineDirty` false), same data and pricing hash (missing = fail); configs equal except `version`, `entryConfirmationSteps`, `entryConfirmationPreWindow`, `trace`, `priceScenario`, with 9a = (2, true) and 9b = (2, false) and the control without them; the full 12-run matrix (each of v3/v5/v6 × {identity, 0.6, 0.8, 1.2} once); same valid dates in all runs; no candidate trade on a v3 no-trade date; candidate entry not earlier than v3's on matched dates; 9b no 10:00 entry; in the two traced candidate identity runs, every entry step is `CONFIRMED` and its previous trace step is eligible on the same side and exactly 5 minutes earlier; each pricing run matches its identity run on entry date, time, side and strikes; 9a/9b consistency on days 9a does not open at 10:00, per cell. No verdict is printed unless every check passes.

**Criteria:** spec section "Acceptance criteria": 1 strict near-strike rate (exact fractions); 2 matched pairs better > worse, median EM > 0, median points > 0; 3 close ITM not higher; 4 ≥ 75 % of v3 development trades; 5 initial distance within ±0.05 EM; 6 removed trades' v3 near-strike rate not lower than kept trades' (not testable below 5 removed → does not block); missing-data INCONCLUSIVE (< 90 % coverage or < 25 complete pairs); REJECTED rule; reference downgrade.

- [ ] Tests first: `test_matched_trade_with_delay` (v3 11:00, candidate 11:05 → one matched trade, delay 5); `test_added_trade_fails`; `test_candidate_earlier_fails`; `test_nine_b_at_ten_fails`; `test_confirmation_trace_check`; `test_pricing_run_must_match_identity`; `test_nine_a_nine_b_consistency`; `test_full_matrix_required_for_verdict`; `test_same_valid_dates_required`; `test_criteria_and_verdicts` (each criterion, ties, exact fractions, criterion 6 incl. < 5 removed, missing-data rule, reference downgrade, mixed reference stays pending); `test_cli_exit_codes`.
- [ ] Run (expect failures), implement script and configs (verify each config differs from v3 only in the intended keys), run all script tests, delete `scripts/__pycache__`. Leave uncommitted.

### Task 5: Official runs and A008 (needs the user's commit)

- [ ] Ask the user to commit. With `git status --porcelain` empty before and after the build: build; run the 12 runs into `backtest-results`; compare the v3 identity run with the archived v3 run (PASS); run `scripts/e009-entry-persistence.py`; save its output as `experiments/E009/result-<commit>.md`; fill in E009 "Result"; write `analyses/A008-e009-entry-persistence.md`; add index rows (research index, run README). Leave uncommitted and submit for review.
