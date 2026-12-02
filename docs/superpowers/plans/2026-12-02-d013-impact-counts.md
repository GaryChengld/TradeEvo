# D013 Impact Counts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `scripts/d013-impact-counts.py` and its tests. The script counts, without reading any trade
outcome, how much of version 3's official run rests on inputs affected by D013a–d.

**Architecture:** One standalone script in the style of the D005 script. It loads `d005-market-regime.py` with
importlib and reuses `load_raw` (with the `d010` read guard), `_dict`, `_bars`, `_finite`, `HOLIDAYS` and
`prev_session`, and through it the D012 helpers `_candle_time`, `_num` and `_check`. Two tasks:
- Task 1: per-day raw classification (D013a first bar, D013b summary status, D013c previous close, D013d
  calendar) and the per-step D013a classification;
- Task 2: `analyse` with the checks, `render` and the CLI.

No Java change and no backtest.

**Tech Stack:** Python 3.12 standard library only (`unittest`, `statistics`, `datetime`).

**Spec:** `strategies/odte-spx-credit-spread/diagnostics/D013-data-quality.md` (revision 3, approved for
implementation 2026-12-02). Binding section: "Part 2 — impact on version 3", assessment step 1.

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). The result file waits for the user's commit of the script.
- No Java, config or other-script changes. Run files and raw data are read only.
- **Outcome-free.** The script never reads a trade's exit, P&L, breach or horizon field, and never reads
  `details.trades`. From the trace it reads only `date`, `time`, `decision`, `reason`, `ruleResults` and `facts`.
- **Input:** control `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json`; raw files
  `C:/Workspaces/sharedData/ODTE-SPX/rawdata/<yyyy-MM-dd>.json`. No raw file after 2026-11-24 is read
  (`d010.LAST_DATA_DATE`, `d010.ReadGuardError`). Range: 2026-04-01..2026-11-24.
- **CLI:** `python scripts/d013-impact-counts.py --control C.json --raw-dir DIR`. Exit codes: 0 all checks pass;
  1 a check failed (checks printed, no tables); 2 usage or IO error.
- **Engine-valid candle** (`DayData`): a dict in `market_data.spx.candles_5m` whose `t` parses
  (`d12._candle_time`) and whose `o`, `h`, `l`, `c`, `vwap` are all finite (`d12._num`). The engine reads a candle
  at step T when its label ≤ T − 5 minutes (`MarketView`).
- **D013a.** A day is *09:35-start* when its first engine-valid candle is not labelled 09:30. The official open
  O = `market_data.spx.daily_stats.o` (finite, > 0).
  - Per trace row on a 09:35-start day with `facts.spx`: price = `facts.spx`, H = `facts.dayHigh`,
    L = `facts.dayLow`, msh = `facts.minutesSinceHigh`, msl = `facts.minutesSinceLow`, last = the label of the
    last engine-valid candle with label ≤ T − 5 (minutes of the day), `vixOpen` = `facts.vixOpen`.
  - **Exact:** em' = O × vixOpen / 100 × √(1/252) when `vixOpen` is a finite number > 0; else NOT_EVALUABLE.
  - **Bounds:** H' ≥ max(H, O); L' ≤ min(L, O). If O > H the high moves to the 09:30 bar, so msh' = last − 570;
    else msh' ∈ {msh, last − 570}, lower bound msh. Symmetric for the low (O < L → msl' = last − 570).
  - **call-up-exhaustion** after correction: PROVABLY_TRUE when (price − min(L, O)) / em' ≥ 0.5 and the lower
    bound of msh' ≥ 20; otherwise UNDETERMINED (the missing bar's extremes are unbounded, so FALSE is never
    provable). **put-down-exhaustion:** (max(H, O) − price) / em' ≥ 0.5 and the lower bound of msl' ≥ 20.
  - VWAP rules (`call-below-vwap`, `put-above-vwap`): UNDETERMINED on every row of a 09:35-start day with
    `facts.spxVsVwapPct`, until the collector documents the VWAP start.
  - Each rule count is split by the original `ruleResults` value (TRUE, FALSE, UNKNOWN).
