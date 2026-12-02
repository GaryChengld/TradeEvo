# D010 Realized-Volatility Diagnostics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `scripts/d010-realized-volatility.py` and its tests. The script:
- reads version 3's official run and the raw SPX candles;
- verifies exact Python ports of the engine's full-horizon fields and of `realizedVsImplied30m`;
- prints the D010 tables (S1, S2, S3, analyses A–D);
- gives the classification from the plan's ordered decision table.

**Architecture:** One standalone script, structured like the D012 script. It loads the D012 script
(`d012-replacement-diagnostics.py`) and `e003-rule-ablation.py` with importlib, and reuses their candle loading,
fixed-horizon `measures`, `entry_em` and the frozen-replay `eligible_entry` helpers. The work is split into three
tasks:
- Task 1: ports, statistics primitives and parity;
- Task 2: samples, the association, the bootstrap and the classification;
- Task 3: the replay, the report and the CLI.

There is no Java change and no backtest.

**Tech Stack:** Python 3.12 standard library only (`unittest`, `statistics`, `random`, `math`).

**Spec:** `strategies/odte-spx-credit-spread/diagnostics/D010-realized-volatility.md`. It is binding:
Measures, Samples, Analyses A–D, "What counts as a finding", "How it is computed" and Plan review.

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Task 4 waits for the user's commit.
- No Java, config or other-script changes. Run files and raw data are read only.
- **No outcomes before the official run.**
  - Unit tests use synthetic fixtures only.
  - One-off real-data checks may print parity and coverage counts only. They must never print outcome values or
    classifications (A011/E007 lesson "Keep real-data sanity checks outcome-free").
- **Input:** control `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json`; raw
  candles `C:/Workspaces/sharedData/ODTE-SPX/rawdata/<yyyy-MM-dd>.json`.
  - Check: the run's last data date is ≤ 2026-11-24.
  - Check: no candle file after 2026-11-24 is read. A failure gives exit 1.
- **CLI:** `python scripts/d010-realized-volatility.py --control C.json --raw-dir DIR`. Exit codes:
  - 0: all checks pass;
  - 1: a check failed (no tables);
  - 2: usage or IO error.
- Periods: development 2026-04-01..08-31, reference 09-01..11-24 (`PERIODS` from the D012 script).
- Slots `("10:30", "11:00", "12:00", "13:00")`; sides `("CALL", "PUT")`.
- Constants:
  - `MIN_CELL` 10, `MIN_DEV_UNITS` 150, `MIN_DEFINED_CELLS` 6, `MIN_TERCILE_BREACHES` 15, `MIN_REF_UNITS` 60;
  - `RHO_MIN` 0.15, `BREACH_RATIO` 1.5, `MIN_TOP_BREACHES_IF_BOTTOM_ZERO` 5;
  - `BOOT` 2000, `SEED` 20261201, `NEAR_SHORT_EM` 0.25 (`Horizon`).
- **Tercile cuts:** `statistics.quantiles(values, n=3, method="inclusive")`. Bands:
  - bottom: P1 ≤ lower cut;
  - top: P1 > upper cut;
  - middle: otherwise.
  An empty value list gives an unavailable cut (`None`), and the quantile function is never called with it.
- **Spearman:** average ranks for ties, then Pearson on the ranks. It is undefined (`None`) when n < `MIN_CELL` or
  either rank vector is constant.
- **Bootstrap percentile:** over the defined draws, `statistics.quantiles(draws, n=20, method="inclusive")[0]`. The
  number of undefined draws is reported.

## Review Focus

1. **Full-horizon parity including nulls.** For a trade whose path has an invalid bar, `horizonComplete` is false,
   `horizonBreached` is null unless witnessed, and minimum distance and MAE describe the observed part.
   - Pinned by Task 1 `test_full_horizon_incomplete_path`.
