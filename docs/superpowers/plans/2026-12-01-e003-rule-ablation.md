# E003 Rule Ablation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the E003 configs (3a: positive-gamma weight 0; 3b: both wall weights 0), a weight-0 test, and `scripts/e003-rule-ablation.py`, which checks the twelve runs, replays the control trace, and prints the tables, criteria and verdicts fixed in the spec.

**Architecture:** No engine change: weight 0 is already a valid weight, and the rule is still evaluated. The Java task only pins that behaviour with tests. The script reuses `scripts/compare-entry-candidate.py` (rates, pairs, medians, tables) and the helpers of `scripts/e009-entry-persistence.py` (both loaded with importlib, as E009 does), and adds the E003 replay, checks, statistics and verdict order.

**Tech Stack:** Java 25, Maven (`./mvnw`), JUnit 5 + AssertJ; Python 3.12 stdlib (`unittest`).

**Spec:** `strategies/odte-spx-credit-spread/experiments/E003-rule-ablation.md` (binding: "How a weight of 0 changes entries", "Outcomes", "Day classification", "Acceptance criteria" incl. verdict order and evidence source, "Checks" incl. the frozen replay and score check, "Implementation", "Runs", "Design review").

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Leave every change uncommitted. Task 4 (official runs) waits for the user's commit.
- Build: `export JAVA_HOME="/c/Program Files/Java/jdk-25.0.4.1"`, then `./mvnw` from the repo root.
- No change to `tradeevo-core` or to strategy main code. Version 3's config (`strategies/odte-spx-credit-spread/odte-spx-credit-spread.json`) is not edited.
- 3a = config `version` 7, `points.positive-gamma` 0. 3b = config `version` 8, `points.call-short-above-wall` 0 and `points.put-short-below-wall` 0. Nothing else differs from version 3 except `trace` and `priceScenario` in the cell configs.
- Pricing cells: a = b ∈ {0.6, 0.8, 1.2} (`priceScenario` `{"entryMultiplier": a, "markMultiplier": a}`), `trace` false; identity configs have `trace` true and no `priceScenario`. The version 3 cells reuse `experiments/E005/v3-a{0.6,0.8,1.2}.json`.
- Periods: development 2026-04-01..2026-08-31, reference 2026-09-01..2026-11-24 (`cmp.PERIODS`). Expected valid days: 95 development, 51 reference.
- Near-strike = `distanceAt60mEm` ≤ 0.5 among observed trades. Rates compared as exact fractions (`cmp.compare_fractions`); missing values never count as safe.
- Version 3 development references: near-strike 13/69, in the money at close 5/69, median initial distance 0.693 EM; reference near-strike 3/42.
- Thresholds: coverage 90 % (`cmp.MIN_COVERAGE`); at least 5 removed trades with a 60-minute distance (criterion 2 and reference agreement); at least 5 changed 60-minute pairs for criterion 3 to bind; frequency ≥ 50 % of control development trades (cross-multiplied); initial distance ±0.05 EM (`cmp.INITIAL_EM_TOLERANCE`).
- Verdict order (first applicable decides): 1 coverage → INCONCLUSIVE; 2 fewer than 5 removed observed → INCONCLUSIVE; 3 criterion 1 strictly worse, or removed near-strike rate strictly lower than identical → REJECTED; 4 criteria 1–6 not all pass → INCONCLUSIVE; 5 reference candidate near-strike strictly higher than control's → INCONCLUSIVE; 6 reference criterion 2 not strictly held (tie, reversal, < 5 removed observed, or median not lower) → INCONCLUSIVE; else PENDING_VALIDATION.
- Replay (frozen, spec "Checks"): control trace rows with `entryStart` ≤ time ≤ `entryEnd`, any decision; expected scores = stored scores minus each ablated rule's points from its own side(s) when its stored result is TRUE; eligible iff quality spx, vix, add, walls all `VALID`, the date is not in `details.dataErrors`, one side ≥ `scoreThreshold` without a tie, the selected side has a stored candidate and `price − slippage > 0`; first eligible row opens. The control strategy must have no `GATE` rules (else usage error: the replay does not model gates).
- No verdict is printed unless every check passes. Exit 0 checks pass, 1 a check failed, 2 usage/IO error.

## Review Focus

