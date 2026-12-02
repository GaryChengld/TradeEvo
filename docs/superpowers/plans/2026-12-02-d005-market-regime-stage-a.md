# D005 Market Regime Stage A Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `scripts/d005-market-regime.py` and its tests. The script:
- computes the four day-level facts known at 10:00 from verified inputs;
- prints the coverage and the binding preview (counts only);
- evaluates the three K1 day-skip variants on development, selects at most one winner, checks it on the
  reference period and in the cross-check sensitivity run;
- states whether a candidate advances to the E013 design.

**Architecture:** One standalone script in the style of the D010 script. It loads `d010-realized-volatility.py`
with importlib and reuses its ports (`full_horizon`, `_unit`, `s3_units`, `parity_problems`, `load_candles` with
its read guard, `tercile_cuts`) and, through it, the D012 helpers (`measures`, `period_of`, `_candle_time`,
`_num`, `valid_bar`). Three tasks:
- Task 1: raw inputs, facts, the cross-check and coverage;
- Task 2: cuts, flags, the binding counts, the samples and the K1 criteria, selection, reference check and
  sensitivity;
- Task 3: `analyse`, the checks, `render` and the CLI (with a counts-only `--preview`).

No Java change and no backtest. K2 is counted only: both K2 variants are INSUFFICIENT at step 1, and the script
stops with a failed check if that ever changes (no DD, no K2 replay is built).

**Tech Stack:** Python 3.12 standard library only (`unittest`, `statistics`, `fractions`, `datetime`).

**Spec:** `strategies/odte-spx-credit-spread/diagnostics/D005-market-regime.md` (approved for stage A, third
review 2026-12-02). Binding sections: "Facts and verified inputs", "Outcomes", "Stage A", "How it is computed".

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Task 4 waits for the user's commit.
- No Java, config or other-script changes. Run files and raw data are read only.
- **No outcomes before the official run.**
  - Unit tests use synthetic fixtures only.
  - Real-data checks during implementation use `--preview` or counts only. They never print a rate, median,
    breach count, criterion, classification or selection (lesson "Keep real-data sanity checks outcome-free").
- **Input:** control `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json`; raw files
  `C:/Workspaces/sharedData/ODTE-SPX/rawdata/<yyyy-MM-dd>.json`.
  - No raw file after 2026-11-24 is read (`d010.LAST_DATA_DATE`; raise `d010.ReadGuardError`). This covers the
    candle reads and the new raw-input reads.
- **CLI:** `python scripts/d005-market-regime.py --control C.json --raw-dir DIR [--preview]`. Exit codes:
  0 all checks pass; 1 a check failed (no tables); 2 usage or IO error.
- Periods: development 2026-04-01..08-31, reference 09-01..11-24 (`period_of`).
- **Facts** (per date; `None` when any input is missing):
  - `emDay` and `vix` from the control trace row at 10:00 (`row["time"][:5] == "10:00"`), each finite and > 0;
  - F1 `gapEm` = (open − prevClose) / emDay; F2 `openMoveEm` = (close of the valid 09:55 candle − open) / emDay;
    F3 `prevRangeEm` = (prevHigh − prevLow) / emDay; F4 `vixOvernightPct` = vix / prevVix − 1 (prevVix > 0).
- **Session open:** the `o` of the raw candle whose time (`d12._candle_time`) is 09:30:00, when finite; otherwise
  `market_data.spx.daily_stats.o` when finite and > 0; otherwise missing. Never the trace's `spxOpen`.
- **As-of check:** `market_summary` is a dict, and its `timestamp` text has `[:10]` equal to the file date and
  `[11:16] <= "10:00"` (the timestamps are ISO with the ET offset, e.g. `2026-08-21T08:00:00-04:00`).
  Only then are `previous_day.spx.close`, `.daily_high`, `.daily_low` and `previous_day.vix` used (each a finite
  number, else missing).
- **Previous session:** the prior weekday not in `HOLIDAYS = {"2026-04-03", "2026-05-25", "2026-06-19",
  "2026-07-03", "2026-09-07", "2026-11-26"}`. Cross-check failed: that session's file exists and its
  `market_data.spx.daily_stats.price` differs from prevClose by more than 1.0. Disputed dates are F1-evaluable
  dates whose cross-check failed.
