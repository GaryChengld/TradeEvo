# E007 VIX Confirmation Ablation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the E007 configs (version 9: both VIX confirmation weights 0) and `scripts/e007-vix-ablation.py`, which checks the eight runs, replays the control trace, separates the filter (blocked vs passing) from the replacements with three arms (version 3, filter-only, candidate), and prints the tables, criteria 1–7 and the verdict fixed in the spec.

**Architecture:** No engine change. The E007 script imports `scripts/e003-rule-ablation.py` (importlib, as E003 imports E009) and reuses its replay, score check, day classes, statistics helpers and report helpers. One small refactor in the E003 script extracts the per-row eligibility rule so both scripts share it; E003's behaviour and output must stay byte-identical.

**Tech Stack:** Python 3.12 stdlib (`unittest`); configs JSON. Java untouched.

**Spec:** `strategies/odte-spx-credit-spread/experiments/E007-vix-confirmation-ablation.md` (binding: "How a weight of 0 changes entries", "Outcomes", "Day classification, filter and replacement" incl. the three arms and decomposition, "Acceptance criteria" incl. criterion 7 bounds, verdict order and evidence source, "Checks", "Implementation", "Runs", "Design review").

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Leave every change uncommitted. Task 4 waits for the user's commit.
- No change to Java main code (one test-only addition in Task 1), `tradeevo-core`, the version 3 config, or the E003/E009/compare scripts' behaviour. The only allowed edit outside new files is Task 2's eligibility extraction in `scripts/e003-rule-ablation.py`.
- Candidate: config `version` 9, `points.call-vix-rising` 0 and `points.put-vix-falling` 0; nothing else differs from version 3 except `trace` and `priceScenario` in cells. Label in the script: `"vix"`. `ABLATED_VIX = ("call-vix-rising", "put-vix-falling")`.
- Cells a = b ∈ {0.6, 0.8, 1.2}, `trace` false; identity config `trace` true, no `priceScenario`; version 3 cells reuse `experiments/E005/v3-a*.json`. Run matrix: 8 runs, each (label, scenario) exactly once.
- Periods, valid-day counts (95 / 51), near-strike (≤ 0.5 EM at 60 minutes), exact fractions, 90 % coverage, ±0.05 EM, ≥ 50 % frequency: as in E003.
- Version 3 development references: near-strike 13/69 per trade, 13 per 95 valid days, in the money at close 5/69, median initial distance 0.693 EM; reference near-strike 3/42.
- **Blocked:** a version 3 trade whose entry row in the control trace (same date and entry time) is not eligible on the same side under the candidate weights (shared eligibility rule). **Passing:** otherwise. Minimum 5 blocked trades with a 60-minute distance for criterion 2 and verdict steps 2 and 6.
- **Arms:** B = version 3 trades; F (filter-only) = the passing version 3 trades; C = candidate trades. Event counts (near-strike, in the money at close) decompose exactly: C − B = (F − B) + (C − F).
- **Criterion 7 bounds:** per arm, lower = observed near-strike / valid days, upper = (observed near-strike + trades without a 60-minute reading) / valid days. Pass if candidate upper ≤ version 3 lower; fail if candidate lower > version 3 upper; else indeterminate (not a pass). Exact fractions.
- **Verdict order:** 1 coverage → 2 fewer than 5 blocked observed → 3 REJECTED if criterion 1 strictly worse or blocked near-strike rate strictly lower than passing → 4 criteria 1–7 not all pass → 5 reference candidate near-strike strictly higher than control's → 6 reference criterion 2 not strictly held (tie, reversal, < 5 blocked observed, median not lower) → else PENDING_VALIDATION.
- **Evidence source:** filter adverse = blocked strictly safer than passing; replacement adverse = changed 60-minute pairs (candidate vs version 3 trade of the same day) worse in EM more often than better, label suffix "(fewer than 5 pairs)" below 5 pairs. Replacement exposure (C − F) and added trades are reported but never make replacements adverse.
- **Winning-side invariant (check):** every version 3 trade whose entry step did not have the winning side's VIX rule TRUE (`call-vix-rising` for CALL, `put-vix-falling` for PUT, from the trade's `ruleResults`) is kept: same `trade_key`, or a candidate entry earlier that day. Per pricing cell.
- No verdict unless every check passes. Exit 0 / 1 / 2 as in E003.