2. **No time-of-day leak.** The primary R̄ is the mean of within-(slot, side) correlations. A dataset where P1 and
   the outcome are correlated only across slots gives R̄ ≈ 0.
   - Pinned by Task 2 `test_rbar_ignores_between_slot_correlation`.
3. **Ordered decision table.** An adverse development ρ gives NOT SUPPORTED, never INCONCLUSIVE.
   - Pinned by Task 2 `test_decision_order_adverse_is_not_supported`, plus one fixture per boundary.
4. **The 10:00 cut is unavailable.** A missing-P1 entry at a time with no cut passes through and is counted "not
   evaluable", without calling `statistics.quantiles` on an empty list.
   - Pinned by Task 3 `test_replay_unavailable_cut_fail_open`.
5. **The replay without a condition reproduces version 3's entries.**
   - Pinned by Task 3 `test_replay_no_condition_matches_entries`; on real data, a check in `analyse`.

---

### Task 1: Ports, statistics primitives and parity

**Files:** Create `scripts/d010-realized-volatility.py` and `scripts/test_d010_realized_volatility.py`. Load the
script in the tests with importlib, like `test_d012_replacement_diagnostics.py`.

**Interfaces:**

- Consumes:
  - from the D012 module `d12`: `load_candles(raw_dir, date)`, `valid_bar(c)`, `entry_em(spx, vix, time)`,
    `measures(candles, time, side, short, spx, vix)`, `_minute(label)`, `PERIODS`, `period_of(date)`,
    `EXIT_BY`, `CLOSE`;
  - candles are `(label "HH:MM", high, low, close)`.
- Produces:
  - `full_horizon(candles, time, side, short, spx, em_pts) -> dict`, with keys `expectedBars`, `observedBars`,
    `complete`, `breached`, `minDistPts`, `minDistEm`, `maePts`, `maeEm`, `mfePts`, `mfeEm` and `nearBars`.
    Nulls follow `Horizon.observe` exactly; read the Java before coding.
  - `rv_ratio(candles, time, vix, minutes) -> tuple[float | None, float | None]`, returning (realized vol,
    ratio). The visible candles are those with label ≤ time − 5. The last visible candle must be valid.
    Closes are taken at last − minutes … last in 5-minute steps, each bar present and valid.
    `vol = sqrt(Σ log-return²)` and `ratio = vol / (vix/100 · sqrt(minutes / (252·390)))`. Otherwise `(None, None)`.
  - `p3(candles, vix) -> float | None`, equal to `rv_ratio(candles, "10:00", vix, 25)[1]`.
  - `spearman(xs, ys) -> float | None`.
  - `tercile_cuts(values) -> tuple[float, float] | None`.
  - `band(p1, cuts) -> "bottom" | "middle" | "top" | None`.
  - `parity_problems(run, raw_dir) -> list[str]`, checking full-horizon parity for every trade.
  - `rv_parity_problems(run, raw_dir) -> list[str]`, which applies to every trace row with
    `realizedVsImplied30m`. The port with `minutes=30` must reproduce both `realizedVol30m` and
    `realizedVsImplied30m`, using the row's `facts.vix`.

- [ ] **Tests first**, on synthetic candles:
  - `test_full_horizon_complete_path`: breach, minimum distance, MAE and MFE in points and EM, and `nearBars`
    with 0.25 EM.
  - `test_full_horizon_incomplete_path`: one invalid bar gives `complete` False. `breached` is None when the
    observed bars do not touch the strike, and True when one does. The minimum is over the observed bars only.
  - `test_full_horizon_no_observed_bar`: every price field is None.
  - `test_rv_ratio_formula`: a known 7-close path gives the hand-computed vol and ratio.
  - `test_rv_ratio_missing_bar`: None.
  - `test_rv_ratio_uses_candle_delay`: the 10:35 bar is not visible at 10:35.
  - `test_p3_at_1000`: a 9:30–9:55 window with 5 returns.
  - `test_spearman_ties_and_undefined`: ties average; n < 10 gives None; a constant vector gives None; a perfectly
    monotone pair gives 1.0.
  - `test_tercile_cuts_and_band`: inclusive quantiles; P1 equal to the lower cut is "bottom"; P1 equal to the
    upper cut is "middle"; an empty list gives None.
  - `test_parity_detects_mismatch`: a mismatch and a null mismatch both appear in `parity_problems` and in
    `rv_parity_problems`.