1. Both wall rules TRUE on one step must subtract 2 from each side, not 2 once → Task 2 `test_both_walls_true_subtract_two_from_each_side`.
2. The candidate may open on a row where the control was holding, closing or at its daily limit → Task 2 `test_replay_enters_on_control_hold_row`.
3. A scoring error that leaves the winning side unchanged must still fail → Task 2 `test_score_mismatch_with_same_winner_fails`.
4. Four observed removed trades with a worse near-strike rate is INCONCLUSIVE, not REJECTED → Task 3 `test_untestable_takes_precedence_over_rejection`.
5. A reference tie (0 near-strike trades in removed and identical) cannot pass → Task 3 `test_reference_tie_is_inconclusive`.

---

### Task 1: Weight-0 tests and the E003 configs

**Files:**
- Test: `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/EvaluatorEntryTest.java`, `OdteSpxCreditSpreadStrategyTest.java` (or `OdteSettingsTest.java`, wherever strategy-config validation is tested)
- Create: `strategies/odte-spx-credit-spread/experiments/E003/odte-spx-credit-spread-v7-3a.json`, `odte-spx-credit-spread-v8-3b.json`, `v7-a0.6.json`, `v7-a0.8.json`, `v7-a1.2.json`, `v8-a0.6.json`, `v8-a0.8.json`, `v8-a1.2.json`, `README.md`

**Interfaces:** Produces the eight config files Task 2's tests and Task 4's runs use.

- [ ] **Step 1: Tests.** These pin existing behaviour (characterization), so they are expected to pass on first run; if one fails, stop and report: the spec assumes no engine change.
  - `EvaluatorEntryTest.zeroWeightRuleIsEvaluatedButEarnsNothing`: rules `c` (SCORE_CALL, TRUE), `p` (SCORE_PUT, TRUE) and an extra `g` (SCORE_BOTH, TRUE) with points `{'c':5,'p':2,'g':0}` → `decision` OPEN, `callScore` 5, `putScore` 2, `ruleResults` contains `g` → `TRUE`.
  - Same class, `zeroWeightCanDropAStepBelowThreshold`: points `{'c':4,'p':2,'g':0}` → `BELOW_THRESHOLD`; with `{'c':4,'p':2,'g':1}` → OPEN with `callScore` 5 (the weight is what moves the step).
  - Strategy validation: the 3a and 3b identity configs (read from the files below) validate without errors.
- [ ] **Step 2: Configs.** Each is a copy of version 3's config with only these changes: identity files `version` 7 / 8 and the zeroed weight(s); cell files additionally `trace` false and `priceScenario` a = b. Field order and formatting as in `experiments/E009/` files.
- [ ] **Step 3: README.md** in the style of `experiments/E009/README.md`: table of files (control = v3 config; v3 cells = `../E005/v3-a*.json`), the twelve run commands, and the script command `python scripts/e003-rule-ablation.py --control V3.json --candidate V7.json --candidate V8.json --cell ...` (nine cells).
- [ ] **Step 4: Verify.** `./mvnw -q -pl tradeevo-app -am test` → BUILD SUCCESS. A one-off Python check that each config's JSON equals version 3's after removing `version`, `trace`, `priceScenario` and restoring the zeroed weights. Leave uncommitted.

### Task 2: Script part 1 — replay and checks

**Files:**
- Create: `scripts/e003-rule-ablation.py`, `scripts/test_e003_rule_ablation.py` (fixtures in the style of `scripts/test_e009_entry_persistence.py`: small synthetic runs with `details.trades`, `days`, `trace`, `dataErrors`, `manifest`, `strategy`)

