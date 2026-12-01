# E004 Pricing Sensitivity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the optional `priceScenario` hook (entry and mark multipliers) to the ODTE-SPX strategy, plus the scenario configs and the analysis script, so the E004 grid can be run without changing any entry decision.

**Architecture:** A small `PriceScenario` value type holds the two multipliers and the two price rules. `OdteSettings` parses and validates it; the backtest replay applies the entry rule when a position opens and the evaluator applies the mark rule when a held spread is marked. Entry decisions, strike selection, facts and the real-trade comparison keep the unscaled model price. A stdlib Python script checks the runs and builds the C1–C7 tables.

**Tech Stack:** Java 25, Maven (`./mvnw`), JUnit 5 + AssertJ, Jackson; Python 3.12 stdlib (`unittest`).

**Spec:** `strategies/odte-spx-credit-spread/experiments/E004-pricing-sensitivity.md` (binding; read "Design", "Conclusions under test", "Tests", "Run", "Acceptance criteria").

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Task 4 (the official runs) needs a clean commit, so it waits for the user.
- Build: `export JAVA_HOME="/c/Program Files/Java/jdk-25.0.4.1"`, then `./mvnw` from the repo root.
- Without `priceScenario` the strategy must behave exactly as version 3 (all existing tests unchanged).
- Entry credit `min(width, a × p)`; entry fill `min(width, a × p) − slippage`; slippage stays absolute (0.05).
- Mark: b = 1 returns the model mark m itself (no arithmetic); otherwise `clamp(I + b × (m − I), 0, width)` with I = `side.intrinsic(spx, shortStrike, longStrike)`. No intrinsic floor.
- Settlement at the close stays the unscaled intrinsic. `details.realTrades` keeps the unscaled model price. Facts `callCredit`/`putCredit`, strike selection and every entry check use the unscaled price.
- An entry the unscaled run opens whose scenario fill is ≤ 0 fails the run with an `IllegalArgumentException` naming date, time, model price, multiplier and fill.
- Multipliers: finite and > 0; keys `entryMultiplier`, `markMultiplier`, both required; any other key is an error.
- `manifest.assumptions.priceScenario` = `{entryMultiplier, markMultiplier}` only when set; `pricingHash` unchanged.
- No new diagnostic facts, no rule or exit-parameter changes (user, 2026-11-30).

## Review Focus

1. b = 1 with an in-the-money spread where m < I (e.g. I = 10, m = 8) and a fractional m (I = 10, m = 3.81): the mark must be m bit for bit → Task 1 `markIsIdentityAtOne`.
2. A scenario must not change any entry: same date, time, side and strikes for several (a, b) on a fixture day → Task 2 `entriesDoNotDependOnTheScenario`.
3. Real-time evaluation with `priceScenario` set must be rejected, not silently scaled (research-only setting; ruling below) → Task 1 `evaluationRejectsPriceScenario`.
4. The analysis script must fail if any cell's entries differ from the control → Task 3 `test_entry_difference_fails`.
5. +7.05 check: full-precision sum rounded once to cents → Task 3 `test_hold_to_close_rounded_once`.

Ruling (controller, in plan): `priceScenario` is a backtest-only research setting. Real-time evaluation (`POST /api/evaluations`) rejects it with `settings.priceScenario: backtest only`, because a real position's entry credit is a real fill and scaling its marks would mislead.

---

### Task 1: `PriceScenario`, settings and assumptions

**Files:**
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/PriceScenario.java`
- Modify: `OdteSettings.java` (new last component `PriceScenario priceScenario`, nullable; `KEYS`; `parse`; `errors`), `ResultJson.assumptions` (add `priceScenario` after `pricingHash` when non-null), `OdteSpxCreditSpreadStrategy.run` or `evaluation` (reject in EVALUATION mode)
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/PriceScenarioTest.java`, `OdteSettingsTest.java`, `OdteSpxCreditSpreadStrategyTest.java`

**Interfaces — Produces:**
- `record PriceScenario(double entryMultiplier, double markMultiplier)`
- `double PriceScenario.entryCredit(double modelPrice, double width)` → `min(width, a × modelPrice)`
- `double PriceScenario.mark(double modelMark, double intrinsic, double width)` → identity at b == 1.0, else clamp formula
- `PriceScenario OdteSettings.priceScenario()` (null when absent)

- [ ] **Step 1: Write the failing tests**