## Review Focus

1. A tie broken by the ablation must produce an earlier entry or an added trade, and both must be allowed and reported → Task 3 `test_tie_broken_gives_earlier_entry`, `test_added_trade_reported`.
2. The decomposition must add up exactly, including a passing trade pre-empted by an earlier candidate entry → Task 3 `test_decomposition_with_preempted_passing_trade`.
3. Criterion 7 indeterminate when the bounds straddle → Task 3 `test_criterion7_indeterminate_blocks_pass`.
4. A replacement that is near-strike on a day whose blocked trade was also near-strike is not "replacement adverse" → Task 3 `test_exposure_alone_not_adverse`.
5. The E003 refactor must not change E003's output → Task 2 byte-identical check on the archived E003 runs.

---

### Task 1: E007 configs and README

**Files:** Create `strategies/odte-spx-credit-spread/experiments/E007/odte-spx-credit-spread-v9.json`, `v9-a0.6.json`, `v9-a0.8.json`, `v9-a1.2.json`, `README.md`.

- [ ] Each config is a copy of version 3's config (`strategies/odte-spx-credit-spread/odte-spx-credit-spread.json`) with only: `version` 9, the two zeroed weights; cells also `trace` false and `priceScenario` a = b. Same formatting as `experiments/E003/` files.
- [ ] README in the style of `experiments/E003/README.md`: file table; the eight run commands; the archive comparison command (`scripts/compare-diagnostic-runs.py` against `20261201-032900-a25a579d`); the full script command `python scripts/e007-vix-ablation.py --control V3.json --candidate V9.json --cell V3-A0.6.json --cell V3-A0.8.json --cell V3-A1.2.json --cell V9-A0.6.json --cell V9-A0.8.json --cell V9-A1.2.json`.
- [ ] Verify with a one-off Python check that every config equals version 3 after removing `version`, `trace`, `priceScenario` and restoring the two weights to 1. Extend `ExampleConfigTest` (the pattern of `e003AblationConfigsAreValid`) with a test that the v9 identity config validates without errors — the only Java edit, test-only. Run `./mvnw -q -pl tradeevo-app -am test` (JAVA_HOME as in E003). Leave uncommitted.

### Task 2: Shared eligibility, E007 checks and the filter view

**Files:** Modify `scripts/e003-rule-ablation.py` (extract only); create `scripts/e007-vix-ablation.py`, `scripts/test_e007_vix_ablation.py`.