- **D013b** (per day, engine semantics): category of `market_summary`:
  - `NO_SUMMARY` (key absent or null), `NOT_OBJECT`, `NO_TIMESTAMP` (`timestamp` absent, not text, or not an ISO
    time with an offset: `datetime.fromisoformat` fails or gives a naive time);
  - otherwise the stamp converted to New York time (2026 rule: EDT from 2026-03-08 07:00 UTC to 2026-11-01 06:00
    UTC, else EST): `WRONG_STAMP` when its date differs from the file date or its time is after 15:45 (the last
    entry step); `LATE` when after 10:00; else `NO_WALLS` when `gex_data.call_wall` or `.put_wall` is not finite;
    else `USABLE`.
  - Trace split over rows whose `reason` starts with `DATA_INSUFFICIENT` and contains `walls=MISSING`: walls-only
    (reason is exactly `DATA_INSUFFICIENT: walls=MISSING`) vs with another input.
- **D013c.** Dates whose `market_summary` is a dict with a finite `previous_day.spx.close`, whose previous session
  (`prev_session`) file exists in range, and whose |close − that file's `market_data.spx.daily_stats.price`| > 1.0.
  (No early close falls in the range; the calendar closing-time rule applies to the collector check.)
- **D013d.** Weekdays in range; files; listed holidays in range without a file; other weekdays without a file;
  files that are `{"session": "closed"}`.
- **Expected values** (a check fails if any differs): 148 files; 77 09:35-start days; 71 days with an engine-valid
  09:30 candle, on all of which |09:30 `o` − O| ≤ 0.01; D013b categories USABLE 136, LATE 0, NO_WALLS 0,
  WRONG_STAMP 5, NOT_OBJECT 1, NO_TIMESTAMP 2, NO_SUMMARY 4; walls-missing steps 671 (walls-only 484, with another
  input 187) on 11 dates; the walls-missing dates with trace rows equal the non-USABLE dates with trace rows;
  D013c dates {04-16, 05-20, 07-28, 08-19, 09-16, 10-02}; holidays without a file 5; other weekdays without a file 0.
- **Parity checks:** on every date with trace rows, `facts.spxOpen` equals the first engine-valid candle's `o`, and
  `facts.dayHigh`/`dayLow` equal the max `h`/min `l` of the engine-valid candles read at that step.

**Rulings made during implementation:**
- "Other weekdays without a file" was planned as 0. The archive has 17 trading days without a raw file (04-10,
  04-21, 04-30, 05-08, 05-12, 07-10, 07-17, 07-31, 11-10..11-20). The expected value is 17, and a new check
  requires every weekday without a file to be in the official run's `missingDates` (all 17 are). The 0 was an
  assumption of the plan, not a value from the design.
- The report is ASCII only (`-` instead of an em dash), because redirected stdout on Windows is cp1252.
- After the final review (all findings taken):
  - the rule tables count only scored entry steps (OPEN or BELOW_THRESHOLD); all rows are still counted by
    decision;
  - several missing bars are handled (lower bound last − (first label − 5)), and a check requires every
    09:35-start day to start at 09:35;
  - the last entry step is version 3's entryEnd 15:00, not 15:45 (LATE vs WRONG_STAMP);
  - timestamps need the extended ISO form with a `T` and no surrounding spaces, as `OffsetDateTime.parse`;
  - added tests: bounds reached only through O, the O = H tie, the T − 5 cutoff, the guard on a previous-session
    read after 11-24; `main` reports a read-guard error as exit 2.

## Review Focus

- A raw file after 2026-11-24 requested by a helper (previous session of a late date): must raise the read guard.
- A trace row on a 09:35-start day without `facts.spx` (SPX stale): skipped, counted as "no SPX facts".
- A `timestamp` with `Z` or another offset: converted to New York time before the date and time tests.
- A candle with a label but a missing `vwap`: not engine-valid, so it does not count as a 09:30 bar.
- O missing on a 09:35-start day: the day's rows are NOT_EVALUABLE for the exact and bound results.