**Interfaces:**
- Consumes: `cmp` = `compare-entry-candidate.py`, `e9` = `e009-entry-persistence.py` (importlib; reuse `trades_of`, `days_of`, `settings_of`, `trade_key`, `minutes_between`, `date_in`, `valid_dates`, `opened_dates`, `label_text`). Neither script changes.
- Produces (Task 3 uses these exact names):
  - `LABELS = ["control", "3a", "3b"]`, `EXPECTED_VERSIONS = {"control": 3, "3a": 7, "3b": 8}`, `ABLATED = {"3a": ("positive-gamma",), "3b": ("call-short-above-wall", "put-short-below-wall")}`
  - `label_of(run, control) -> str`: "control" if `points` equal the control's; "3a"/"3b" if exactly that label's `ABLATED` weights are 0 and all others equal; else `"other"`.
  - `rule_sides(strategy) -> dict[str, str]`: rule name → `"call"`, `"put"` or `"both"` from SCORE_CALL / SCORE_PUT / SCORE_BOTH.
  - `expected_scores(row, points, ablated, sides) -> tuple[int, int]`: stored `callScore`, `putScore` minus `points[name]` per ablated rule TRUE in `row["ruleResults"]`, on its own side(s).
  - `scores_consistent(row, points, sides) -> bool`: stored scores equal the sum of weights of TRUE rules per side.
  - `replay_entries(control, ablated) -> dict[str, tuple | None]`: date → `(entryTime, side, shortStrike, longStrike)` or None, by the frozen procedure (Global Constraints). `side` is `"CALL"`/`"PUT"`; strikes from `row["candidates"][side.lower()]`.
  - `score_mismatches(control, candidate, ablated) -> list[str]`: `"date time"` for every timestamp in both traces where the candidate's stored scores differ from `expected_scores`.
  - `checks(control, candidates, cells) -> tuple[list[tuple[str, bool, str]], dict]`: all checks of spec "Checks", returns the check list and the `(label, scenario) → run` index.

