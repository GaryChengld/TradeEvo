# M008 / E018 Modular Strategy Architecture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Build E018 (config version 18, strategy ID `odte-spx-credit-spread`), a new `ModularOdteStrategy` class whose
  entry decision is four modules: Market State, Direction Selection, Risk Assessment and Entry Timing.
- Build its five ablation arms (A1–A5) as configs.
- Build the script that previews E018 and the arms without outcomes, checks the 28 runs, and then scores E018
  against v3 with the pre-set go / no-go.

**Architecture:**
- **Engine (app only, no core change):**
  - `ModularFacts` computes the four module facts with the frozen sampling rules.
  - `Evaluator` gets an `EntryPolicy` seam with two separate calls:
    - a per-step rule evaluation, at the point where v3 scores today (before the position, window and validity
      checks), so `HOLD`, `CLOSE` and out-of-window steps keep their scores and rule results;
    - an entry choice, only on the entry path after the existing checks.
  - v3's scoring moves unchanged into `ScoreEntryPolicy`, and E018 uses `ModularEntryPolicy`.
  - `ModularOdteStrategy` extends `OdteSpxCreditSpreadStrategy` and overrides only validation and the policy.
- Revision 1 of this plan (user review, 2026-12-03):
  - the two-call `EntryPolicy` contract;
  - the trace field `quality` (not `dataQuality`) and the D015 parity exceptions;
  - the Java and Python candle input, including the open check and an OHLC loader for both periods;
  - the preview's approval bound to inputs and build.
- **Configs:** `strategies/odte-spx-credit-spread/experiments/E018/`.
- **Script:** `scripts/m008-modular-architecture.py`. It has two modes:
  - `--preview`: replays E018 and the arms from the D015 v3 trace and the candles, outcome-free;
  - full mode: runs, parity, identities, then scoring.

  It reuses the E017 scripts' loaders, run checks, alignment, reconciliation, decomposition and criteria helpers
  through `_load`.
- **Execution:** inline (B), as in M003–M007, then one independent review of the whole change. Task 5's preview
  goes to the user. Task 6 waits for the user's commit and the user's approval of the preview.

**Tech Stack:** Java 25, Maven Wrapper, JUnit 5 / AssertJ; Python 3.12 standard library.

**Spec:** `strategies/odte-spx-credit-spread/research/M008-strategy-architecture.md` (revision 1, approved for an
implementation plan 2026-12-03, with its section 8 decisions).

## Global Constraints

- **Never commit** until the user asks. Build with `JAVA_HOME` = `C:\Program Files\Java\jdk-25.0.4.1` and
  `./mvnw`.
- **No change in `tradeevo-core`.** The core guard test must stay green.
- **Data:**
  - only 2026-04-01..11-24;
  - nothing dated after 2026-11-24 is opened;
  - the five sealed days 2026-11-25..12-02 are never read;
  - no outcome or P&L field is read before the stages that allow it.
- **Candle sampling (spec section 2):**
  - **Labels:** a label is the bar's start time, and the latest usable bar at T is the one labelled T − 5.
  - **Exact labels, no substitution:** a missing or invalid endpoint makes the fact missing.
  - **Valid bar for the M008 facts:**
    - `ModularFacts.validBar(c)` = `DiagnosticFacts.validBar(c)` and a finite open > 0;
    - `DiagnosticFacts.validBar` itself is unchanged;
    - Python's `valid_bar` is identical.
  - **Candle input parity:**
    - Java takes a candle only when o, h, l, c and vwap are all numeric (`DayData.parse`);
    - the Python loader `load_ohlc` skips a candle on the same condition and on fractional-second labels, as the E017
      loaders do;
    - it keeps (label, o, h, l, c);
    - it reads only 2026-04-01..11-24, with the span guard of `e017-validation.load_span`, and records each file's
      SHA-256.
  - **F:** the first valid bar of the day.
  - **Grid:** facts only for T on the 5-minute grid with seconds 0.
  - **`emDay`:** finite and > 0, or no facts.
  - **EM(w)** = emDay·√(w/390).
