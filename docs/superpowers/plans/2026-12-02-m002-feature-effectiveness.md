# M002 Feature Effectiveness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `scripts/m002-feature-effectiveness.py` and its tests. On development dates only, at fixed times
(10:30, 11:00, 12:00, 13:00) and horizons (60 minutes, to 15:45), the script measures each indicator's association
with the SPX direction (R) and the two-sided adverse move (X). It works in the EM and percent scales, with partial
correlations over simple benchmarks, and classifies each feature by the frozen order.

**Architecture:** One standalone script. It loads `m001-strategy-edge.py` (for `dev_run`, `guarded_loaders`,
`DEV_LAST`) and, through it, D010/D012 (`load_candles`, `_day_candles`, `valid_bar`, `_minute`, `_check`,
`_table`). It adds:
- a guarded raw-point reader for TICK;
- the base sample and SPX alignment;
- the features;
- the exact-window outcomes;
- rank statistics (Spearman, partial Spearman on rank residuals);
- cell locking, the day bootstrap with fixed cells, and the classification.

Execution: inline (B), then one independent whole-change review. Five tasks; Task 5 waits for the user's commit.

**Tech Stack:** Python 3.12 standard library.

**Spec:** `strategies/odte-spx-credit-spread/research/M002-feature-effectiveness.md` (revision 2, approved for an
implementation plan 2026-12-02).

## Global Constraints

- **Never commit** until the user asks.
- **Run:** `C:/Workspaces/sharedData/ODTE-SPX/backtest-results/20261202-184054-98cce0f1.json`; raw files in
  `C:/Workspaces/sharedData/ODTE-SPX/rawdata`.
- **Development only.**
  - `m001.dev_run` is applied first.
  - `m001.guarded_loaders()` wraps both candle loaders for the whole `analyse` call.
  - The TICK reader `read_points(raw_dir, date)` refuses dates after `DEV_LAST` (`d10.ReadGuardError`) and records
    every read.
- **CLI:** `python scripts/m002-feature-effectiveness.py --control C.json --raw-dir DIR [--preview]`; exit codes 0,
  1 (a check failed) and 2 (usage or IO).
- **Times and windows** (from the spec):
  - `TIMES = 10:30, 11:00, 12:00, 13:00`; horizons `60` and `"exitBy"` (15:45).
  - The window runs from T + 5 to its end: T + 65 for 60 minutes, 15:45 for `exitBy`.
  - Bars labelled T + 5 … end − 5.
  - H = (end − (T + 5)) in minutes.
  - Start price = the close of the bar labelled T, which must be valid; its high and low are not used.
- **Base sample at T:**
  - `quality.spx` and `quality.vix` are VALID;
  - the bar labelled T − 5 is valid, and its close equals `facts.spx` (within 1e-9);
  - the bar labelled T is valid.
- **Features:** the spec's table, signs fixed. TICK: the latest point labelled ≤ T, at most 10 minutes old; the mean
  of the points labelled in [T − 30, T] needs at least 5 of 7. Absolute wall distances. Per-feature availability as
  in the spec.
- **Statistics:**
  - Spearman uses average ranks for ties.
  - The partial Spearman is the Pearson correlation of the residuals of rank(x) and rank(y), each regressed on
    rank(z).
  - A correlation is undefined when a variance is 0.
  - A direction cell whose feature has |Spearman| ≥ 0.95 with the VWAP deviation is undefined for the partial, and
    is not locked.
- **Locking:** a feature's cell is locked when it has ≥ 60 common dates (feature, control, both-scale outcomes
  observable from candle validity, base sample) and no feature-or-control undefinedness. It is computed by one
  function used by both the preview and the scoring.
- **Bootstrap:** 2,000 day resamples, `random.Random(20261202)`. The cells are fixed. A resample with any undefined
  cell is discarded. The 90 % interval uses the 5th and 95th percentiles of the rest (nearest rank). More than
  5 % discarded gives INSUFFICIENT.
- **Classification:** the spec's order, steps 1–6 (INSUFFICIENT, CANDIDATE, REVERSED, SCALE-RELATED, WEAK, NONE),
  with S, P and E as defined. The VWAP benchmark row has no partial conditions. The P failure part is reported.

**Acceptance details added at approval** (user, 2026-12-02):
1. **Separate observability for direction and risk.**
   - `observable_r(candles, t, horizon)` needs only the start bar (T) and the end bar (end − 5) to be valid.
   - `observable_x(candles, t, horizon)` needs the start bar and every window bar to be valid.
   - `outcomes` returns R and X independently (either can be None).
   - The preview and the scoring lock direction and risk samples separately.
   - Test: start and end valid but one middle bar missing gives R computed and X missing, and the day is in the
     direction cell but not in the risk cell.