---

### Task 1: Raw classification and the D013a step classification

**Files:**
- Create: `scripts/d013-impact-counts.py`
- Create: `scripts/test_d013_impact_counts.py`

**Interfaces:**
- Produces: `engine_candles(raw) -> list[(minute, dict)]`; `first_label(raw) -> int | None`;
  `official_open(raw) -> float | None`; `ny_time(text) -> datetime | None`;
  `summary_category(raw, date) -> str`; `prev_close_disputed(raw_dir, date, raw) -> bool | None`;
  `step_class(row, raw) -> dict` with keys `emRatio` (em'/emDay or None), `call` and `put`
  (`PROVABLY_TRUE` | `UNDETERMINED` | `NOT_EVALUABLE`), `vwap` (bool: the row has `spxVsVwapPct`).

- [ ] **Step 1: Write the failing tests** (synthetic fixtures only), including:
  - `test_engine_candles_drop_bar_without_vwap`: a 09:30 bar with no `vwap` → `first_label` is 575 (09:35).
  - `test_summary_category_*`: one test per category, including a `Z` stamp at 12:30 UTC on 2026-08-03 →
    USABLE (08:30 EDT) and `2026-08-21T08:00:00-04:00` in the 08-20 file → WRONG_STAMP.
  - `test_prev_close_disputed`: 1.5 points off → True; 0.5 → False; previous file missing → None.
  - `test_step_class_high_moves_to_open`: O > H, msh 0 at T 10:30 (last 625) → msh' lower bound 55; with
    (price − min(L, O))/em' ≥ 0.5 → call PROVABLY_TRUE.
  - `test_step_class_undetermined`: O inside [L, H], rally below 0.5 → call UNDETERMINED.
  - `test_step_class_no_vix_open`: `vixOpen` missing → call and put NOT_EVALUABLE, `emRatio` None.
  - (The read guard is tested in Task 2: `test_file_after_last_date_not_read`, a fixture with a 2026-11-25 file
    that `analyse` never reads.)
- [ ] **Step 2:** `python -m unittest scripts.test_d013_impact_counts -v` → FAIL (module missing).
- [ ] **Step 3:** Implement the functions above as specified in Global Constraints.
- [ ] **Step 4:** Same command → PASS.

### Task 2: analyse, checks, render and CLI

**Interfaces:**
- Consumes: Task 1 functions.
- Produces: `analyse(run, raw_dir) -> dict` with `ok`, `checks` (list of `(name, PASS|FAIL, detail)`) and the
  count tables; `render(report) -> str`; `main(argv) -> int`.

- [ ] **Step 1: Write the failing tests:**
  - `test_analyse_counts_on_fixture`: a 3-day fixture (one 09:30 day, one 09:35 day, one day without a summary)
    gives the expected per-issue counts.
  - `test_failed_check_prints_no_tables`: a fixture whose expected values differ → exit 1, output has the checks
    and no "## D013a" heading.
  - `test_no_trade_fields_read`: a run whose `details.trades` is a sentinel that raises on access → analyse works.
  - `test_cli_usage_error`: missing `--raw-dir` → 2; `--help` → 0.
  - `test_file_after_last_date_not_read`: the fixture also has a 2026-11-25 file; `d010.READ_DATES` has no date
    after 2026-11-24.
  - `analyse(run, raw_dir, expected=EXPECTED)` takes the expected values as a parameter so the fixtures can pass
    their own.
- [ ] **Step 2:** run → FAIL. **Step 3:** implement. **Step 4:** run → PASS; then the whole suite
  `python -m unittest discover -s scripts -p "test_*.py"` → all OK.
- [ ] **Step 5:** Real data: run the CLI on the control and raw dir. The output is counts only, so it may be read.
  Expected: exit 0 with every check PASS. A failed check is investigated, not overridden.

### Task 3 (after the user's commit): result file

- Save the unedited output as `strategies/odte-spx-credit-spread/diagnostics/D013/result-<commit>.md` with a short
  header (script commit, control run, command). Update the D013 rows of `research-index.md`.
