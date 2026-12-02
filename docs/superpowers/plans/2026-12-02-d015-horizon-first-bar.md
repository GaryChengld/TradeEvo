# D015 Horizon First Bar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The per-trade horizon includes the first bar after entry (labels from the first 5-minute grid point at or
after entry to `exitBy − 5`), in the Java engine and the Python port. The plan also adds the tools that verify the
corrected run against the official one without reading outcomes first.

**Architecture:** Five code tasks and one run task.
- Java `Horizon` window (Task 1) and the same window in the Python port `d010-realized-volatility.py` (Task 2), with
  shared acceptance cases.
- A D015 mode in `compare-diagnostic-runs.py` (Task 3).
- A `--development-only` option in `d005-market-regime.py` (Task 4).
- An outcome-free preview script (Task 5).
- After the user's commit, the corrected run and its checks (Task 6).

No trading decision changes.

**Tech Stack:** Java 25 (`./mvnw`, JUnit 5, AssertJ), Python 3.12 standard library (`unittest`).

**Spec:** `strategies/odte-spx-credit-spread/diagnostics/D015-horizon-first-bar.md` (revision 1, approved for
implementation 2026-12-02).

## Global Constraints

- **Never commit** until the user asks (CLAUDE.md). Task 6 waits for the user's commit of Tasks 1–5.
- **Window:** `g` = the first 5-minute grid point at or after the entry time, **seconds included**:
  `g = ⌈entrySecondOfDay / 300⌉ × 5` (in minutes). Observed and expected labels are `g, g + 5, …, exitBy − 5`
  (minutes of the day). With exitBy 15:45:
  - an entry at 15:40:00 has 1 expected bar (15:40);
  - an entry at 15:40:01 has 0 expected bars, and its price fields are null.

  The close fields are computed by their own logic, whether or not the window is empty. Nothing else changes in `Horizon`: not the fixed 30/60/120 references, not the close fields, not the
  near-strike constant.
- **Shared acceptance cases**, identical in Java (`HorizonTest`) and Python (`test_d010_realized_volatility.py`),
  with exitBy 15:45:

  | Case | expected | observed | complete | breached |
  |---|---|---|---|---|
  | `firstBarAfterEntryIsInTheHorizon`: entry 10:00, bars 09:30..15:55 all valid | 69 | 69 | true | false |
  | `offGridEntryStartsAtNextGridPoint`: entry 10:02, same bars | 68 | 68 | true | false |
  | `missingFirstBarMakesHorizonIncomplete`: entry 10:00, no 10:00 bar | 69 | 68 | false | null |
  | `breachOnlyInFirstBarIsABreach`: entry 10:00, only the 10:00 bar touches the short | 69 | 69 | true | true |
  | `entryAtLastLabelHasOneBar`: entry 15:40:00 | 1 | 1 | true | false |
  | `entryJustAfterLastLabelHasNoBar`: entry 15:40:01 | 0 | 0 | false | null (close fields still set) |
  | `entryWithSecondsSkipsStraddlingBar`: entry 10:00:30 | 68 | 68 | true | false |

  Existing tests that expect 68 bars for a 10:00 entry change to 69. Each such change is listed in the task report.
- **No outcomes before Task 6's order.** Unit tests use synthetic data only. On real data, Task 6 runs the preview
  (counts only) first, then the comparison (in D015 mode it prints counts of allowed changes, no values), then
  parity.
- After Task 2, the D010 and D005 scripts' parity checks match only a run made with the corrected engine. Running
  them on the official run fails parity by design. That is expected and is stated in the task report.
- Inputs: control `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261201-032900-a25a579d.json`; raw files
  `C:/Workspaces/sharedData/ODTE-SPX/rawdata`. No raw file after 2026-11-24 is read.

**Rulings during implementation (after the final review):**
- **Typed null changes.** The D015 compare mode allows null ↔ value only when the value has the field's type: bool
  for `horizonBreached`, a number that is not a bool for the other nullable fields.
- **Bar-count step check.** It also checks that each trade's expected and observed bar counts stay the same or rise
  by 1.
- **Fractional seconds** of an entry time are ignored in both implementations (`toSecondOfDay`, `_seconds`), so an
  entry at 10:00:00.5 is treated as 10:00:00. This is documented, not changed: version 3 entries are whole step
  times, and both sides agree.
- **Task 5 TDD gap.** The preview tests were written before the script, but they were not run before the script
  existed, so no RED run was observed for that task.