- **Cuts** from development values only, `d010.tercile_cuts`: the upper cut of |F1|, F3 and F4; both cuts of F2.
  Flagged = strictly above the upper cut (K2-put: F2 strictly below the lower cut).
- Variants and flags: K1-gap |F1| > cut; K1-range F3 > cut; K1-vix F4 > cut; K2-call F1 > 0 and F2 > upper F2
  cut (vetoed side CALL); K2-put F1 < 0 and F2 < lower F2 cut (vetoed side PUT). A flag is `None` (not
  evaluable) when a needed fact is missing.
- Constants: `MIN_FLAGGED_DATES = 12`, `MIN_FLAGGED_TRADES = 8`, `BREACH_RATIO = 2`,
  `MIN_FLAGGED_BREACHES_IF_UNFLAGGED_ZERO = 3`, `MIN_REF_FLAGGED_DATES = 6`,
  `TIE_ORDER = ("K1-vix", "K1-range", "K1-gap", "K2-put", "K2-call")`.
- **Expected counts** (the reviewed preview; the run fails a check when they differ):
  - `EXPECTED_COVERAGE = {"dev": {"F1": 83, "F2": 91, "F3": 83, "F4": 82}, "ref": {"F1": 51, "F2": 51, "F3": 51,
    "F4": 50}}`;
  - `EXPECTED_DEV_BINDING` (evaluable dates, flagged dates, version 3 trades on flagged dates, K2 vetoed side
    only): K1-gap (83, 28, 21), K1-range (83, 28, 23), K1-vix (82, 27, 26), K2-call (83, 16, 5),
    K2-put (83, 10, 5);
  - `EXPECTED_DISPUTED = {"2026-04-16", "2026-05-20", "2026-07-28", "2026-09-16", "2026-10-02"}`.
- Rates are compared exactly with `fractions.Fraction` (or cross-multiplication), never floats.

## Review Focus

1. **A 09:35-start day.** The open comes from `daily_stats.o`, not from the first candle; with neither source
   the open is missing and F1/F2 are `None`.
   - Pinned by Task 1 `test_open_sources`.
2. **A stale or string `market_summary`** (stamped the next day, a previous date, after 10:00, or a string) gives
   missing previous-session inputs, never an exception.
   - Pinned by Task 1 `test_as_of_check`.
3. **A rate that cannot be computed** (no complete H unit in a group, or no version 3 trade with an observation)
   never passes a criterion: at step 1 it gives INSUFFICIENT; inside A1–A3 the criterion is not met.
   - Pinned by Task 2 `test_classify_undefined_rates`.
4. **Not-evaluable dates are in neither group.** A date whose flag is `None` counts in neither the flagged nor the
   unflagged rates (H and version 3), and is counted.
   - Pinned by Task 2 `test_k1_stats_excludes_not_evaluable`.
5. **Outcomes are never computed in preview mode** and never for K2 or for a non-winning variant on the reference
   period.
   - Pinned by Task 3 `test_preview_reads_no_outcomes` and `test_render_reference_only_for_winner`.

---

### Task 1: Raw inputs, facts, cross-check and coverage

**Files:** Create `scripts/d005-market-regime.py` and `scripts/test_d005_market_regime.py`. Load the D010 script
with importlib as the D010 script loads D012 (`_load`), and the script under test as
`test_d010_realized_volatility.py` does. Reuse that test file's fixture style (`flat_day`, `raw_file`,
`run_with`) by copying the helpers into the new test file, extending `raw_file` with optional `market_summary`
and `daily_stats`.

**Interfaces:**
- Consumes: `d10.load_candles`, `d10.ReadGuardError`, `d10.LAST_DATA_DATE`, `d10.d12._candle_time`,
  `d10.d12._num`, `d10.valid_bar`, `d10.period_of`.