- [ ] **Implement.** Read `Horizon.observe`, `DiagnosticFacts.spxFacts` and `MarketView` (candle cutoff) first.
- [ ] **One-off real-data check** (counts only):
  - `parity_problems` is empty for the 111 trades;
  - `rv_parity_problems` is empty for the 9,719 trace rows;
  - report the counts checked.
  Delete `scripts/__pycache__` and leave the work uncommitted.

### Task 2: Samples, association, bootstrap, classification

**Interfaces:**

- Consumes: Task 1.
- Produces:
  - `s2_units(run, raw_dir) -> (units, exclusions)`.
    - Each unit is a dict: `date`, `period`, `slot`, `side`, `p1`, `p2`, `vix`, plus `measures(...)` and
      `full_horizon(...)` for that side's candidate at the slot row, with entry spx and vix from the row facts.
    - A row is excluded and counted when it has no P1, a candidate is missing, or entry spx or vix is missing or
      not positive. Exclusions are counted by reason, slot and period.
  - `complete(unit) -> bool`, which is `unit["complete"]` (O1 and O2 count only when true).
  - `s1_units(run, raw_dir)`: the version 3 trades with port outcomes and entry facts.
  - `s3_units(run, raw_dir)`: the 10:00 rows, with P3 for both candidates.
  - `slot_cuts(units) -> dict[slot, cuts]`, from development units only, using the P1 of each (date, slot) once.
  - `cells(units, outcome) -> dict[(slot, side), float | None]`.
  - `rbar(cell_rhos) -> (mean | None, n_defined)`.
  - `bootstrap_rbar(units, outcome, dates) -> (p5 | None, n_undefined)`.
  - `breach_rates(units, cuts) -> dict[band, (breaches, n)]`, over complete units, pooled over slots and sides.
  - `vix_halves(units) -> (low_units, high_units)`. The split is per slot, at the development median VIX of that
    slot; the low half is VIX ≤ median.
  - `classify(dev, ref) -> (result, reason)`, where `dev` and `ref` are dicts of the computed statistics.
  - Outcome accessors:
    - `O2 = lambda u: -u["minDistEm"]`;
    - `O2_PTS = lambda u: -u["minDistPts"]`;
    - descriptive: `maeEm`, and `-d30`, `-d60`, `-d120`, `-close` from `measures`.

- [ ] **Tests first:**
  - `test_s2_units_and_exclusions`: a synthetic run with 2 dates gives 8 units per date, and one row without P1
    is excluded with reason "no P1".
  - `test_rbar_ignores_between_slot_correlation`: within each slot P1 and the outcome are independent. Across
    slots, the slot means move together. Then |R̄| < 0.05, while a pooled Spearman would be > 0.5.
  - `test_bootstrap_resamples_dates`: a fixed seed gives a reproducible p5. A date's units are drawn together:
    with one date carrying all the signal, draws without that date differ.
  - `test_breach_rates_complete_only`: incomplete units are left out of the rates.
  - `test_decision_order_adverse_is_not_supported`: the development R̄ is −0.05 with enough data, giving NOT
    SUPPORTED.
  - `test_insufficient_*` (one test each): fewer than 150 units; fewer than 6 defined cells; an empty development
    tercile; fewer than 15 top-plus-bottom breaches.
  - `test_breach_ratio_bottom_zero`: a bottom of 0 with a top of 4 gives S2 failed (INCONCLUSIVE). A bottom of 0
    with a top of 5 gives S2 met.
  - `test_reference_undefined_rbar_fails_s5`.
  - `test_reference_empty_tercile_fails_s5`.
  - `test_development_only_below_60_reference_units`.
  - `test_supported_all_criteria`.
  - `test_s3_vix_half_and_points_failures`: each failure gives INCONCLUSIVE.