## Review Focus

- An entry exactly at `exitBy − 5` or later: `g > exitBy − 5` gives 0 expected bars, so `complete` is false and every
  price field is null, as today.
- An entry off the grid by seconds (`10:00:30`): `g` = 10:05.
- A duplicate horizon bar label: unchanged behaviour (DayData rejects the day).
- In the D015 comparison: a factCoverage summary that does not match its own run's trades must fail, even when the
  other run is consistent.
- `--development-only` with no winner: the same output as today (NOTHING ADVANCES), with no reference section.

---

### Task 1: Java horizon window

**Files:** modify `tradeevo-app/src/main/java/com/tradeevo/strategies/odtespx/Horizon.java` (lines 47 and 62);
test `tradeevo-app/src/test/java/com/tradeevo/strategies/odtespx/HorizonTest.java`.

**Interfaces:** produces `static int firstLabel(LocalTime entry)` in `Horizon` (package-private): the minute of the
day of the first 5-minute grid point at or after `entry`, seconds included (10:00:00 → 600, 10:00:30 → 605,
10:02 → 605).

- [ ] Write the seven shared cases, plus `firstLabelRoundsUpToTheGrid`, and change the existing 68-bar
  expectations to 69.
- [ ] `./mvnw -pl tradeevo-app -am test -Dtest=HorizonTest` (with `JAVA_HOME` set to the JDK 25 path) → FAIL.
- [ ] Implement: skip `m < g || m > lastLabel`; count labels from `g`.
- [ ] Same command → PASS. Then `./mvnw -pl tradeevo-app -am test` → all green.

### Task 2: Python horizon port

**Files:** modify `scripts/d010-realized-volatility.py` (`full_horizon`, lines 106 and 115); test
`scripts/test_d010_realized_volatility.py`.

**Interfaces:** produces `first_label(time_text: str) -> int`, the same rule as Java's. It takes the original time
text, so seconds are kept (`d12._seconds`).

- [ ] Write the shared cases and `test_first_label_rounds_up`, and update the 68-bar expectations.
- [ ] `python -m unittest scripts.test_d010_realized_volatility` → FAIL; implement; → PASS.
- [ ] `python -m unittest discover -s scripts -p "test_*.py"` → OK. A failure in the D005 or D012 tests caused by the
  new window gets the same 68 → 69 kind of update, listed in the report. Any other failure is investigated.

### Task 3: compare-diagnostic-runs D015 mode

**Files:** modify `scripts/compare-diagnostic-runs.py`; test `scripts/test_compare_diagnostic_runs.py`.

**Interfaces:** `compare(baseline, candidate, mode="default")`; CLI `--mode {default,d015}`. The default output is
unchanged.

- D015 mode:
  - **Value changes allowed:** `("details", "trades", ANY, f)` for `f` in horizonExpectedBars,
    horizonObservedBars, horizonComplete, horizonBreached, horizonMinDistancePts, horizonMinDistanceEm,
    horizonMaePts, horizonMaeEm, horizonMfePts, horizonMfeEm, nearShortBarCount; `("details", "factCoverage",
    "trades", "horizonComplete")`; `("details", "factCoverage", "trades", "horizonBreached", k)` for `k` in
    true/false/unknown; plus the existing METADATA_CHANGES.
  - **Type changes** allowed:
    - bool ↔ None on `horizonBreached`;
    - number ↔ None on the distance, MAE and MFE fields and on `nearShortBarCount`. When the entry bar is the only
      valid bar, the old window observed nothing and the new one observes 1, so the count goes from null to 0 or 1.
  - **New paths:** none. Any other difference fails, including the fixed-horizon distances and the close fields.
  - **Summary check:** for each run, recompute from its `details.trades`:
    - `horizonComplete` = the number of trades with `horizonComplete` true;
    - `horizonBreached.true/false/unknown` = the counts of true, false and null.

    Each must equal that run's `details.factCoverage.trades` values; otherwise FAIL ("summary mismatch").
  - **Output:** the number of trades with each allowed field changed. No values are printed.
- Tests:
  - `test_d015_mode_allows_horizon_changes`;
  - `test_d015_mode_rejects_fixed_horizon_change` (`distanceAt60mEm`);
  - `test_d015_mode_rejects_pnl_change`;
  - `test_d015_mode_summary_mismatch_fails`;
  - `test_d015_mode_breached_false_to_null_with_consistent_summary_passes`;
  - `test_d015_mode_near_count_null_to_int_passes`, with the default mode still failing on the same pair;
  - `test_d015_mode_prints_no_values`;
  - `test_default_mode_still_rejects_horizon_change`.