- Produces:
  - `load_raw(raw_dir, date) -> dict` (the parsed file; raises `d10.ReadGuardError` after the last data date,
    `OSError` when missing);
  - `day_inputs(raw) -> dict` with keys `open`, `openSource` (`"bar"`, `"daily_stats"` or `None`), `bar930Open`,
    `dailyOpen`, `close955`, `asOf` (bool), `prevClose`, `prevHigh`, `prevLow`, `prevVix` (the four `None` unless
    `asOf`);
  - `prev_session(date) -> str`;
  - `cross_check_failed(raw_dir, date, prev_close) -> bool | None` (`None` when prev_close is missing, the
    previous session's file is absent, or its price is missing);
  - `facts_of(inputs, row) -> dict` with keys `F1`..`F4` (`row` is the 10:00 trace row or `None`);
  - `day_facts(run, raw_dir) -> dict[date, dict]` for every raw file date in the two periods: `period`, `F1`..`F4`,
    `disputed` (bool), `openMismatch` (bool: both open sources exist and differ by more than 0.01);
  - `coverage(day_facts) -> dict[period, dict[fact, count]]`.

- [ ] **Tests first** (synthetic files in a temp dir):
  - `test_open_sources`: a day with a 09:30 candle uses its `o` (`openSource == "bar"`); a day starting at 09:35
    with `daily_stats.o` uses that; a 09:35 day without `daily_stats.o` has `open is None`.
  - `test_as_of_check`: a summary stamped `<date>T08:41:00-04:00` passes; stamped the next day, stamped a previous
    date, stamped `T10:05`, or a string summary each give `asOf` False and all four previous values `None`.
  - `test_facts_formulas`: hand-computed F1–F4 for one day; a missing `emDay` gives F1–F3 `None` while F4 stays
    defined; a missing 10:00 row gives all four `None`; a missing 09:55 candle gives F2 `None`.
  - `test_prev_session_and_cross_check`: `prev_session("2026-04-06") == "2026-04-02"` (04-03 holiday, weekend);
    `prev_session("2026-07-06") == "2026-07-02"`; a 1.5-point disagreement gives True, 0.5 gives False, an absent
    previous file gives None.
  - `test_read_guard`: `load_raw(dir, "2026-11-25")` raises `d10.ReadGuardError`, and `day_facts` never asks for a
    date after 2026-11-24.
  - `test_coverage_counts_facts_not_inputs`: a day with an as-of-valid summary but no `emDay` counts for F4 only.
- [ ] **Implement.**
- [ ] **Real-data check (counts only):** `coverage` on the real data equals `EXPECTED_COVERAGE`; the disputed
  dates equal `EXPECTED_DISPUTED`; no `openMismatch`. Print counts and dates only. Delete `scripts/__pycache__`;
  leave the work uncommitted.

### Task 2: Cuts, flags, samples, criteria, selection

**Interfaces:**
- Consumes: Task 1; `d10.tercile_cuts`, `d10.s3_units`, `d10._unit`, `d10._day_candles`, `d10._positive`.
- Produces:
  - `cuts_of(day_facts) -> dict` with keys `F1` (upper cut of |F1|), `F2` ((lower, upper)), `F3`, `F4`, from
    development dates only;
  - `flag(variant, facts, cuts) -> bool | None`;
  - `binding_counts(run, day_facts, cuts, period, exclude=()) -> dict[variant, (evaluable, flagged,
    flagged_trades)]`, for all five variants; K2 counts only trades on the vetoed side; `exclude` is a set of
    dates left out;
  - `v3_units(run, raw_dir) -> (units, exclusions)`: **all** version 3 trades in the periods, one unit each via
    `d10._unit` with the trade's `spxAtEntry` and `entryEmPts` for `full_horizon` and `entryFacts.spx`/`vix` for
    `measures`; a trade without a positive entry VIX keeps its horizon fields and gets `near60 = None`. Not
    `d10.s1_units` (it drops every 10:00 entry);
  - `k1_stats(variant, h_units, v3, day_facts, cuts, period, exclude=()) -> dict` with:
    `flagged_dates`, `evaluable_dates`, `not_evaluable_dates`, `flagged_trades`;
    `h` = {group: {"ALL"|"CALL"|"PUT": (breaches, complete_n)}} and `h_median_pts` = {group: median
    `minDistPts` over complete units | None}, groups `"flagged"`/`"unflagged"`;
    `v3` = {group: {"breach": (breaches, complete_n), "near60": (events, n)}}, groups `"flagged"`/`"other"`
    (other = version 3 trades on unflagged evaluable dates);
  - `classify_k1(stats) -> (result, reason)`;
  - `risk_difference(stats) -> Fraction`;
  - `select(dev_stats) -> str | None` (input: {variant: stats}, K1 variants only);
  - `reference_check(stats) -> (result, reason)`, result in `"PASS"`, `"FAIL"`, `"DEVELOPMENT ONLY"`,
    `"INSUFFICIENT"`;
  - `sensitivity(variant, h_units, v3, day_facts, cuts) -> (passed: bool, reason)`.

**`classify_k1` order** (the first matching row decides; the reason names the first failing condition):
1. INSUFFICIENT: `flagged_dates < 12`, or `flagged_trades < 8`, or the H flagged or unflagged `ALL` rate has
   `complete_n == 0`.
2. NOT SUPPORTED: the H flagged `ALL` rate ≤ the unflagged `ALL` rate.
3. SUPPORTED when all hold:
   - A1: flagged `ALL` rate ≥ 2 × unflagged `ALL` rate, except that when the unflagged breaches are 0 it holds
     only with ≥ 3 flagged breaches; and for `CALL` and for `PUT` separately the flagged rate > the unflagged
     rate (an undefined side rate: not met);
   - A2: `h_median_pts["flagged"] < h_median_pts["unflagged"]` (either `None`: not met);
   - A3: version 3 flagged breach rate > other breach rate, and flagged near60 rate > other near60 rate (an
     undefined rate: not met).
4. INCONCLUSIVE otherwise.

**`select`:** the SUPPORTED variants ranked by `risk_difference` (flagged `ALL` rate − unflagged `ALL` rate)
descending; exact ties by `TIE_ORDER`; `None` when none is SUPPORTED.

**`reference_check`** (reference stats with the development cuts): `flagged_dates < 6` → DEVELOPMENT ONLY; a
group with `complete_n == 0` → INSUFFICIENT; flagged `ALL` rate > unflagged → PASS; else FAIL.

**`sensitivity`:** exclude the disputed dates everywhere (H, version 3, counts) with the cuts unchanged; passed
only when `classify_k1` of the development stats is SUPPORTED **and** `reference_check` of the reference stats is
PASS.

- [ ] **Tests first** (synthetic day facts and units):
  - `test_cuts_development_only`: reference values do not move the cuts; the F2 cuts are inclusive tercile
    boundaries.
  - `test_flags_strict_and_missing`: a value equal to the cut is not flagged; K2-call needs F1 > 0 (F1 = 0 is not
    flagged); a missing fact gives `None`.
  - `test_binding_counts_k2_vetoed_side_only`: a flagged up day with one CALL and one PUT trade counts 1 trade
    for K2-call and 2 for K1.
  - `test_v3_units_keeps_1000_entries`: a 10:00 trade without `realizedVsImplied30m` is a unit.
  - `test_k1_stats_excludes_not_evaluable`: a date with a `None` flag is in neither group and counted in
    `not_evaluable_dates`.
  - `test_classify_order`: one fixture each for INSUFFICIENT (11 dates; 7 trades), NOT SUPPORTED (equal rates),
    SUPPORTED, and INCONCLUSIVE failing A1-ratio, A1-side, A2 and A3 in turn.
  - `test_classify_unflagged_zero`: unflagged 0 breaches with 2 flagged breaches fails A1; with 3 it meets A1.
  - `test_classify_undefined_rates`: an empty flagged H group gives INSUFFICIENT; an undefined PUT rate or an
    undefined version 3 near60 rate gives INCONCLUSIVE.
  - `test_select_rank_and_ties`: the larger risk difference wins; equal differences go to K1-vix over K1-range
    over K1-gap; no SUPPORTED variant gives `None`.
  - `test_reference_check_rows`: 5 flagged dates → DEVELOPMENT ONLY; an empty unflagged group → INSUFFICIENT; PASS;
    FAIL on equal rates.
  - `test_sensitivity_requires_both`: removing a disputed date that turns development INCONCLUSIVE fails; one that
    turns the reference to FAIL fails; the cuts passed in are not recomputed.
- [ ] **Implement.**
- [ ] **Real-data check (counts only):** `binding_counts` for development equals `EXPECTED_DEV_BINDING`; unit
  counts of H and `v3_units` per period with exclusions by reason. No rate, median or classification. Delete
  `scripts/__pycache__`; leave uncommitted.

### Task 3: analyse, checks, render, CLI

**Interfaces:**
- Consumes: Tasks 1–2; `d10.parity_problems`.
- Produces:
  - `analyse(run, raw_dir, path="", preview=False) -> report` (dict with `ok`, `checks`, `inputs` and, unless
    preview or a check failed, the stage A results);
  - `render(report) -> str`;
  - `main(argv) -> int`.

**Checks** (any failure: `ok` False, no result tables, exit 1):
- `d10.parity_problems` is empty (skipped in preview);
- no `openMismatch` date;
- `coverage == EXPECTED_COVERAGE`, development `binding_counts == EXPECTED_DEV_BINDING`, disputed dates ==
  `EXPECTED_DISPUTED`;
- both K2 variants are INSUFFICIENT at step 1 (fewer than 12 flagged dates or fewer than 8 vetoed-side trades);
- the run's last trade and trace date is ≤ 2026-11-24; a `ReadGuardError` anywhere is a failed check.

**Report order:**
1. Inputs (control path, run id, trades, trace rows) and the checks.
2. Coverage per fact and period; the not-evaluable dates per variant; the disputed dates.
3. Binding preview: the five variants' development counts and flagged dates in H; K2 marked INSUFFICIENT (no
   outcomes).