- **The four facts:**
  - **`rangeEm`:** every grid bar from F to T − 5 must be present and valid, with T − 5 ≥ F.
    `rangeEm` = (max high − min low) / EM(T − F).
  - **`move30Em`:**
    - if T − 35 ≥ F: (close[T − 5] − close[T − 35]) / EM(30), both bars valid, otherwise missing;
    - if T − 35 < F, that is, the closing endpoint 30 minutes back lies before the first valid bar:
      (close[T − 5] − open[F]) / EM(T − F), with T − 5 ≥ F. This can cover exactly 30 minutes (F 09:30, T 10:00).
  - **`callImpulseTowardEm`** = (close[T − 5] − close[T − 15]) / EM(10), with both bars valid and T − 15 ≥ F.
  - **`putImpulseTowardEm`** = −`callImpulseTowardEm`.
  - Each fact is present only when finite.
- **E018 rules (core types, E018 actions):**

  | Action | Rule |
  |---|---|
  | `STATE_BLOCK` | `rangeEm` ≥ 2.5 |
  | `DIRECTION_PUT` | `move30Em` > 0 |
  | `DIRECTION_CALL` | `move30Em` < 0 |
  | `RISK_BLOCK_PUT` | `putImpulseTowardEm` ≥ 1.0 |
  | `RISK_BLOCK_CALL` | `callImpulseTowardEm` ≥ 1.0 |

  - A block rule that is TRUE or UNKNOWN blocks.
  - A side is proposed only if exactly one direction rule is TRUE and none is UNKNOWN.
  - The risk rule checked is the proposed side's.
- **The entry order in `ModularEntryPolicy`,** after `Evaluator`'s existing checks (window, max entries, data
  error, `requiredForEntryValid`):
  1. state;
  2. direction;
  3. risk;
  4. the chosen candidate's price check (credit − slippage > 0);
  5. `minCredit` (warning only, as v3).
- **No-trade reasons:** `STATE_STRESSED`, `STATE_UNKNOWN`, `NO_DIRECTION`, `RISK_HIGH`, `RISK_UNKNOWN`,
  `INVALID_PRICE`.
- **Settings:**
  - E018 is v3's settings with `entryEnd` "12:00".
  - `version` 18, `strategyClass` `com.tradeevo.strategies.odtespx.ModularOdteStrategy`, `points` empty.
  - Everything else is identical to v3: `entryStart` 10:00, exitBy 15:45, `shortDelta` 0.10, width 10, take-profit
    0.25, stop 2.0, slippage 0.05, the VIX limits and the data ages.
- **Arms** (each is the E018 config plus three pricing cells; only the listed change):

  | Arm | Change |
  |---|---|
  | A1 | `STATE_BLOCK` removed |
  | A2 | direction rules on `spxVsVwapPct` (> 0 PUT, < 0 CALL) |
  | A3 | direction rules swapped (`move30Em` < 0 PUT, > 0 CALL) |
  | A4 | both `RISK_BLOCK_*` removed |
  | A5 | `entryEnd` "15:00" |

  The cells are (entry, mark) (0.6, 0.6), (0.6, 1.0) and (1.0, 0.6) through `priceScenario`, with `trace` false.
  The (1, 1) configs have `trace` true.
- **Trace output per step:** the four facts (when present), `moduleState` (NORMAL / STRESSED / UNKNOWN),
  `moduleSide` (CALL / PUT / NONE), `moduleRisk` (LOW / HIGH / UNKNOWN / null when there is no side), and every
  E018 rule's Truth in `ruleResults`. `callScore` and `putScore` are 0.
- **v3 unchanged.** Both checks are kept:
  - every existing Java test passes unmodified;
  - v3 step parity against D015 over 04-01..11-24 in Task 6, by A020's method (`e017-validation.trace_stage`):
    - every field and every fact is compared step by step;
    - the only exception is the four momentum facts (`spxMom10mEm`, `spxMomPrev10mEm`, `spxMomChange10mEm`,
      `spxMom20mEm`), which D015 predates;
    - those four are checked instead against an independent candle computation on every step of the new v3 trace;
    - the v3 trace has no module fact.