- [ ] **Step 1: Failing tests:**
  - `test_replay_reproduces_control`: replay with no ablation equals the control's trades on every day (including no-trade days → None).
  - `test_gamma_subtracts_one_from_both_sides`; `test_both_walls_true_subtract_two_from_each_side` (call 7 / put 7 with both walls TRUE → 5 / 5 → tie, no entry; with only the call wall TRUE → 5 / 7 → PUT).
  - `test_replay_enters_on_control_hold_row`: control opened at 10:00 (removed under ablation); candidate's first eligible row is a control `HOLD` row at 10:30 → entry at 10:30. Same for a `MAX_ENTRIES_REACHED` row.
  - `test_replay_skips_invalid_rows`: walls `MISSING`; a date in `dataErrors`; price − slippage ≤ 0 on the selected side; tie; below threshold.
  - `test_replay_mismatch_fails_check`; `test_score_mismatch_with_same_winner_fails` (candidate stored call score 6 where 5 is expected, still CALL and same entry → check FAIL).
  - `test_stored_scores_must_match_weights` (control row whose stored score ≠ weights × results → check FAIL).
  - `test_3a_added_or_earlier_trade_fails`; `test_3b_added_and_earlier_trade_allowed`.
  - `test_3a_trade_without_gamma_must_be_identical`; `test_3b_trade_without_walls_kept_same_or_earlier` (uses the control trade's `ruleResults`).
  - `test_ablated_rules_still_evaluated` (missing from a candidate trace row's `ruleResults` → FAIL).
  - `test_config_differs_only_in_allowed_keys` (another weight changed → FAIL; wrong version → FAIL); `test_full_matrix_required`; `test_pricing_run_must_match_identity`; `test_same_valid_dates_required`; `test_gate_rule_is_usage_error`.
- [ ] **Step 2:** Run `python -m unittest scripts/test_e003_rule_ablation.py` → failures (module missing).
- [ ] **Step 3:** Implement the interfaces above. Shared checks copied in meaning from E009's `analyse` (same commit, clean, same data and pricing hash, matrix, valid dates and full period, day summaries agree with trades, netPnl present, one trade per date, pricing runs match identity) plus the E003 checks.
- [ ] **Step 4:** Run the script tests → PASS; also `python -m unittest scripts/test_e009_entry_persistence.py scripts/test_compare_entry_candidate.py` → PASS (unchanged). Delete `scripts/__pycache__`. Leave uncommitted.

### Task 3: Script part 2 — statistics, criteria, verdicts, report, CLI

**Files:** Modify `scripts/e003-rule-ablation.py`, `scripts/test_e003_rule_ablation.py`.

**Interfaces:**
- Consumes: Task 2's names.
- Produces:
  - `period_stats(control, candidate, period) -> dict` with keys `classes` (`identical`, `changed`, `removed`, `added`, `none`), `groups` (`removed`, `identical`, each `n`, `near`, `itm`, `med60`, `observed60`), `changedPairs` (cmp.pair_stats for 30/60/120/close plus itm), `changedSides`, `delays`, `replacement` (`candNear`, `v3Near`, `addedNear`, `diff` = candNear + addedNear − v3Near), `near`, `itm`, `init`, `coverage`, `criteria` (1–6, each `pass`, `detail`), `removedDirection` (+1 riskier, −1 safer, 0 tie, None untestable).
  - `verdict_for(dev, ref) -> tuple[str, str]`: (verdict, the step that decided it, as text).
  - `evidence_source(dev) -> str`: `"removed"`, `"replacement"`, `"both"` or `"neither"`. Removed is adverse when `removedDirection == -1`; replacement is adverse when `replacement.diff > 0` or changed 60-minute pairs worse > better.
  - `render(report) -> str`, `main(argv) -> int` (CLI as E009's: `--control`, `--candidate` ×2, `--cell` ×9, `--expect-dev-days` 95, `--expect-ref-days` 51).
- Criteria as spec: 1 candidate near rate strictly lower than control's; 2 removed near rate strictly higher than identical's and removed median 60-minute EM lower, ≥ 5 removed observed; 3 changed 60-minute pairs worse ≤ better (binds only with ≥ 5 pairs, else pass and "reported only"); 4 ITM at close not higher; 5 ≥ 50 % of control trades; 6 median initial distance within ±0.05 EM.

- [ ] **Step 1: Failing tests:**
  - `test_day_classes` (identical, changed by time, changed by side at the same time, removed, added, none).
  - `test_each_criterion` (pass and fail case each; exact fractions; criterion 3 with 4 pairs passes as reported only).
  - `test_coverage_first` (89 % coverage with otherwise REJECTED data → INCONCLUSIVE).
  - `test_untestable_takes_precedence_over_rejection` (4 observed removed + worse candidate near rate → INCONCLUSIVE).
  - `test_rejected_when_near_rate_worse`; `test_rejected_when_removed_safer`.
  - `test_pending_when_all_hold_and_reference_agrees`.
  - `test_reference_near_higher_downgrades`; `test_reference_tie_is_inconclusive`; `test_reference_reversal_is_inconclusive`; `test_reference_too_few_removed_is_inconclusive`; `test_reference_median_not_lower_is_inconclusive`.
  - `test_evidence_source_replacement_only` (removed riskier, replacement diff > 0, REJECTED → "replacement"); `test_evidence_source_both`, `..._removed`, `..._neither`.
  - `test_no_verdict_when_a_check_fails`; `test_cli_exit_codes` (0, 1, 2); `test_render_sections` (checks table, per-candidate day classes, removed-vs-identical table, changed pairs table, replacement split, a rule-binding list (each removed or changed trade: control entry time, side, call/put scores and whether each ablated rule was TRUE at the control's entry step), direction and strikes (call/put counts, side changes, median initial distance in EM and points, median short delta), frequency incl. near-strike per valid day and entries by time, fixed-horizon table, full horizon, P&L under four cells, criteria per period, verdict with deciding step and evidence source).
- [ ] **Step 2:** Run → failures.
- [ ] **Step 3:** Implement. Report layout follows E009's `render` (reuse `cmp.table`, `cmp.fmt`, `cmp.frac`); the reference criteria table is labelled informational, with reference steps 5 and 6 printed as yes/no lines.
- [ ] **Step 4:** Run all script tests (E003, E009, compare-entry-candidate, E004, compare-diagnostic) → PASS. Delete `scripts/__pycache__`. Leave uncommitted.

### Task 4: Official runs and A009 (needs the user's commit)

- [ ] Ask the user to commit Tasks 1–3. With `git status --porcelain` empty before and after the build: build; run the twelve runs into `backtest-results` (each once); compare the v3 identity run with `20261201-032900-a25a579d` (`scripts/compare-diagnostic-runs.py` PASS); run `scripts/e003-rule-ablation.py` with `PYTHONIOENCODING=utf-8`; save as `experiments/E003/result-<commit>.md` (header listing run IDs, output unedited below the line); fill in E003 "Result"; write `analyses/A009-e003-rule-ablation.md`; add rows to the research index and the run README. Leave uncommitted and submit for review.