4. **Not in preview:** for each K1 variant, development only: H breach rates flagged/unflagged (ALL, CALL, PUT),
   the risk difference, the median minimum distance in points and in EM, version 3 breach and near60 rates
   flagged/other, the classification and its reason. Every H spread labelled "hypothetical".
5. **Not in preview:** the selection (winner or none), then only for the winner: the reference stats and
   `reference_check`, then `sensitivity` with the disputed dates listed.
6. **Not in preview:** the outcome line: `ADVANCE <variant> to the E013 design` or
   `NOTHING ADVANCES (<reason>)`.

- [ ] **Tests first:**
  - `test_preview_reads_no_outcomes`: with `preview=True` the report has coverage and binding counts and no key
    holding rates or classifications, and no candle file is read (patch `d10.load_candles` to fail).
  - `test_render_reference_only_for_winner`: in a fixture where two K1 variants are SUPPORTED, the rendered text
    has reference figures for the winner only.
  - `test_render_sections`: the sections above appear in order, with "hypothetical" on the H tables.
  - `test_check_failures_hide_tables`: an expected-count mismatch and a parity mismatch each give `ok` False and
    no result tables.
  - `test_cli_exit_codes`: 0; 1 on a failed check; 1 when a file after 2026-11-24 would be read; 2 on a usage
    error.
  The expected-count constants are module attributes, so tests patch them to match their fixtures.
- [ ] **Implement.** Run all script tests (`python -m unittest discover -s scripts -p "test_*.py"`).
- [ ] **Real-data check:** `--preview` only, exit 0. Delete `scripts/__pycache__`; leave uncommitted.

### Task 4: Run and A013 (needs the user's commit)

- [ ] Ask the user to commit Tasks 1–3.
- [ ] From the clean commit, run the script without `--preview` (`PYTHONIOENCODING=utf-8`) and save
  `strategies/odte-spx-credit-spread/diagnostics/D005/result-<commit>.md` (a header with the inputs, then the
  output unedited).
- [ ] Write `analyses/A013-d005-market-regime.md`: the stage A result, the descriptive development findings and,
  only if a winner advances, the outline of the E013 design to be reviewed.
- [ ] Update the index D005 row and add the A013 row. Leave everything uncommitted and submit it for review.