- **Trace field names:** the backtest trace stores data quality as `quality`, which is the `Decision` record field.
  `dataQuality` exists only in the real-time result. The preview reads `quality`.
- **Python thresholds:** Python compares `Decimal(repr(value))` with `Decimal("2.5")` and `Decimal("1.0")`, using
  the inclusive and strict inequalities above.
- **Preview hard stops (spec 3.1), with exit code 3 and no runs:**
  - a seal breach;
  - the C6 line: 5·n18 < 4·n3 or 5·n18 > 6·n3 over the combined period;
  - the v3 self-replay does not reproduce the baseline's v3 entries.
- **Preview review flags** (reported, exit code 0): a no-op among A1, A4 and A5, or a module fact available at
  10:00 on fewer than 90 % of valid days.
- **Full-mode stops** (spec 3.2):
  1. runs and binding (below);
  2. v3 step parity with D015, with the four-momentum exception above;
  3. module fact and output parity at every step of the six base traces A0–A5 (tolerance 1e-9 for facts, exact for
     outputs);
  4. entry identities equal the approved preview, and every cell equals its (1, 1) run.

  No P&L is read before stage 4 passes.
- **Approval binding:**
  - **The preview JSON records fingerprints** (SHA-256) of:
    - D015;
    - every candle file read;
    - the 28 config files: v3, the E004 cells and the 24 E018 files;
    - the M008 script and every script it loads through `_load`;
    - the engine and build files: every file under `tradeevo-core/src/main` and `tradeevo-app/src/main`, the three
      `pom.xml`, `.mvn/`, `mvnw` and `mvnw.cmd`.

    These are listed per file, with one combined SHA-256 over the sorted (path, SHA-256) list.
  - **Before the 28 runs** (Task 6, `--check-commit` mode):
    - HEAD must be clean;
    - the preview file's SHA-256 must equal the approved value;
    - every fingerprinted file at HEAD, D015 and every candle file must equal the preview's;
    - any difference stops before any run is made.
  - **Before scoring** (full mode, stage 1):
    - each of the 28 run manifests names the same engine commit, with `dirty` false;
    - its config is the fingerprinted file;
    - its span is 04-01..11-24;
    - its per-file data hashes equal the preview's candle fingerprints.
- **Scoring (spec section 5):**
  - **valid day:** in both runs' `dataDates`, without a data error; a day without a trade is 0;
  - **combined verdict:** A020's rules (INSUFFICIENT, FAIL, PASS, INCONCLUSIVE), with C6's run-derived band;
  - **go / no-go:**
    1. the mean of d is strictly greater than 0 in both periods, with no unresolved base-cell trade;
    2. the combined verdict is PASS;
    3. the base-cell net P&L of E018's own changed-day entries is strictly greater than 0;
    4. all checks passed.
  - **+12:** reported, not a gate.
  - **Dependence diagnostics:** the two A022 diagnostics on the combined d, using `dependence_anchor` from
    `m007-block-bootstrap-check.py` at `161bb08`.
- **Output:** create-only, never overwrite: `experiments/E018/preview-<commit>.md/.json` and
  `experiments/E018/result-<commit>.md/.json`.

## Review Focus

1. **The opening fallback boundary.**
   - At F = 09:35, T = 10:05 uses the fallback over 30 minutes, and T = 10:10 uses the normal case.
   - When the 09:30 bar exists but is invalid, F is 09:35.
   - A missing T − 35 bar with T − 35 ≥ F is missing, never the fallback.
2. **An intraday gap between F and T − 5** removes `rangeEm` for every later step of the day. The impulse and
   `move30Em` are lost only when their own endpoints are missing.
3. **`move30Em` exactly 0, or an UNKNOWN direction rule,** gives `NO_DIRECTION`, and no side is guessed.
4. **The `EntryPolicy` refactor leaves v3 byte-identical:** the same reasons, scores and trace fields. A tie still
   gives `TIED_SCORES`.