- [ ] **Implement.** `classify` follows the spec's table in order: INSUFFICIENT → NOT SUPPORTED → SUPPORTED (S1–S5)
  → INCONCLUSIVE (development only) → INCONCLUSIVE. The reason names the first failing condition.
- [ ] **One-off real-data check** (counts only): units per slot, side and period; exclusions by reason; complete
  units per period. Do not print any outcome, ρ, rate or classification. Delete `scripts/__pycache__`.

### Task 3: Replay (analysis D), report, CLI

**Interfaces:**

- Consumes: Tasks 1–2. From the E003 module: `eligible_entry(row, points, ablated, sides, threshold, slippage)`,
  `points_of`, `rule_sides`, `settings_of`, `window_rows`, `entries_of` and `require_replayable`, plus the run's
  `dataErrors` handling as in `replay_entries`.
- Produces:
  - `cut_table(run) -> dict[time, cuts | None]`. It covers every 5-minute window time, from development rows with
    P1 and both candidates. Fewer than 30 rows marks the time "thin"; no rows gives None.
  - `replay(run, raw_dir, cut_table, condition=True) -> dict[date, record]`, where `record` holds:
    - `original` (version 3's first eligible entry) and its `status` ("blocked", "passing" or "not evaluable");
    - for a blocked original: a `replacement` (the first later eligible row that the condition does not block,
      with fail-open flagged) or "removed";
    - port outcomes for every spread.
    - With `condition=False` nothing is blocked.
  - `render(report) -> str`.
  - `analyse(run, raw_dir) -> report`.
  - `main(argv) -> int`, with `render` called inside a try.

- [ ] **Tests first:**
  - `test_replay_no_condition_matches_entries`.
  - `test_replay_blocked_then_replacement`: P1 above the cut at the original row, below it two rows later.
  - `test_replay_fail_open_replacement_flagged`.
  - `test_replay_removed_day`.
  - `test_replay_unavailable_cut_fail_open`: at 10:00 with no cut, a row with missing P1 passes and is counted as
    "not evaluable".
  - `test_render_sections`. The output contains:
    - inputs and checks;
    - predictor coverage and exclusions by slot, side, period and tercile;
    - S1 (described);
    - per-cell ρ for O2 in EM and in points, MAE and the fixed horizons, per period;
    - R̄ with the bootstrap p5;
    - tercile breach, near-60 and median minimum-distance tables, per period;
    - VIX halves, VIX as a predictor, and ρ(P1, VIX) per slot;
    - S3 (P3, described);
    - per-month counts;
    - the replay filter view and replacement view per period, with counts (not evaluable, fail-open, removed);
    - the classification row with its reason;
    - every hypothetical spread labelled "hypothetical".
  - `test_cli_exit_codes`: 0; 1 on a parity failure with no tables; 1 when a candle file after 2026-11-24 would be
    needed; 2 on a usage error.
- [ ] **Implement.** The real-data check in `analyse` fails if `replay(condition=False)` differs from the run's
  entries. Run all script test files (`python -m unittest discover -s scripts -p "test_*.py"`), delete
  `scripts/__pycache__` and leave the work uncommitted.

### Task 4: Run and A012 (needs the user's commit)

- [ ] Ask the user to commit Tasks 1–3.
- [ ] From the clean commit, run the script with `PYTHONIOENCODING=utf-8` and save
  `diagnostics/D010/result-<commit>.md` (a header with the inputs, then the output unedited).
- [ ] Write `analyses/A012-d010-realized-volatility.md`: the classification and descriptive findings, plus at most
  one frozen hypothesis if the result is SUPPORTED.
- [ ] Update the index D010 row and add the A012 row.
- [ ] Leave everything uncommitted and submit it for review.
