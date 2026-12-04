# M009 / E019 Volatility-Expansion Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Build E019 (config version 19, strategy ID `odte-spx-credit-spread`): v3 with one gate applied to v3's own
  `OPEN`.
- Build its two diagnostic arms (A1, A2) as configs.
- Build the script that does three things:
  - makes the outcome-free count (D2);
  - checks the clean commit;
  - checks the 16 runs and scores the pre-decided screen (D3).

**Architecture:**
- **Engine (app only, no core change):**
  - **`ExpansionGate`** is a per-day filter on decisions, in the same place as the E009 `EntryConfirmation`: after
    `Evaluator` has returned its final decision. It acts only on an `OPEN`, and only when that step's gate rule is
    TRUE. It then turns the `OPEN` into `NO_TRADE` and closes the day.
  - **`ExpansionGatePolicy`** wraps v3's `ScoreEntryPolicy` unchanged. It adds the fact `rangeEm` (from
    `ModularFacts`) and records the gate rule's three-valued result in `ruleResults`.
  - **`BacktestReplay` and the real-time `decideAt` path** get an optional filter. v3 passes none, so v3 is
    unchanged.
  - **`ExpansionGateOdteStrategy`** extends `OdteSpxCreditSpreadStrategy`. It overrides the actions, the policy,
    the filter and validation.
- **Configs:** `strategies/odte-spx-credit-spread/experiments/E019/`.
- **Script:** `scripts/m009-expansion-gate.py`.
  - It reuses the pure helpers of `scripts/m008-modular-architecture.py` through `_load`: the candle loader,
    `facts4_detail`, `truth`, hashing, git readers, v3 parity, valid days, daily differences and criteria.
  - It has its own config list, fingerprints, checks and report.
- **Execution:**
  - inline (B), as in M008, then one independent review of the whole change;
  - Task 5's count goes to the user;
  - Task 6 waits for the user's confirmation of the count and the user's request to commit.

**Tech Stack:** Java 25, Maven Wrapper, JUnit 5 / AssertJ; Python 3.12 standard library (`unittest`; pytest is not
installed).

**Spec:** `strategies/odte-spx-credit-spread/research/M009-market-behaviour-thesis.md` (revision 1, approved for an
implementation plan 2026-12-03, decisions D1–D5 in its section 12).

## Global Constraints

- **Never commit** until the user asks. Build with `JAVA_HOME` = `C:\Program Files\Java\jdk-25.0.4.1` and `./mvnw`.
- **No change in `tradeevo-core`.** The core guard test must stay green.
- **v3 is unchanged:** every existing test passes unmodified, and v3's trace is identical to D015's (stage 2).
- **Data:**
  - only 2026-04-01..11-24 is read;
  - nothing dated after 2026-11-24 is opened, and 2026-11-25..12-02 is never read;
  - no P&L, price path after entry, or exit field is read before the stages that allow it (stage 5 and later).
- **The gate (D1),** with fixed values:
  - E019 gate rule `expansion-gate`, action `EXPANSION_BLOCK`:
    `All[ Compare(rangeEm >= 1.6), Compare(vixChange > 0) ]`;
  - A1: `Compare(rangeEm >= 1.6)`; A2: `Compare(vixChange > 0)`.
  - `rangeEm` is the M008 `ModularFacts` value, unchanged:
    - (max high − min low over every valid grid bar from F to T − 5) / (emDay · √((T − F) / 390));
    - F is the first valid bar.
  - `vixChange` is v3's fact: VIX now − the validated opening VIX.
- **Remove-only invariant (spec section 4):**
  - The gate is consulted only for a decision whose kind is `OPEN`. That decision is final: v3's score, threshold,
    ties, data checks, price and credit checks have all passed.
  - **Gate TRUE:** the `OPEN` becomes `NO_TRADE` with reason `EXPANSION_GATE`, and every later `OPEN` that day
    becomes `NO_TRADE` with reason `EXPANSION_DAY_CLOSED`.
  - **Gate FALSE or UNKNOWN (or the rule result absent):** the decision is returned unchanged.
  - **Any other decision kind** is returned unchanged, before and after the day closes. An EXPANDING proxy at a step
    without a v3 `OPEN` does not close the day.