5. **Off-grid real-time T** (for example 10:02:17) has no module facts and gives a no-entry reason, not an
   exception.

---

### Task 1: Module facts

**Files:**
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/ModularFacts.java`
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/ModularFactsTest.java`

**Interfaces:**
- Produces: `static Map<String, Double> ModularFacts.compute(List<Candle> candles, LocalTime t, Double emDay)`. It
  returns only the present facts among `rangeEm`, `move30Em`, `callImpulseTowardEm` and `putImpulseTowardEm`.
  `ModularFacts.NAMES` lists the four.

- [ ] **Step 1: Write the failing tests** (`ModularFactsTest`, fixtures from `OdteFixtures`):
  - **at F 09:30, T 10:00:**
    - `move30Em` = (c[09:55] − o[09:30]) / (emDay·√(30/390));
    - `rangeEm` = (max h − min l over 09:30..09:55) / (emDay·√(30/390));
    - `callImpulseTowardEm` = (c[09:55] − c[09:45]) / (emDay·√(10/390)), and put = −call;
  - **at F 09:35:**
    - T 10:00 uses o[09:35] over 25 minutes;
    - T 10:05 uses the fallback over 30 minutes;
    - T 10:10 uses c[10:05] − c[09:35] over 30 minutes;
  - **an invalid 09:30 bar** gives F = 09:35. This includes a 09:30 bar whose open alone is 0 or NaN, which
    `DiagnosticFacts.validBar` would accept: `ModularFacts.validBar` rejects it, and `DiagnosticFacts.validBar` still
    returns true for it (the existing behaviour is kept);
  - **a missing 09:40 bar:**
    - at T 10:30 (T − 35 = 09:55, present), `rangeEm` is absent but `move30Em` is present;
    - at T 10:20 (T − 35 = 09:45, present), `rangeEm` is absent and `move30Em` is present;
  - **a missing T − 35 bar with T − 35 ≥ F:** `move30Em` absent, not the fallback;
  - **a missing T − 15 bar:** both impulse facts absent;
  - **emDay null, 0 or NaN:** an empty map;
  - **T with seconds ≠ 0, or off the 5-minute grid:** an empty map.
- [ ] **Step 2:** Run `./mvnw -pl tradeevo-app test -Dtest=ModularFactsTest`. Expected: FAIL, because the class
  does not exist.
- [ ] **Step 3:** Implement `ModularFacts`, with its own `validBar` that calls `DiagnosticFacts.validBar` and adds
  the open check. Make `DiagnosticFacts.exact` package-private for reuse.
- [ ] **Step 4:** Run the same command. Expected: PASS.

### Task 2: Entry policy seam, `ModularOdteStrategy` and E018 configs

**Files:**
- Create: `EntryPolicy.java`, `ScoreEntryPolicy.java`, `ModularEntryPolicy.java` and `ModularOdteStrategy.java` in
  `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/`.
- Modify: `Evaluator.java`, whose `entry(...)` score block and `score(...)` move to `ScoreEntryPolicy`;
  `OdteSpxCreditSpreadStrategy.java`, which gets `protected EntryPolicy entryPolicy(RuleSet, OdteSettings)` and
  `protected List<String> allowedActions()`.
- Create the configs: `strategies/odte-spx-credit-spread/experiments/E018/`:
  - `odte-spx-credit-spread-v18.json` and `v18-a0.6-b0.6.json`, `v18-a0.6-b1.0.json`, `v18-a1.0-b0.6.json`;
  - for each arm X in A1..A5, `v18-X.json` and `v18-X-a0.6-b0.6.json`, `v18-X-a0.6-b1.0.json`,
    `v18-X-a1.0-b0.6.json`;
  - a `README.md` with the file table and the commands of Task 6.
- Test: `ModularEntryTest.java` and `E018ConfigTest.java`.

