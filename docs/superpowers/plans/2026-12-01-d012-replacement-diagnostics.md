# D012 Replacement Diagnostics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `scripts/d012-replacement-diagnostics.py` (with tests) that reads the seven existing runs and the raw SPX candles, verifies an exact Python port of the engine's price-path measures, and prints the D012 tables (three arms, timing, direction, strikes, counterfactuals, sample independence) with each contrast classified by the fixed rules.

**Architecture:** One standalone script; loads `compare-entry-candidate.py` (cmp) with importlib for table/format/median helpers. Part 1 = data loading, the horizon port and parity; part 2 = pairs, deduplication, counterfactual cells, three arms, overlap; part 3 = contrast classification, descriptive direction tables, report, CLI. No Java change, no backtest.

**Tech Stack:** Python 3.12 stdlib (`unittest`, `fractions`).

**Spec:** `strategies/odte-spx-credit-spread/diagnostics/D012-replacement-entries.md` (binding: Data, Units, Outcome measures incl. the decomposition, Analyses A–F, the parity rule, "What counts as a finding", Plan review).

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Task 4 waits for the user's commit.
- No Java, config, or other-script change. Read-only use of run files and raw data.
- **Blindness is not an issue here** (all runs already analysed), but unit tests use synthetic fixtures only; real data only in one-off checks and Task 4.
- Inputs (in `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/`): control `20261201-032900-a25a579d.json`; candidates E005 `20261201-151431-8349f5d7`, E009 9a `20261201-171044-0d40a6d8`, 9b `20261201-171056-15d55131`, E003a `20261201-200503-8086435a`, E003b `20261201-200516-1c0b8e5b`, E007 `20261201-210300-a5e1d4ec`. Raw candles: `C:/Workspaces/sharedData/ODTE-SPX/rawdata/<yyyy-MM-dd>.json` (format as parsed by `tradeevo-app/.../odtespx/DayData.java`).
- CLI: `python scripts/d012-replacement-diagnostics.py --control C.json --candidate LABEL=FILE (×6) --raw-dir DIR`. Labels and families: `E005`, `E009-9a`, `E009-9b` (family `E009`), `E003a`, `E003b`, `E007`. Exit 0 = parity and consistency checks pass, 1 = a check failed (no tables), 2 = usage/IO error.
- Periods: development 2026-04-01..08-31, reference 09-01..11-24 (cmp.PERIODS).
- **Port of the engine's measures** (`Horizon.java`, `BacktestReplay.trade`): EM = spx × vix / 100 × √(max(1, minutes from entry to 16:00) / (252 × 390)) with entry spx and vix from the trace facts; fixed horizons h ∈ {30, 60, 120}: target = entry + h minutes, null if target > exitBy (15:45); reference candle = latest valid bar with label in (entry, target − 5] and ≥ target − 10 (`CANDLE_DELAY` 5); distance = short − close (call) or close − short (put), divided by EM; close distance from the last valid bar if its label is within [16:00 − 5, 16:00]; `validBar` as `DiagnosticFacts.validBar`; near-strike = distance at 60 ≤ 0.5 EM; in the money at close = not `otm`, where the engine sets `otm` = closeDist > 0 (null when there is no close bar). Read the Java to confirm every detail before coding.
- **Parity rule:** for every actual trade in all seven runs, the port's EM, distances at 30/60/120 (EM) and close distance (EM and points) equal the run's fields within 1e-9, and null exactly where the run has null. Strike check: each candidate trade's (shortStrike, longStrike) equals the control trace row's candidate for its side at its entry time. Any failure → exit 1, no tables.
- **Units:** per experiment, each control trade is identical / replaced / removed; candidate-only days are added. No candidate entry earlier than the control's (check; failure → reported and excluded). Pair = (control trade, candidate trade) on a replaced day; same- or opposite-direction.
- **Counterfactual cells:** OO actual control trade; RR actual candidate trade; RO = control trace candidate for the **original** direction at the replacement time; OR = control trace candidate for the **replacement** direction at the original time. Same-direction pairs: OR = OO and RO = RR exactly (check).
- **Dedup:** within a date, collapse pairs with the same control trade and the same replacement (time, side, strikes) into one distinct replacement with its experiment labels; date value = median over distinct replacements. Mixed-direction dates contribute to each direction subgroup with their own replacements; counted.
- **Contrast classification:** exactly the spec's rules 1–5 (≥ 10 complete non-tied development dates; better/worse differ by ≥ 1/3 of non-tied with median sign agreeing; points and EM agree; reference better/worse and median sign in points agree, < 5 non-tied reference dates → development only; leave-one-family-out keeps the direction) → supported / inconclusive / not supported / insufficient, in each contrast's claimed direction (negative distance difference; C: negative initial-distance difference, positive adverse-move difference). "Better" for a distance difference = positive.

## Review Focus

1. Parity including nulls (a late entry whose 120-minute target passes 15:45) → Task 1 `test_parity_null_horizon`.
2. OR/RO take the cell's named direction; same-direction pairs give zero direction effects → Task 2 `test_same_direction_cells_coincide`.
3. Dedup: an identical replacement in 9a and 9b counts once within a date → Task 2 `test_identical_replacements_collapse`.
4. Ties and incomplete pairs do not count toward the minimum of 10 → Task 3 `test_minimum_counts_non_tied_only`.
5. Leave-one-family-out treats 9a and 9b as one family → Task 3 `test_leave_one_family_out`.

---

### Task 1: Loading, the horizon port and parity