2. **Common dates and the bootstrap.**
   - A risk cell's common dates need both `realizedVsImplied30m` and `realizedVol30m` valid on the day, since they
     are the EM-scale and raw-scale controls.
   - The VWAP benchmark row needs no control.
   - **Each resample** draws whole days, with replacement, from the **union of the feature's locked-cell dates**,
     keeping duplicates. Each cell takes, for every drawn day in its common dates, that day's values (as many times
     as the day was drawn), and the ranks are recomputed. So a day is drawn the same number of times in every cell.
   - A resample cell with fewer than 60 distinct days is **not** re-screened. Only an undefined correlation
     discards the whole resample, by the fixed rule.

## Review Focus

- A day whose engine SPX came from an older candle (the T − 5 bar missing or its close different) is excluded and
  counted.
- The start bar's high and low must not enter X; the window's last bar is end − 5.
- The preview must compute no outcome, and the locked cells must be identical in the preview and the scoring.
- Ties in ranks, a constant feature, and a perfectly collinear control.
- A reference-dated row or point file is never read.

---

### Task 1: Data layer, features and observability (no outcomes)

**Interfaces:**
- `read_points(raw_dir, date) -> list[dict]` (guarded);
- `window(t_minute, horizon) -> (start_label, bar_labels, end_label, H)`;
- `base_ok(row, candles) -> (bool, reason)`;
- `features(row, points, t) -> dict[name, float | None]`, with the TICK features computed;
- `observable_r(candles, t, horizon) -> bool` and `observable_x(candles, t, horizon) -> bool`, which use validity
  only;
- `lock_cells(days_by_time, ...) -> dict[(feature, time, horizon), list[date] | None]`.

- [ ] Tests:
  - `window(630, 60)` gives bars 635..690 (labels 10:35..11:30), end bar 11:30, H 60;
  - `window(630, "exitBy")` gives bars 635..940, H 310;
  - `base_ok` rejects a T − 5 close that differs from `facts.spx`, a missing T − 5 bar, and a missing T bar;
  - TICK: the latest point at most 10 minutes old; the mean needs 5 of 7 points;
  - absolute wall distances and the wall skew sign;
  - a feature's ADD needs `quality.add` VALID;
  - locking: fewer than 60 dates is not locked; |ρ| ≥ 0.95 with the VWAP deviation is not locked for direction;
  - `read_points` raises after 2026-08-31.
- [ ] RED; implement; GREEN.

### Task 2: Outcomes in both scales

**Interfaces:** `outcomes(row, candles, horizon) -> {"R_em", "R_pct", "X_em", "X_pct"}` or None.

- [ ] Tests:
  - the start bar's extreme high is **not** in X;
  - a bar labelled end (11:35) is not in the 60-minute window;
  - R uses the close of the end − 5 bar;
  - EM_H uses the window's H;
  - the percent scale has no VIX;
  - the X maximum is over both sides.
- [ ] RED; implement; GREEN.

### Task 3: Statistics and classification

**Interfaces:**
- `ranks(values)`;
- `spearman(x, y) -> float | None`;
- `partial_spearman(x, y, z) -> float | None`;
- `bootstrap(day_cells, draws, rng)`;
- `classify(stats) -> (result, detail)`;
- `redundancy(...)`.

- [ ] Tests:
  - average ranks for ties;
  - a constant input gives None;
  - partial Spearman on a constructed case: y = x + z with independent noise gives a partial on x close to the
    expected value, and x = z gives None;
  - bootstrap discards resamples with an undefined cell, and more than 5 % gives INSUFFICIENT;
  - every row of the classification order, with fixed inputs: CANDIDATE; REVERSED needing P; SCALE-RELATED naming
    the raw ρ̄ or the raw partial as the failed part; WEAK; NONE; INSUFFICIENT for an undefined locked cell;
  - the VWAP row has no partial conditions.
- [ ] RED; implement; GREEN.

### Task 4: analyse, checks, render and the CLI

- [ ] Tests:
  - the preview computes no outcome (`outcomes` patched to raise), reports the base sample, the alignment
    exclusions, the locked cells and common dates, and TICK coverage;
  - the locked cells are identical in the preview and the scoring;
  - a reference-dated row never reaches `outcomes`;
  - the read guards on candles and points;
  - the CLI exit codes 0, 1 and 2, and `--help` gives 0.
- [ ] RED; implement; GREEN; the full Python suite passes.
- [ ] Real data, preview only.
- [ ] Independent review, then report the preview counts to the user.

### Task 5 (after the user's commit): the official run

- [ ] Score once, save the unedited output as `research/M002/result-<commit>.md`, write the analysis (findings,
  evidence, limitations, rejected hypotheses), add a lessons entry, update the index, and reassess M003 and the
  simplified-strategy decision. No threshold is changed after the run.