```java
// PriceScenarioTest
@Test void entryCreditScalesAndCapsAtTheWidth()   // (0.6, 1): 0.5 -> 0.3; (1.2,1) with p = 9.0, width 10 -> 10.0
@Test void markIsIdentityAtOne()                  // b=1: mark(8, 10, 10) == 8.0; mark(3.81, 10, 10) == 3.81 (isEqualTo, exact)
@Test void outOfTheMoneyMarkScalesWhole()          // b=0.6: mark(0.5, 0, 10) == 0.3 (within 1e-12)
@Test void inTheMoneyMarkScalesTimeValueOnly()     // b=0.6: mark(8, 10, 10) == 10 + 0.6*(8-10) = 8.8; mark(6, 4, 10) == 4 + 0.6*2 = 5.2
@Test void markIsBoundedToZeroAndWidth()           // b=1.2: mark(9.5, 6, 10) -> clamp(6 + 1.2*3.5 = 10.2) = 10.0; b=1.2: mark(8.0, 10, 10) -> 7.6 (no floor)
// OdteSettingsTest
@Test void priceScenarioIsOptional()               // absent -> priceScenario() == null
@Test void priceScenarioParses()                   // {"entryMultiplier":0.6,"markMultiplier":1.2}
@Test void priceScenarioRejectsBadValues()         // 0, -1, "x", missing key, extra key -> errors starting "settings.priceScenario"
// OdteSpxCreditSpreadStrategyTest
@Test void assumptionsRecordThePriceScenarioOnlyWhenSet() // and pricingHash equal with and without it
@Test void evaluationRejectsPriceScenario()        // real-time run -> error "settings.priceScenario: backtest only"
```

- [ ] **Step 2: Run, expect compile failure**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest='PriceScenarioTest,OdteSettingsTest,OdteSpxCreditSpreadStrategyTest' -Dsurefire.failIfNoSpecifiedTests=false`

- [ ] **Step 3: Implement** per the Global Constraints. Choose where the EVALUATION rejection lives (validate cannot see the mode; `run` can — throw `IllegalArgumentException` with the exact message, which the REST layer turns into a 400 like other run errors; check how `positionsError` is surfaced and follow it).

- [ ] **Step 4: Run** the same command, then `./mvnw -q -pl tradeevo-app -am test`. Expected: PASS, existing tests unchanged.

- [ ] **Step 5: Leave uncommitted.**

---

### Task 2: Apply the scenario in the replay and the evaluator

**Files:**
- Modify: `Evaluator.java` (`exit`: after the model mark is computed and validated, replace it by `scenario.mark(mark, p.direction().intrinsic(spx, short, long), width)` when `s.priceScenario() != null`; the `markPrice` in the Decision is the scenario mark), `BacktestReplay.java` (opening: `open.fill = credit − slippage` with `credit = scenario.entryCredit(price, width)` when set; fill ≤ 0 → `IllegalArgumentException`; `Position.entryCredit` = that fill)
- Test: `BacktestReplayTest.java`, `EvaluatorExitTest.java`

**Interfaces — Consumes:** Task 1's `PriceScenario`, `OdteSettings.priceScenario()`. **Produces:** behaviour only; `Trade.entryPrice` stays the unscaled model price, `Trade.entryFill` is the scenario fill.

- [ ] **Step 1: Write the failing tests**

```java
// BacktestReplayTest
@Test void entriesDoNotDependOnTheScenario()     // flatDay(), (a,b) in {(0.6,1),(1,0.6),(0.8,0.8),(1.2,1.2)}: entry time, side,
                                                 // shortStrike, longStrike, entryPrice equal the run without scenario