### Task 4: D005 development-only option

**Files:** modify `scripts/d005-market-regime.py` (`stage_a`, `analyse`, `main`); test
`scripts/test_d005_market_regime.py`.

**Interfaces:** `stage_a(..., development_only=False)`; `analyse(..., development_only=False)`; CLI
`--development-only`.

- **Development only, from the start.** When the option is set, the H and version 3 price-path results are built
  only for development dates (on or before 2026-08-31), before any outcome is computed. No reference-period
  outcome is computed anywhere.
- **With a winner:**
  - `reference` and `sensitivity` stay None;
  - the outcome is `"DEVELOPMENT ONLY: {winner} SUPPORTED in development; reference check not run (user decision)"`.
- **Rendering:** `render` handles "winner, reference not run". It prints the development section and that line, and
  never reads `reference["stats"]`.
- **Without a winner:** the same output as today.
- Tests:
  - `test_development_only_does_not_compute_reference`: the outcome builders raise on any reference-date unit;
  - `test_development_only_cli_with_winner`: a synthetic fixture with a development winner, run through `main`;
    exit 0, the development conclusion is printed, and no reference result is computed;
  - `test_development_only_without_winner_same_outcome`.

### Task 5: Outcome-free preview

**Files:** create `scripts/d015-horizon-preview.py` and `scripts/test_d015_horizon_preview.py`.

**Interfaces:** CLI `--baseline B.json --candidate C.json --raw-dir DIR`. Exit 0, or 2 on a usage or IO error.

- **Reads only:** each trade's date, entry time and `horizonComplete`/`horizonExpectedBars`/`horizonObservedBars`
  in both runs; the raw candles (labels and validity, through the D010 `valid_bar`). It never reads a breach,
  distance, MAE, MFE, near count, exit or P&L.
- **Prints counts only:**
  - trades whose first bar (label `g`) is present and valid;
  - trades with a complete horizon, baseline vs candidate;
  - trades whose expected bars rose by 1;
  - trades that change completeness.
- **Parity option** `--parity`:
  - calls `d010.parity_problems(candidate, raw_dir)` and `d010.rv_parity_problems(candidate, raw_dir)`;
  - prints the number of problems and, for each one, only the trade or row key and the field name. Values are never
    printed, since the D010 messages contain values;
  - exit 1 when any problem exists.
- Tests:
  - `test_counts_on_fixture`;
  - `test_reads_no_outcome_field`: outcome fields are sentinels that raise on access;
  - `test_parity_prints_no_values`: a fixture with one mismatch prints its key and field, not the numbers.

### Task 6 (after the user's commit of Tasks 1–5): corrected run and checks

1. **Build and run version 3 unchanged, without printing metrics.**
   - Rebuild the JAR from the clean commit of Tasks 1–5: `git status` is clean, then `./mvnw -q package` with
     `JAVA_HOME` set.
   - Run `java -jar tradeevo-app/target/tradeevo.jar backtest --config strategies/odte-spx-credit-spread/odte-spx-credit-spread.json --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX --out C:/Workspaces/sharedData/ODTE-SPX/backtest-results`.
     This writes a new run file; nothing is overwritten.
   - `BacktestCommand.printSummary` prints the metrics (P&L) right after writing the JSON. So the run's stdout is
     captured to a file in the scratchpad and never read. Only the run ID, the status and the result path are
     forwarded, taken from the new run file's top-level fields. The command's exit code is kept; a non-zero code
     stops the task.
2. Preview: `python scripts/d015-horizon-preview.py --baseline <official> --candidate <new> --raw-dir <rawdata>`.
3. Comparison: `python scripts/compare-diagnostic-runs.py <official> <new> --mode d015` → PASS.
4. Parity: `python scripts/d015-horizon-preview.py --baseline <official> --candidate <new> --raw-dir <rawdata>
   --parity` → 0 problems. The full D010 and D005 scripts are not run; their analyses would re-score A012 and A013.
5. Record the run, the commands and the outputs in `diagnostics/D015/result-<commit>.md`. Add one index row: the
   corrected run, pending the user's approval as the diagnostic baseline. No re-scoring of D010 or D005 is done
   unless the user asks.