- **The changed decision** keeps the original decision's time, scores, `ruleResults`, facts, quality and
  candidates. Its side and candidate are null, and its warnings are empty.
- **Settings:** E019, A1 and A2 are v3's settings exactly, except:
  - `version` 19;
  - `strategyClass` `com.tradeevo.strategies.odtespx.ExpansionGateOdteStrategy`;
  - the description;
  - the gate rule appended after v3's rules.

  `entryConfirmationSteps` must be 1 (the class rejects anything else).
- **Pricing cells:** each config plus `a0.6-b0.6`, `a0.6-b1.0` and `a1.0-b0.6`. A cell file differs from its base
  only in `trace` false and `priceScenario`. v3's cells are the existing `experiments/E004/*.json`.
- **D2 band:**
  - the denominator is D015's 111 v3 `OPEN` steps (any other count is a stop);
  - E019 must remove 6–22 entries combined;
  - at most 11 entries may have either fact missing;
  - development and reference are reported but have no band;
  - A1 and A2 counts are descriptive.
- **D3 screen, base cell:**
  - the v3 trades E019 removes must net ≤ 0 in development and, separately, in the reference;
  - C6 and C8 must pass in the combined period;
  - a period with zero removals is reported as giving no screen evidence;
  - A1 and A2 are diagnostics.
- **Outputs are create-only.** Exit codes: 0 when done; 3 on a stop or a failed check; 2 on bad input.

## Review Focus

1. **Days that start at 09:35** (77 of 148 files have no 09:30 candle, D013). `rangeEm` must use F = 09:35 and
   elapsed T − F, in Java and Python alike. Tested in Task 3.
2. **An invalid opening VIX** (D007) makes `vixChange` absent, so the gate is UNKNOWN and v3's `OPEN` stands. Tested
   in Task 1 (filter) and Task 3 (count: counted as missing, not removed).
3. **Exact boundaries:** `rangeEm` exactly 1.6 is TRUE, and `vixChange` exactly 0 is FALSE. This must hold with the
   engine's exact BigDecimal comparison and Python's `Decimal`. Tested in Task 3.
4. **A real-time call after a gated step while a position is held** (the user traded anyway): exits must be
   untouched, so HOLD and CLOSE pass through. Tested in Task 1.
5. **A count or result file that already exists** must not be overwritten (create-only). Tested in Task 3.

---

### Task 1: The gate filter and its two hooks (v3 unchanged)