**Interfaces:**
- **`interface EntryPolicy`,** with two separate calls:
  - **`Step evaluate(MarketView view, Map<String, Object> facts)`:**
    - called at every step, at exactly the point where `Evaluator` calls `score(facts)` today: after the
      candidates and their facts, and before the position, window and validity checks;
    - it may add facts (E018: the module facts and outputs);
    - it evaluates the policy's rules and returns
      `record Step(int callScore, int putScore, Map<String, String> ruleResults, List<String> failedGates, Object state)`;
    - this replaces the private `Scores` record;
    - every `Decision`, including `HOLD`, `CLOSE` and out-of-window steps, carries `callScore`, `putScore` and
      `ruleResults` from this `Step`, as today.
  - **`Choice choose(Step step, Map<String, Candidate> candidates)`:**
    - called only on the entry path, after `Evaluator`'s unchanged checks in their current order: window, max
      entries, data error, `requiredForEntryValid`, failed gates;
    - it returns `record Choice(String side /* "call" | "put" */, String reason /* null when a side is chosen */)`;
    - it carries no scores.
  - The price and `minCredit` checks stay in `Evaluator`, after `choose`, and apply to the chosen candidate.
- **`ScoreEntryPolicy`:**
  - `evaluate` is today's `score()`, moved unchanged;
  - `choose` is today's threshold and tie logic: `BELOW_THRESHOLD`, `TIED_SCORES`, or the side.
  - The CLOSE rules stay in `Evaluator.closeRule`, and they write into the `Step`'s `ruleResults` as today.
- **`ModularEntryPolicy`:**
  - `evaluate` puts `ModularFacts.compute(...)` into the facts, evaluates the five E018 rules, and puts
    `moduleState`, `moduleSide` and `moduleRisk` into the facts. The scores are 0, and there are no gates.
  - `choose` applies state → direction → risk and returns the side or the module reason.

- [ ] **Step 1: Write the failing tests.**
  - **The seam keeps v3's trace:** one new test in `EvaluatorEntryTest`, written against the current code first
    and green before the refactor. It pins today's behaviour so the refactor can be checked:
    - a v3 `HOLD` step, a `CLOSE` step and an out-of-window (10:00 − 5) step carry non-zero `callScore` and
      `putScore` and the full `ruleResults`;
    - a failed gate still gives `GATE_FAILED` before the threshold;
    - a tie still gives `TIED_SCORES`.
  - **`ModularEntryTest`:**
    - NORMAL with `move30Em` > 0 and a LOW put impulse opens the PUT;
    - `rangeEm` 2.5 exactly gives `STATE_STRESSED`;
    - 2.4999 does not;
    - a missing `rangeEm` gives `STATE_UNKNOWN`;
    - `move30Em` 0 gives `NO_DIRECTION`;
    - a put impulse of 1.0 exactly gives `RISK_HIGH`, and 0.9999 opens;
    - the risk is checked on the proposed side only: a high call impulse does not block a PUT;
    - a missing impulse gives `RISK_UNKNOWN`;
    - 12:00 opens, and 12:05 gives `OUTSIDE_ENTRY_WINDOW`;
    - after an entry, the modules are traced and decide nothing;
    - the trace has `moduleState`, `moduleSide` and `moduleRisk`, with scores 0;
    - off-grid T gives `STATE_UNKNOWN`.
  - **`E018ConfigTest`:**
    - v18 equals v3's settings except `entryEnd`, `version`, `points` and `strategyClass`;
    - the five rules and actions are exactly those in Global Constraints;
    - each arm differs from v18 only as listed;
    - each cell differs from its (1, 1) config only in `trace` and `priceScenario`;
    - `ModularOdteStrategy.validate` accepts every E018 config and rejects a `SCORE_CALL` rule;
    - v3's strategy rejects an E018 action.