@Test void entryFillUsesTheScaledCreditAndAbsoluteSlippage() // (0.6,1): entryFill == 0.6*p - 0.05
@Test void markMultiplierCanChangeTheExit()      // a fixture where (1, 1.2) stops and (1,1) takes profit, or the exit time differs
@Test void identityScenarioEqualsNoScenario()    // (1,1): every Trade field equals the run without scenario
@Test void nonPositiveFillFailsWithDetails()     // (0.01,1): IllegalArgumentException; message contains date, time, price, 0.01 and fill
@Test void settlementAtTheCloseIsNotScaled()     // an open trade settled at the close: exitFill == intrinsic for (0.6,0.6) and (1,1)
// EvaluatorExitTest
@Test void stopAndTakeProfitCompareScenarioMarkWithScenarioFill()
```

- [ ] **Step 2: Run, expect failures**

Run: `./mvnw -q -pl tradeevo-app -am test -Dtest='BacktestReplayTest,EvaluatorExitTest' -Dsurefire.failIfNoSpecifiedTests=false`

- [ ] **Step 3: Implement.**

- [ ] **Step 4: Run** the same command, then `./mvnw -q test`. Expected: BUILD SUCCESS.

- [ ] **Step 5: Leave uncommitted.**

---

### Task 3: Scenario configs and the E004 analysis script

**Files:**
- Create: `strategies/odte-spx-credit-spread/experiments/E004/a{A}-b{B}.json` for A, B ∈ {0.6, 0.8, 1.0, 1.2} (16 files): the version 3 config unchanged except `settings.trace: false` and `settings.priceScenario`. Plus `control.json` = the version 3 config unchanged (trace on, no scenario) — or document that the control uses `strategies/odte-spx-credit-spread/odte-spx-credit-spread.json` directly; prefer the latter and do not duplicate it.
- Create: `scripts/e004-pricing-scenarios.py`, `scripts/test_e004_pricing_scenarios.py`

**Interfaces:** CLI `python scripts/e004-pricing-scenarios.py CONTROL.json CELL1.json ...` (each cell's multipliers read from `manifest.assumptions.priceScenario`; a cell file without it is an error). Prints the acceptance checks and the C1–C7 tables in Markdown; exit 0 when the acceptance checks pass, 1 otherwise, 2 on usage/IO errors. Importable via importlib for tests.

Behaviour (spec "Conclusions under test", "Acceptance criteria" 1, 3–7):
- Same `manifest.dataHash`, `manifest.engineCommit`, `engineDirty == false` and `manifest.assumptions.pricingHash` in the control and every cell; exactly the 16 (a, b) cells, no duplicates.
- Entries: per trade (date, entryTime, side, shortStrike, longStrike, entryPrice) identical to the control in every cell.
- The (1.0, 1.0) cell: every trade field equal to the control's trade.
- Hold-to-close per trade = `(entryFill − intrinsic_close) × 100 − 2 × commission`, `intrinsic_close = min(width, max(0, −closeDistancePts))`; all-trade sum at full precision, rounded once to cents; must be equal across b for each a, and 7.05 for a = 0.6.
- SETTLED_AT_CLOSE exits (if any) equal the intrinsic at the close.
- C1–C7 exactly as the spec table; C5 groups by `entryTime` ("10:00" vs "10:05".."10:55"); C7 subgroups from `ruleResults` (wall: `call-short-above-wall` for CALL, `put-short-below-wall` for PUT, TRUE vs not TRUE; score: the opened side's score 5 vs ≥ 6; gamma: `positive-gamma` TRUE vs not TRUE), periods 04-01..08-31 and 09-01..11-24, baseline signs taken from the control. Tie = fails; empty group = not testable. Overall ROBUST / SENSITIVE / REVERSED / INCOMPLETE with pass/fail/untestable counts.

- [ ] **Step 1: Write the failing tests** with small hand-built run dicts:

```python
def test_entry_difference_fails(self)
def test_identity_cell_must_equal_control(self)
def test_missing_or_duplicate_cell_fails(self)
def test_different_commit_or_dirty_fails(self)
def test_hold_to_close_rounded_once(self)        # sum 7.0518... -> "7.05" passes; a = 0.6 cell must print 7.05
def test_hold_to_close_independent_of_mark_multiplier(self)
def test_tie_counts_as_fail_and_empty_group_untestable(self)
def test_classification_robust_sensitive_reversed_incomplete(self)
def test_cli_exit_codes(self)
```

- [ ] **Step 2: Run, expect failures:** `python -m unittest discover -s scripts -p "test_*.py" -v`
- [ ] **Step 3: Implement** the script and write the 16 configs (generate them once with a throwaway snippet; check one by diff against the version 3 config: only `trace` and `priceScenario` differ).
- [ ] **Step 4: Run** the unit tests (all script tests, including the existing compare-script tests) and `./mvnw -q test` (the strategy configs are not loaded by tests, but run it to be safe). Expected: OK / BUILD SUCCESS.
- [ ] **Step 5: Leave uncommitted.**

---

### Task 4: Official runs, verification, E004 result and analysis A006 (needs the user's commit)

- [ ] **Step 1:** Ask the user to commit (and push if wanted) Tasks 1–3. Continue only on a clean tree.
- [ ] **Step 2:** `./mvnw -q package -DskipTests`; run the control (`--config strategies/odte-spx-credit-spread/odte-spx-credit-spread.json`) and the 16 cells (`--config strategies/odte-spx-credit-spread/experiments/E004/aA-bB.json`), all with `--from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results`.
- [ ] **Step 3:** `python scripts/compare-diagnostic-runs.py <archived v3> <control>` → PASS.
- [ ] **Step 4:** `python scripts/e004-pricing-scenarios.py <control> <16 cells>` → all acceptance checks pass.
- [ ] **Step 5:** Fill in E004 "Result", write `analyses/A006-e004-pricing-sensitivity.md` (template sections, the C1–C7 tables and classification, limitations, re-assessment of E002/E005/E009 as requested by the user), add rows to the research index and the run-directory README. Leave uncommitted and submit for review.