**Interfaces:**
- E003 refactor produces `eligible_entry(row, points, ablated, sides, threshold, slippage) -> tuple | None` returning `(time, side, shortStrike, longStrike)` for an eligible row (quality, scores, threshold, tie, side, candidate price) or None; `replay_entries` uses it. Data-error days stay handled in `replay_entries`. No other change to E003.
- E007 produces: `LABELS = ["control", "vix"]`, `EXPECTED_VERSIONS = {"control": 3, "vix": 9}`, `ABLATED_VIX`; `label_of(run, control) -> str`; `blocked_trades(control, ablated, period=None) -> tuple[list, list]` (blocked, passing version 3 trades, by the spec rule; a trade whose entry row is missing from the trace counts as blocked and is listed in a check failure); `checks(control, candidates, cells, expect_dev_days=None, expect_ref_days=None) -> (list, index)` with every check of the spec (shared ones as E003's, the 8-run matrix, config, versions, replay, score check, rules still evaluated, winning-side invariant, pricing runs vs identity).

- [ ] **Tests first** (`test_e007_vix_ablation.py`, fixtures modelled on `test_e003_rule_ablation.py`): `test_eligible_entry_matches_e003_replay` (E003 tests unchanged and passing); `test_replay_vix_subtracts_one_on_own_side`; `test_tie_broken_by_ablation_opens_put` (call 5 with call VIX, put 5 → put eligible); `test_blocked_and_passing`; `test_missing_entry_row_counts_blocked_and_fails_check`; `test_winning_side_invariant` (pass when kept or pre-empted earlier; fail when the trade moves later); `test_config_and_version_checks`; `test_full_matrix_required`; `test_score_mismatch_fails`; `test_pricing_run_must_match_identity`.
- [ ] Run → failures; implement; run E003, E007 and E009 script tests → PASS.
- [ ] **Byte-identical E003 output:** run `scripts/e003-rule-ablation.py` on the twelve E003 runs listed in `strategies/odte-spx-credit-spread/experiments/E003/result-ab01492.md` (in `C:/Workspaces/sharedData/ODTE-SPX/backtest-results`) with `PYTHONIOENCODING=utf-8`; the output must equal the part of that result file below the `---` line (minus its first line, the title, which the result file replaced). Report the comparison. Delete `scripts/__pycache__`. Leave uncommitted.

### Task 3: E007 statistics, criteria, verdict, report and CLI

**Files:** Modify `scripts/e007-vix-ablation.py`, `scripts/test_e007_vix_ablation.py`.

**Interfaces:**
- `period_stats(control, candidate, period) -> dict`: day classes (identical; changed with `later`, `earlier`, `otherSide` counts and shifts; removed; added; none); `groups` (blocked, passing, removed, identical, added: n, near, itm, med60, observed60); `arms` (B, F, C: trades, near, itm, missing60, valid days, per-day lower/upper bounds); `decomposition` (near and itm: `CminusB`, `FminusB`, `CminusF`, asserted equal); `changedPairs` (cmp.pair_stats at 30/60/120/close plus itm); `criteria` 1–7 (`pass`, `wrong`, `indeterminate` for 7, `detail`); `filterDirection` (+1 blocked riskier, −1 safer, 0 tie, None untestable); `vixStats` (TRUE rates on valid window steps per rule; version 3 trades with own-side VIX rule TRUE vs not: n, near, itm, med60).
- `verdict_for(dev, ref) -> (verdict, deciding-step text)`; `evidence_source(dev) -> "filter" | "replacement" | "both" | "neither"` plus its detail text; `render(report)`; `main(argv)` (CLI: `--control`, `--candidate` once, `--cell` ×6, `--expect-dev-days` 95, `--expect-ref-days` 51; render inside the try).

- [ ] **Tests first:** `test_day_classes_with_earlier_and_other_side`; `test_tie_broken_gives_earlier_entry`; `test_added_trade_reported`; `test_decomposition_with_preempted_passing_trade`; `test_filter_only_arm_and_bounds`; `test_criterion7_pass_fail_indeterminate` and `test_criterion7_indeterminate_blocks_pass`; `test_each_criterion` (1–6, exact fractions); the verdict-order fixtures adapted from E003 (`test_coverage_first`, `test_untestable_takes_precedence_over_rejection` with 4 blocked observed, `test_rejected_when_near_rate_worse`, `test_rejected_when_blocked_safer`, `test_pending_when_all_hold_and_reference_agrees`, reference near higher / tie / reversal / too few / median not lower → INCONCLUSIVE); `test_exposure_alone_not_adverse`; `test_evidence_source_labels` (filter, replacement, both, neither, the fewer-than-5-pairs suffix); `test_vix_stats`; `test_no_verdict_when_a_check_fails`; `test_cli_exit_codes`; `test_render_sections` (checks, day classes, filter view with filter-only arm and bounds, three-arm decomposition, replacement quality pairs and exposure, added trades, rule binding table, direction and strikes, frequency and entries by time, fixed horizons, full horizon incl. MFE, descriptive VIX statistics, P&L with expectancy per valid day under four cells, criteria per period with the reference informational, verdict with deciding step and evidence source; PENDING wording as in the spec's "Reading the verdicts").
- [ ] Run → failures; implement (reuse E003 helpers for pairs, groups, tables, P&L rows); run all script tests (E007, E003, E009, compare-entry-candidate, E004, compare-diagnostic) → PASS; delete `scripts/__pycache__`. Leave uncommitted.

### Task 4: Official runs and A010 (needs the user's commit)

- [ ] Ask the user to commit Tasks 1–3. With `git status --porcelain` empty before and after the build: build; run the eight runs; compare the v3 identity run with `20261201-032900-a25a579d` (PASS); run the E007 script with `PYTHONIOENCODING=utf-8`; save `experiments/E007/result-<commit>.md`; fill in E007 "Result"; write `analyses/A010-e007-vix-ablation.md`; add index and run README rows. Leave uncommitted and submit for review.