- [ ] **Step 2:** Run `./mvnw -pl tradeevo-app test -Dtest='ModularEntryTest,E018ConfigTest'`. Expected: FAIL.
- [ ] **Step 3:** Implement the seam (a pure move of v3's code, the decision order unchanged), the policy, the class
  (`@Component`) and the configs.
- [ ] **Step 4:** Run the full build `./mvnw verify`. Expected: all tests pass, including every existing v3 test
  unmodified and the core guard test.

### Task 3: Preview (outcome-free)

**Files:**
- Create: `scripts/m008-modular-architecture.py` and `scripts/test_m008_modular_architecture.py`

**Interfaces:**
- `load_ohlc(raw_dir, date) -> {label seconds: (label, o, h, l, c)}`:
  - it uses the candle-input parity rule in Global Constraints;
  - it refuses dates after 2026-11-24 with `d10.ReadGuardError`;
  - it records each file's SHA-256 for the fingerprints.
- `valid_bar(bar)` mirrors `ModularFacts.validBar`.
- `facts4(index, t, em) -> dict` mirrors `ModularFacts.compute`, where `index` is from `load_ohlc`.
- `modules(facts, arm) -> (state, side, risk)` for arm in A0..A5.
- `replay_day(rows, step_facts, arm, entry_end) -> entry | None`:
  - it uses the trace row's `quality` (spx, vix, add, walls all VALID), `reason` (skips `DATA_ERROR`) and
    `candidates` price − 0.05 > 0;
  - an entry is `[time, side, shortStrike, longStrike]`.
- `v3_self_replay(rows) -> entry | None` reproduces v3 from the trace scores (E017's `replay_day` in v3 mode).
- `fingerprints() -> dict` covers the files listed in Approval binding: per-file SHA-256 and the combined hash.
- `preview(baseline, raw_dir) -> dict`. Its keys are:
  - `fingerprints`;
  - `coverage`, `activations`, `entriesByHour`;
  - `ids[arm][date]`, `classes[arm]`, `decidedBy[module]`;
  - `c6`, `stops`, `flags`.
- Exit codes: 0 when it is done (flags are allowed), 3 on a hard stop, 2 on bad input.

- [ ] **Step 1: Write the failing tests:**
  - `load_ohlc`:
    - it keeps the open;
    - it skips a candle without vwap, as Java does;
    - it accepts a reference date (09-15);
    - it refuses 11-25;
  - `valid_bar` rejects an open of 0 or NaN;
  - `facts4` against the same cases as Task 1, with the same numbers;
  - the preview reads `quality`: a row with `quality` VALID and no `dataQuality` key is eligible;
  - `fingerprints`: changing one byte of a listed file changes the combined hash.
  - the module boundaries (2.5, 0, 1.0, UNKNOWN);
  - `replay_day`:
    - the first passing step wins;
    - a non-VALID wall blocks;
    - an invalid price skips the step;
    - A5 allows 15:00, and A0 stops at 12:00;
  - the arm rule variants (A2 uses `spxVsVwapPct` from the trace facts; A3 is swapped);
  - the C6 stop at 5·n < 4·n3 and at 5·n > 6·n3, with the boundary included;
  - a seal stop on a date after 11-24;
  - the no-op flag;
  - the 90 % coverage flag;
  - no outcome fields are read: the replay ignores `horizon*`, `exit*` and `netPnl`, and a test feeds poisoned
    values to prove it.
- [ ] **Step 2:** Run `python -m pytest scripts/test_m008_modular_architecture.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement, reusing `e017-trend-continuation.py` (`load_exact`, `changed_days`, `classify`) and
  `e017-validation.py` (`load_span`, `Candles`, `in_period`) through `_load`.
- [ ] **Step 4:** Run the same command. Expected: PASS.

### Task 4: Full mode (checks, then scoring)

**Interfaces:**
- CLI, two modes:
  - `--check-commit --preview-file P.json --preview-sha SHA --baseline D015.json --raw-dir RAW`: the check before
    the runs, from Approval binding; exit code 0 or 3;
  - full mode: `--baseline D015.json --raw-dir RAW --preview-file P.json --preview-sha SHA --run LABEL:CELL=PATH`,
    with 28 `--run` arguments; LABEL is one of v3 and A0..A5, and CELL one of 1-1, 0.6-0.6, 0.6-1.0 and
    1.0-0.6.
- The stages, each run only if the previous one passed:
  1. **Runs and binding:**
     - the preview's SHA-256 matches the approved value;
     - all 28 manifests name one engine commit with `dirty` false;
     - each config matches its fingerprinted file;
     - each span is exactly 04-01..11-24;
     - the per-file data hashes equal the preview's candle fingerprints;
     - the seal holds.
  2. **v3 step parity:** against D015 over 04-01..11-24, through `e017-validation.trace_stage`'s method. Every field
     and fact is compared except the four momentum facts, which are checked against the candle computation
     instead.
  3. **Module fact and output parity:** every step of the six base traces A0–A5, against `facts4` and `modules`.
  4. **Identities:** each (1, 1) against the preview whose SHA-256 the user approved; each cell against its own
     (1, 1).
  5. **Reconciliations:** v3 trades equal D015's, P&L included; on unchanged days, every arm equals v3 per cell.
  6. **Scoring:**
     - per period: d, metrics in four cells, the decomposition (removed / added / replacement);
     - the combined verdict, the go / no-go, the ablation A0 − arm by period and hour;
     - the +12 line and the dependence diagnostics.
- Exit codes: 0 when scored, 3 on a failed stage (with the stage named), 2 on bad input.

- [ ] **Step 1: Write the failing tests:**
  - stage 1:
    - a manifest with another commit fails;
    - a manifest with `dirty` true fails;
    - a data hash that differs from the preview fails;
    - a preview SHA mismatch fails;
  - `--check-commit` fails when one fingerprinted file at HEAD differs, and when the tree is dirty;
  - stage 2 passes when only the four momentum facts are new, and fails on any other fact difference;
  - a stage-3 failure on `rangeEm` alone, and on `moduleRisk` alone;
  - a stage-4 failure on one cell;
  - no P&L key is touched before stage 4 passes, using a poisoned P&L field;
  - the verdict rows 1–5;
  - the go / no-go:
    - a mean of 0.0 in one period fails, because the inequality is strict;
    - an unresolved base-cell trade fails condition 1;
    - added and replacement net exactly 0 fails;
  - valid days without a trade count 0;
  - the create-only output refuses an existing file.
- [ ] **Step 2:** Run `python -m pytest scripts/test_m008_modular_architecture.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement, reusing `e017-validation.py` (`run_problems`, `trace_stage`, the stage 6
  reconciliations, `score_periods` building blocks) and `e017-trend-continuation.py` (`_score` criteria, verdict
  table), with E018 in place of v17 and the combined period added.
- [ ] **Step 4:** Run `python -m pytest scripts -q` (the whole Python suite). Expected: all pass.

### Task 5: Review and the real-data preview (user gate)

- [ ] **Independent review** of Tasks 1–4 against the spec and the Review Focus. Its findings are fixed with
  tests.
- [ ] **Real-data preview, run once:**
  - command: `python scripts/m008-modular-architecture.py --preview --baseline C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json --raw-dir C:/Workspaces/sharedData/ODTE-SPX/rawdata --out strategies/odte-spx-credit-spread/experiments/E018/preview-<commit>`;
  - it prints counts only;
  - expected: exit code 0 or 3. On 3, stop and report the stop.
- [ ] **Report to the user:** the preview counts, the flags and the preview's SHA-256. Nothing is run until the
  user approves the preview and asks for the commit.

### Task 6 (after the user's commit and preview approval): runs, result and analysis

- [ ] **Before any run:** `--check-commit` against the approved preview SHA-256. Any difference stops the task
  before any run.
- [ ] **Build** from the clean commit (a full clone, not a worktree, per A020).
- [ ] **Make the 28 runs over 04-01..11-24**, each exactly once:
  - v3 (1, 1) is `odte-spx-credit-spread.json`, and its three cells are `experiments/E004/*.json`;
  - A0–A5 use the E018 configs;
  - the CLI output goes to log files, which are not read.
- [ ] **Score once with full mode,** and save the unedited output as `experiments/E018/result-<commit>.md/.json`.
- [ ] **Write-up:** write A023, the lessons and the index entries. The human decision stays PENDING.