**Files:** Create `scripts/d012-replacement-diagnostics.py`, `scripts/test_d012_replacement_diagnostics.py`.

**Produces:** `load_candles(raw_dir, date) -> list[tuple[str, float, float, float]]` (label "HH:MM", high, low, close; all bars, validity applied by the measure functions); `entry_em(spx, vix, time) -> float`; `measures(candles, time, side, short, spx, vix) -> dict` with keys `emPts`, `initialPts`, `d30`, `d60`, `d120`, `close` (EM; None where the engine gives null), `d30Pts`, `d60Pts`, `d120Pts`, `closePts`, `near60` (bool or None), `itmClose` (bool or None), `move60Pts` (adverse SPX move to the 60-minute candle, so `d60Pts = initialPts − move60Pts`); `parity_problems(run, raw_dir) -> list[str]`; `strike_problems(control, candidate) -> list[str]`.

- [ ] Tests first (synthetic candles): `test_em_formula`; `test_fixed_horizon_reference_candle` (latest valid bar in the window, invalid bars skipped); `test_parity_null_horizon` (entry 14:50: 60 and 120 null because the target passes 15:45; entry 13:50: 120 null, 60 present); `test_close_distance_window`; `test_decomposition_identity` (d60Pts = initialPts − move60Pts); `test_parity_detects_mismatch_and_null_mismatch`; `test_strike_problems`.
- [ ] Implement after reading `Horizon.java`, `BacktestReplay.trade`, `DiagnosticFacts.validBar`, `MarketView.CANDLE_DELAY_MINUTES`, and how `DayData` parses candles (field names, time labels).
- [ ] One-off real-data check (not a unit test): `parity_problems` empty for all seven runs, `strike_problems` empty for the six candidates; report trade counts checked. Delete `scripts/__pycache__`. Leave uncommitted.

### Task 2: Pairs, deduplication, counterfactuals, three arms, overlap

**Files:** Modify both files.

**Produces:** `classify(control, candidate) -> dict` (identical / replaced / removed / added by date, earlier-entry problems); `pairs(control, candidate, label, raw_dir) -> list[dict]` each with date, label, family, period, direction (`same`/`opposite`), delay minutes, the four cells' `measures` (OO, RO, RR, OR) and both trace rows' facts and scores (control at original time, control and candidate at replacement time); `distinct_by_date(pairs) -> dict[date, list[dict]]` (collapsed, with `labels`); `three_arms(control, candidate, period) -> dict` (B, F, C near/itm counts, decomposition, exposure C − F, quality pairs vs B); `overlap(classes_by_label) -> table`.

- [ ] Tests first: `test_classes`; `test_same_direction_cells_coincide`; `test_opposite_direction_cells_use_named_direction`; `test_identical_replacements_collapse`; `test_mixed_direction_date_in_both_subgroups`; `test_three_arms_decomposition`; `test_overlap_matrix`; `test_earlier_entry_reported_and_excluded`.
- [ ] Implement; one-off real-data counts (pairs per experiment and period, distinct replacements and unique dates in development; the reviewer's figures were 217 pair records, 148 distinct replacements, 68 dates, 23 mixed dates — report agreement or the difference). Delete `scripts/__pycache__`. Leave uncommitted.

### Task 3: Contrasts, classification, descriptive tables, report, CLI

**Files:** Modify both files.

**Produces:** `contrast(values_by_date) -> dict` (n complete, non-tied, better, worse, tie, median, per period, points and EM); `classify_contrast(dev_pts, dev_em, ref_pts, leave_one_out, claimed_sign) -> (label, reason)`; `render(report) -> str`; `main(argv) -> int` (render inside try).

Contrasts (60-minute primary; 30/120/close reported): observed RR − OO for same and for opposite pairs; timing RO − OO (same-direction pairs only, and by delay band 5–15, 20–60, > 60); direction RR − RO and OR − OO (opposite pairs); C: initial-distance difference RR − OO and adverse-move difference RR − OO, points and EM. Descriptive (not classified): direction-change table per pair (control scores at original and replacement time, candidate scores at replacement time, rules that changed TRUE/FALSE between the two control rows, SPX move between the two times in points and EM, `spxVsVwapPct`, `vixChange`, `add`, `gammaRegime`, `change30mPct`, `realizedVol30m`), and whether SPX continued in the original trade's favourable direction after the replacement time.

- [ ] Tests first: `test_minimum_counts_non_tied_only`; `test_one_third_margin`; `test_points_em_disagreement_caps_inconclusive`; `test_reference_development_only_below_5`; `test_reference_disagreement`; `test_leave_one_family_out`; `test_not_supported_and_insufficient`; `test_render_sections` (inputs and parity summary, overlap matrix, per-experiment three-arm tables, per-experiment and pooled unique-date contrasts with complete-pair counts per horizon, mixed-date count, counterfactual table, decomposition table, direction-change table, classification table with reasons, "hypothetical" labels on RO/OR); `test_cli_exit_codes` (0, 1 on parity failure with no tables, 2).
- [ ] Implement; run all script test files; delete `scripts/__pycache__`. Leave uncommitted.

### Task 4: Run and A011 (needs the user's commit)

- [ ] Ask the user to commit Tasks 1–3. From the clean commit, run the script on the seven runs with `PYTHONIOENCODING=utf-8`; save `diagnostics/D012/result-<commit>.md` (header with inputs, output unedited); write `analyses/A011-d012-replacement-entries.md` (findings A–F with classifications, up to three strategy hypotheses, E008 recommendation); update the index D012 row and add the A011 row. Leave uncommitted and submit for review.