**Files:**
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/OpenFilter.java`
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/ExpansionGate.java`
- Modify: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/BacktestReplay.java` (constructor, the
  entry-side step in `replay`)
- Modify: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/OdteSpxCreditSpreadStrategy.java` (the
  `openFilter` seam, `backtest`, `evaluation`)
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/ExpansionGateTest.java`

**Interfaces:**
- Produces:
  - `interface OpenFilter { Decision apply(Decision d); }` (package-private). One instance per day.
  - `final class ExpansionGate implements OpenFilter`:
    - constructor `ExpansionGate(String ruleName)`;
    - constants `REASON_GATE = "EXPANSION_GATE"` and `REASON_CLOSED = "EXPANSION_DAY_CLOSED"`.
  - `BacktestReplay(Evaluator, OdteSettings, LocalTime close, Supplier<OpenFilter> filters)`. The existing
    three-argument constructor passes null.
  - In `OdteSpxCreditSpreadStrategy`:
    - `OpenFilter openFilter(RuleSet rules)`: package-private; v3 returns null;
    - `static Decision gateAt(Evaluator, OdteSettings, DayData, LocalTime close, LocalTime t, TradingState,
      Decision d, OpenFilter filter)`.

- [ ] **Step 1: Write the failing tests** in `ExpansionGateTest`. Build decisions directly with the `Decision`
  constructor, using `ruleResults` {`"expansion-gate"`: TRUE/FALSE/UNKNOWN}.
  - `aFalseOrUnknownGateReturnsTheOpenUnchanged`: the same instance for FALSE, UNKNOWN and an absent key.
  - `aTrueGateCancelsTheOpenAndClosesTheDay`:
    - 10:00 `OPEN` with TRUE → `NO_TRADE`, reason `EXPANSION_GATE`, side null, candidate null, the same
      scores, `ruleResults`, facts and candidates;
    - 10:05 `OPEN` with FALSE → `NO_TRADE`, reason `EXPANSION_DAY_CLOSED`.
  - `anExpandingStepWithoutAnOpenDoesNotCloseTheDay`: 10:00 `NO_TRADE` with TRUE (unchanged), then 10:05 `OPEN`
    with FALSE → unchanged `OPEN`.
  - `holdAndCloseAlwaysPassThrough`: after a gated `OPEN`, `HOLD` and `CLOSE` decisions come back as the same
    instance (Review Focus 4).
  - `replayWithAGatedOpenHasNoTradeThatDay`: `BacktestReplay` with a stub filter that gates the first `OPEN`, on
    `OdteFixtures.flatDay()` with settings where v3 opens. Expect:
    - zero trades;
    - before the gated step, the trace equals the no-filter replay step for step;
    - at the gated step, only the decision, side, candidate, reason and warnings differ;
    - after it, no step is `OPEN`, and every step where the evaluator returned `OPEN` carries
      `EXPANSION_DAY_CLOSED`.
    - The no-filter replay is holding a position by then, so later steps are not compared field by field.
  - `realTimeAfterAGatedStepIsClosed`: `gateAt` at 10:30 on a day where v3 opens from 10:00 and the stub gates
    10:00 → `NO_TRADE` with `EXPANSION_DAY_CLOSED`. With a held position (`stateAt` returns one), the same call
    returns `evaluate`'s decision unchanged.
- [ ] **Step 1b: Write the failing regression test through the real real-time entry** in `E019ConfigTest` (Task 2
  owns the class; the test is written in Task 2, Step 1, and must fail before `gateAt` uses the boundary below).
  - `realTimeOffGridOpenAfterAGatedGridStepIsBlocked`: `ExpansionGateOdteStrategy.run` in `RunMode.EVALUATION`
    with `settings.asOf` "10:02", on a fixture day where v3 opens at 10:00 and at 10:02 and the gate is TRUE at
    10:00. With confirmation steps 1, v3 can return an off-grid `OPEN`. Expect:
    - the result's decision is `NO_TRADE` with reason `EXPANSION_DAY_CLOSED`;
    - the same day with a position held in the file's `positions` at 10:02 returns v3's `HOLD` or `CLOSE`
      unchanged.
- [ ] **Step 2: Run** `./mvnw -q -pl tradeevo-app test -Dtest=ExpansionGateTest`. Expected: compilation failure
  (`OpenFilter`, `ExpansionGate` and the 4-argument constructor do not exist).
- [ ] **Step 3: Implement.**
  - **`ExpansionGate`:** one boolean `closed`, with the rules of Global Constraints, "Remove-only invariant".
  - **`BacktestReplay.replay`:**
    - take `filter = filters == null ? null : filters.get()` once per day;
    - after the confirmation step, and only when `open == null` and the step is not pre-window, set
      `d = filter.apply(d)` before `trace.add(d)`.
  - **`gateAt`:**
    - with a position held at `t`, or a null filter, return `d`;
    - otherwise go over the grid steps `entryStart + k · step` (k ≥ 0, seconds 0) that are **strictly earlier
      than `t`**. Evaluate each with `stateAt` at that step, skip steps with a held position, and feed the decision
      to `filter`;
    - then process the current decision: `filter.apply(d)`.
    - So an `OPEN` at 10:00 that was gated also blocks an off-grid `OPEN` at 10:02.
  - **`evaluation`:** call `gateAt` after `decideAt`.
  - **`backtest`:** pass `() -> openFilter(context.rules())` to `BacktestReplay` when it is non-null.
- [ ] **Step 4: Run** `./mvnw -q -pl tradeevo-app test -Dtest=ExpansionGateTest`. Expected: PASS. Then run
  `./mvnw -q verify`. Expected: all tests pass, with no existing test modified.
- [ ] **Step 5: No commit** (CLAUDE.md). Record the task in the ledger.

### Task 2: E019 policy, strategy class and configs

**Files:**
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/ExpansionGatePolicy.java`
- Create: `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/ExpansionGateOdteStrategy.java`
- Create: `strategies/odte-spx-credit-spread/experiments/E019/` with these files:
  - `odte-spx-credit-spread-v19.json` and `v19-{a0.6-b0.6,a0.6-b1.0,a1.0-b0.6}.json`;
  - `v19-A1.json` and `v19-A2.json`, each with its three cells;
  - `README.md`.

  That is 12 configs, written once by a scratchpad generator; the files are the source of truth.
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/E019ConfigTest.java`

**Interfaces:**
- Consumes: Task 1's `OpenFilter`, `ExpansionGate(String)` and `openFilter(RuleSet)`.
- Produces:
  - `ExpansionGatePolicy implements EntryPolicy`, with `ACTION = "EXPANSION_BLOCK"`:
    - `evaluate` puts `rangeEm` into the facts when `ModularFacts.compute` returns it;
    - it then returns the delegate `ScoreEntryPolicy`'s step, with the gate rule's `Truth.name()` added to
      `ruleResults`;
    - `choose` delegates unchanged.
  - `@Component ExpansionGateOdteStrategy`:
    - `allowedActions()` = v3's `ACTIONS` plus `EXPANSION_BLOCK`;
    - `entryPolicy` returns `ExpansionGatePolicy`;
    - `openFilter` returns `new ExpansionGate(<the EXPANSION_BLOCK rule's name>)`;
    - `validate` adds two errors: one when the number of `EXPANSION_BLOCK` rules is not exactly 1, and one when
      `entryConfirmationSteps` ≠ 1.

- [ ] **Step 1: Write the failing tests** in `E019ConfigTest`:
  - `v19IsV3PlusTheGateRule`:
    - the settings equal v3's;
    - the rules equal v3's plus one rule named `expansion-gate`, action `EXPANSION_BLOCK`, type `All` over
      `rangeEm >= 1.6` and `vixChange > 0`;
    - `version` 19 and the class name as in Global Constraints.
  - `eachArmDiffersFromV19OnlyInTheGateRule`: A1's gate is `Compare rangeEm >= 1.6`, A2's is
    `Compare vixChange > 0`; the descriptions are excluded from the comparison.
  - `pricingCellsDifferOnlyInTraceAndPriceScenario`: all 9 cells.
  - `theGateClassRequiresExactlyOneGateRuleAndNoConfirmation`: zero or two `EXPANSION_BLOCK` rules → an error;
    `entryConfirmationSteps` 2 → an error; v3 itself rejects `EXPANSION_BLOCK`.
  - `theGateRuleIsUnknownWhenVixChangeIsMissing`: `ExpansionGatePolicy.evaluate` on facts without `vixChange` and
    with `rangeEm` 2.0 → `ruleResults["expansion-gate"]` = `UNKNOWN`, and v3's scores are unchanged (Review Focus 2).
  - `aGatedFixtureDayMatchesV3UntilTheGate`: run v3 and v19 through `BacktestReplay` on a fixture day built for the
    gate. The day has wide candles from 09:30 (rangeEm ≥ 1.6 at 10:00) and VIX above its opening value.
    - before the gated step, the v19 trace equals v3's on every field except the facts' `rangeEm` and the gate's
      `ruleResults` entry;
    - from the gated step on, v19 has no `OPEN`;
    - v19 has no trade.
  - `realTimeOffGridOpenAfterAGatedGridStepIsBlocked`: as specified in Task 1, Step 1b.
  - `aMissingVixChangeWithASmallRangeKeepsTheOpenAndTheRuleIsFalse`: at v3's `OPEN` step, `rangeEm` < 1.6 and
    `vixChange` absent. The `OPEN` stands, and `ruleResults["expansion-gate"]` = `FALSE`, because `All(FALSE,
    UNKNOWN)` is FALSE.
  - `anUngatedFixtureDayEqualsV3`: on `OdteFixtures.flatDay()` (where `rangeEm` < 1.6), the whole v19 trace and its
    trades equal v3's, apart from the same two entries.
- [ ] **Step 2: Run** `./mvnw -q -pl tradeevo-app test -Dtest=E019ConfigTest`. Expected: FAIL (no configs, no class).
- [ ] **Step 3: Implement** the policy and the class. Write the 12 configs with a scratchpad generator in the M008
  manner: deep copy of v3, `json.dumps(indent=2, ensure_ascii=False)` plus "\n", UTF-8. Write the README with the
  table of files and the commands of Task 6.
- [ ] **Step 4: Run** `./mvnw -q -pl tradeevo-app test -Dtest=E019ConfigTest`, then `./mvnw -q verify`. Expected:
  PASS, and all tests pass.
- [ ] **Step 5: No commit.** Record the task in the ledger.

### Task 3: Script, count mode (D2)

**Files:**
- Create: `scripts/m009-expansion-gate.py`
- Test: `scripts/test_m009_expansion_gate.py`

**Interfaces:**
- Consumes: from `m008-modular-architecture.py` (loaded as `m8`):
  - `load_ohlc`, `facts4_detail` and `truth`;
  - `sha256`, `sha256_bytes` and `_norm_sha`;
  - `git_show`, `git_status`, `_write_new` and `_read`;
  - `CANDLE_SHA`, `CELL_NAMES` and `CELL_TUPLES`.

  `e17v.PERIODS` and `SPAN` are reached through `m8`.
- Produces:
  - constants: `LABELS = ("v3", "E019", "A1", "A2")`, `GATED = ("E019", "A1", "A2")`, `KAPPA = Decimal("1.6")`,
    `GATE_RULE = "expansion-gate"`, `DENOMINATOR = 111`, `BAND = (6, 22)`, `MISSING_MAX = 11`, and
    `CONFIG_FILES[(label, cell)]`;
  - `gate_truth(facts: dict, label: str) -> str`. Kleene AND for E019: FALSE if either part is FALSE, else
    UNKNOWN if either is UNKNOWN, else TRUE. A single `truth` for A1 and for A2.
  - `v3_entries(baseline: dict) -> list[dict]`: D015 trace rows with `decision == "OPEN"` in the span, in date
    order.
  - `entry_facts(row: dict, index: dict) -> dict`: `{"rangeEm": float|None, "vixChange": float|None}`. `rangeEm`
    comes from `m8.facts4_detail(index, t, emDay)`; `vixChange` from the row's facts.
  - `count(baseline: dict, raw_dir: str, baseline_path) -> dict`. Keys:
    - `entries`: one record per v3 entry, with date, time, side, the two fact values, `missing` (true when either
      fact is absent) and `rule[label]` (each label's gate truth);
    - `removed[label][period]`: the entries whose `rule[label]` is TRUE;
    - `missing[period]`: the entries with `missing` true. This is the D2 coverage limit. It is independent of the
      rule result: `All(FALSE, UNKNOWN)` is FALSE, and such an entry is kept but still counts as missing.
    - `stops` (list of str);
    - `fingerprints`:
      - `repo`: the engine dirs, the build files, `config/pricing-models.json`, the 12 E019 configs plus v3's 4,
        and the loaded scripts;
      - `candles`;
      - `baseline`.
  - `render_count(doc, sha=None) -> str`.
  - CLI `--count --baseline D015 --raw-dir RAW --out PREFIX`. It writes `PREFIX.json` and `PREFIX.md`, create-only.

- [ ] **Step 1: Write the failing tests:**
  - `test_gate_truth_boundaries`: `rangeEm` 1.6 and `vixChange` 0.01 → TRUE; `vixChange` 0.0 → FALSE; `rangeEm`
    1.5999999 → FALSE; `vixChange` None → UNKNOWN for E019 and A2 but not for A1 (Review Focus 3).
  - `test_kleene_and`: FALSE with UNKNOWN → FALSE.
  - `test_range_uses_the_first_valid_bar_0935`: a synthetic index starting at 09:35. `rangeEm` at 10:00 uses the
    25 elapsed minutes (Review Focus 1).
  - `test_count_only_reads_open_rows_and_never_the_trades`: a baseline whose `details.trades` raises on access →
    the count still runs.
  - `test_count_band_stops`: removals 5 and 23 → a stop each; 6 and 22 → none; 12 unknown → a stop; a denominator
    of 110 → a stop.
  - `test_unknown_entries_are_not_removed` (Review Focus 2).
  - `test_small_range_with_missing_vix_change_is_missing_but_rule_false`: `rangeEm` 1.2 and `vixChange` None →
    `missing` true, `rule["E019"]` = "FALSE", not removed, and counted in `missing[period]`.
  - `test_pricing_models_file_is_fingerprinted`: `config/pricing-models.json` is in `fingerprints.repo.files`.
  - `test_seal_guard`: an OPEN row dated 2026-11-25 → `ReadGuardError` before the file is opened.
  - `test_outputs_are_create_only`: a second write to the same prefix → exit 2, and the first file is unchanged
    (Review Focus 5).
- [ ] **Step 2: Run** `python -m unittest scripts/test_m009_expansion_gate.py -v`. Expected: errors (module
  missing).
- [ ] **Step 3: Implement** the functions above. The fingerprints follow m008: repo files CRLF-normalised, D015 and
  candles on raw bytes, binding at a commit through `git show`.
- [ ] **Step 4: Run** the tests. Expected: PASS. Then run `python -m unittest discover -s scripts -p "test_*.py"`.
  Expected: all pass.
- [ ] **Step 5: No commit.** Record the task in the ledger.

### Task 4: Script, `--check-commit` and full mode (D3)

**Files:** Modify `scripts/m009-expansion-gate.py`; test `scripts/test_m009_expansion_gate.py`.

**Interfaces:**
- Consumes:
  - Task 3's names;
  - from `m8`: `v3_parity_problems`, `valid_days`, `daily_d`, `stats` and `criteria`;
  - `e15.metrics` and `e15.day_pnl` through `m8`.
- Produces:
  - `check_commit(count_path, approved_sha, baseline_path, raw_dir, reader=m8.git_show, status=m8.git_status) ->
    list[str]`;
  - `full_mode(runs: dict, baseline, raw_dir, count_path, approved_sha, baseline_path, commit, reader, local) -> dict`;
  - `render_result(rep) -> str`;
  - CLI `--check-commit` and the full mode with `--run LABEL:CELL=RUN.json` repeated 16 times.

**Full mode, in order. Any problem stops it before the next stage:**

| Stage | Check |
|---|---|
| 1 | **Binding.** The count file's SHA is the approved one, and the count has no stop. The 16 runs: one clean engine commit, COMPLETED, the span, the class, the price scenario, and the strategy equal to its config file. Their `dataHash`, `dataFiles`, closed and missing dates, and `pricingHash` all equal D015's. The repo files at the run commit and in the scoring working tree equal the count's fingerprints, and D015 and the candles are unchanged. Seal. |
| 2 | **v3 (1,1) parity with D015,** step by step (`m8.v3_parity_problems`). |
| 3 | **Gate parity, on each gated label's (1,1) trace.** On every step, `rangeEm` equals Python's within 1e-9 (both present or both absent). The gate's `ruleResults` entry equals `gate_truth`. On a day without a gated step, every step equals v3's on every field except `rangeEm` and the gate entry. On a gated day, the same holds before the gated step. The gated step is v3's `OPEN` step turned into `NO_TRADE` / `EXPANSION_GATE`, and after it there is no `OPEN`. |
| 4 | **Identities.** Each gated label's kept trades have exactly v3's identities (date, entry time, side, strikes). Its removed days equal the count's `removed[label]`. Each cell has the same identities as its (1,1). |
| 5 | **Reconciliation, in all four cells, day by day.** v3's trades equal D015's in the base cell. Every kept trade's result equals v3's same trade. On every valid day, E − v3 equals exactly 0 on a kept day, and minus v3's day P&L on a removed day. **An unresolved trade** (net P&L null) on either side makes that day's difference unverifiable. That is a reconciliation failure: scoring stops. |
| 6 | **Score.** Per period: d statistics, the removed trades listed with their net in each cell, C1–C8 (`m8.criteria`), and the screen of Global Constraints with an evidence flag per period. A1 and A2 are descriptive. |

- [ ] **Step 1: Write the failing tests:**
  - `test_check_commit_refuses_a_changed_config` and `test_check_commit_refuses_a_dirty_tree`;
  - `test_stage1_refuses_a_pricing_hash_that_differs_from_d015`;
  - `test_stage3_flags_an_open_after_the_gated_step`;
  - `test_stage4_flags_a_kept_trade_with_other_strikes`;
  - `test_stage5_requires_d_to_be_minus_the_removed_net`: 1e-12 off → a problem;
  - `test_stage5_unresolved_trade_stops_scoring`: a removed v3 trade with `netPnl` None in one cell → a
    reconciliation problem, and no score section;
  - `test_stage1_refuses_a_run_from_another_commit`: one run whose `engineCommit` differs from the others, or from
    the commit given with `--commit` → a problem;
  - `test_screen_zero_removals_in_a_period_reports_no_evidence`: the period is marked "no screen evidence", and its
    ≤ 0 condition is not counted as support;
  - `test_screen_fails_when_removed_trades_net_positive_in_one_period`;
  - `test_screen_needs_c6_and_c8_combined`.
- [ ] **Step 2: Run** the tests. Expected: FAIL (the functions are missing).
- [ ] **Step 3: Implement** the stages with synthetic-run fixtures in the tests, as in `test_m008_*`.
- [ ] **Step 4: Run** the script's tests and the whole Python suite. Expected: all pass.
- [ ] **Step 5: No commit.** Record the task in the ledger.

### Task 5: Final review, then the real-data count (D2), then stop

- [ ] **Step 1: One independent review** of Tasks 1–4 on the most capable model, with this plan's Review Focus.
  Critical and Important findings are fixed in one pass, each RED→GREEN. Minors are recorded and reported.
- [ ] **Step 2: Run the count once** from the working tree:
  ```
  python scripts/m009-expansion-gate.py --count --baseline C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json --raw-dir C:/Workspaces/sharedData/ODTE-SPX/rawdata --out strategies/odte-spx-credit-spread/experiments/E019/count-<HEAD>-worktree
  ```
  Expected: exit 0 inside the band, or exit 3 with the stop reasons. Either way, the thresholds are not touched.
- [ ] **Step 3: Report to the user:**
  - the counts by period;
  - the removed days and their fact values;
  - the entries with either fact missing (and their rule results);
  - the count JSON's SHA-256;
  - every ruling and deferred minor.

  The count, its SHA-256 and the review record go to the user **uncommitted**. **Stop here.** Task 6 waits for the user
  to confirm the count and its SHA-256 and to ask for the commit.

### Task 6 (after the user confirms the count and commits): runs, screen, analysis

- [ ] **`--check-commit`** from a clean full clone against the approved count SHA. Pass the committed count blob
  (`git show <commit>:<count>`), because autocrlf rewrites checkouts (A023). Any difference stops the task before
  any run.
- [ ] **Build** in the clone (`./mvnw verify`).
- [ ] **16 runs over 2026-04-01..11-24**, each exactly once, CLI logs not read:
  - v3: `odte-spx-credit-spread.json` and `experiments/E004/a0.6-b0.6.json`, `a0.6-b1.0.json`, `a1.0-b0.6.json`;
  - E019, A1, A2: the E019 configs.
- [ ] **Manifest metadata only, before any P&L.** For each of the 16 runs:
  - `engineCommit` must equal the approved E019 implementation commit;
  - `engineDirty` must be false;
  - `dataHash` and `pricingHash` must equal D015's.

  The runs load `config/pricing-models.json` from the clean clone. That file is fingerprinted in the count.
  Stage 1 repeats these checks. The full mode takes `--commit <approved commit>` and requires every run's
  `engineCommit` to equal it.
- [ ] **Score once in full mode,** and save the unedited output as `experiments/E019/result-<commit>.md/.json`.
- [ ] **Write-up:** A024, the lessons and the index rows. The freeze decision (D4) stays with the user.
