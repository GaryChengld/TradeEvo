# M003 / E015 Cross-Market Non-Confirmation Veto Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build E015 (config version 15: v3 plus two −10 side-veto rules) and the script that checks the E015 and
v3 backtests and scores them. The script checks entry identity day by day before it reads any P&L, then reports
the three-way decomposition, the metrics in four fixed pricing cells, criteria 1–7 and a verdict.

**Architecture:**
- **Configuration only.** No engine change: the veto is two `All` / `Compare` score rules on existing facts, with
  −10 points.
- **Java side:** one config test pins the E015 file.
- **Python side:** one script, `scripts/e015-cross-divergence.py`, in three stages. A later stage runs only if the
  earlier one passed:
  1. preview: entry-time values from the v3 trace, no run of E015;
  2. identity: entry identity of the two traced base-cell runs, no P&L field read;
  3. scoring: P&L, decomposition, criteria and verdict.
- Execution: inline (B), then one independent whole-change review. Task 4 waits for the user's commit.

**Tech Stack:** Java 25, Maven Wrapper, JUnit 5 / AssertJ (config test); Python 3.12 standard library (script).

**Spec:** `strategies/odte-spx-credit-spread/research/M003-dynamic-behaviour.md` (revision 1, approved for an
implementation plan 2026-12-02).

## Global Constraints

- **Never commit** until the user asks.
- **Build:** set `JAVA_HOME` to `C:\Program Files\Java\jdk-25.0.4.1`, then build with `./mvnw`.
- **Development dates only.** The reference period and the data after 2026-11-24 stay sealed.
  - **D015 baseline** (historical, full period): the preview and the reconciliation use only its records dated
    2026-04-01..2026-08-31 (`m001.dev_run`).
  - **The 8 new runs:** each uses `--from 2026-04-01 --to 2026-08-31`. The script refuses any new run whose
    period is not exactly that range.
- **E015 config:** `experiments/E015/odte-spx-credit-spread-v15.json` is v3 with these changes only:
  - `version` 15;
  - the rule `put-cross-divergence`: `All` of `Compare vixChange15mPct > 0` and `Compare addChange15m < 0`, with
    action `SCORE_PUT`;
  - the rule `call-cross-divergence`: `All` of `Compare vixChange15mPct < 0` and `Compare addChange15m > 0`, with
    action `SCORE_CALL`;
  - `points` −10 for each of the two rules;
  - `onUnknown` left at its default.
- **Pricing cells:** (entryMultiplier, markMultiplier) ∈ {(1, 1), (0.6, 0.6), (0.6, 1.0), (1.0, 0.6)}. (1, 1) is
  the identity run, which has no `priceScenario` and has trace on.
  - The v3 cells reuse `experiments/E004/a0.6-b0.6.json`, `a0.6-b1.0.json` and `a1.0-b0.6.json`. They differ from v3
    only in `trace` and `priceScenario` (checked by the script).
  - The E015 cells are `experiments/E015/v15-a0.6-b0.6.json`, `v15-a0.6-b1.0.json` and `v15-a1.0-b0.6.json`.
- **Runs:** 8 in total (v3 and E015, each in 4 cells), from one clean commit, each exactly once. The two (1, 1)
  runs have trace on and serve as the identity runs; the v3 one is the control.
- **CLI output of the backtests goes to a file**, unread, because it prints P&L. Only the result JSON paths are
  taken from it.
- **Stage order (user, 2026-12-02): check the day-by-day entry identity before reading P&L.**
  - The preview writes its day-by-day entry identities (date, time, side, strikes, or no trade) to a JSON file
    next to its counts. The scoring run reads that file.
  - The script first checks the E015 (1, 1) run against the preview, trade by trade. It then checks every other
    cell against its own (1, 1) run.
  - The identity stage works on trade records cut down to identity fields (date, entryTime, side, strikes).
  - The scoring stage starts only if every identity check passes.
  - If one fails, the script exits 1 and prints no P&L.
- **Expectation (spec, from the trace replay):**
  - 69 E015 trades;
  - 7 changed days, all delayed by 5–20 minutes, 5 on the same side and 2 on the other side;
  - 0 added, 0 earlier, 0 tie breaks.

  A difference is an identity failure and stops the work for investigation.
- **Criteria 1–7, the minimum of 5 changed days and the verdict rules:** exactly as in the spec. The exact
  fractions use cross-multiplication. Day P&L is 0 for a day without a trade. Unresolved trades are listed and
  block criterion 6. A missing 60-minute observation on a changed-day trade blocks criterion 7.

## Review Focus

- **No P&L field reaches the identity stage.** The test hands the identity stage trades whose P&L keys raise when
  read.
- **The decomposition arm "v3 − vetoed".** It removes exactly the v3 trades whose entry step the veto hits, and
  replaces none of them. It is built from the v3 run of the same cell.
- **Tie breaks.** A day where v3 was `TIED_SCORES` before its entry and E015 enters earlier is a tie break, not a
  delay.
- **The changed-day definition** is entry identity (time, side, strikes, or trade against no trade), not a P&L
  difference.
- **Cell matching.** Each cell run matches its own identity run on entry identity.

---

### Task 1: E015 configs and the config test

**Files:**
- `experiments/E015/odte-spx-credit-spread-v15.json`;
- `experiments/E015/v15-a0.6-b0.6.json`, `v15-a0.6-b1.0.json`, `v15-a1.0-b0.6.json`;
- `experiments/E015/README.md` (run commands);
- a Java test next to the existing strategy tests in `tradeevo-app`.

- [ ] Write the test first:
  - the E015 file validates;
  - it differs from v3 only in `version`, the two rules and their points;
  - at a synthetic step with `vixChange15mPct` 0.5 and `addChange15m` −100, the put score is the v3 score minus 10;
  - with `vixChange15mPct` missing and `addChange15m` −100, there is no veto;
  - each cell file differs from the base E015 only in `trace` and `priceScenario`.
- [ ] RED; add the configs; GREEN; run the full Maven build.

### Task 2: Preview stage (entry-time only)

**Interfaces:**
- `veto(side, facts) -> bool`, using strict inequalities; a missing value gives False;
- `replay_day(rows) -> entry | None`: replays one day's v3 trace with the vetoed side's score lowered by 10, using
  the same order of entry checks as v3 (window, data, gates, threshold, tie, price);
- `preview(control) -> counts`.

- [ ] Tests:
  - the strict inequalities;
  - a missing value gives no veto;
  - a vetoed step falls through to a later step;
  - the other side passing at the same step is taken;
  - a tied step turned into an entry is counted as a tie break;
  - the replay of an unvetoed day equals the v3 trade.
- [ ] RED; implement; GREEN.
- [ ] **Real data:** `--preview --control <D015 baseline>`, development dates only. It prints counts only:
  - vetoed v3 entry steps;
  - changed days by class;
  - tie breaks;
  - availability at 10:00.

  Expected: 69 / 7 (5 same side, 2 other side) / 0 / 86 of 95.

### Task 3: Identity and scoring stages, render, CLI

**Interfaces:**
- `identity(control, candidate) -> (checks, days)`, which reads identity fields only;
- `arms(control_cell, candidate_cell, vetoed_dates)` builds v3, v3 − vetoed and E015;
- `metrics(trades)` gives net P&L, trades, win rate, average win and loss, expectancy, profit factor, maximum
  drawdown, maximum losing streak, exits by reason and per side;
- `criteria(...)`;
- `verdict(...)`.

- [ ] Tests:
  - an identity mismatch with the expectation exits 1 and prints no P&L, and P&L keys are never read;
  - a cell run that differs from its identity run fails;
  - a config that differs in a non-allowed key fails;
  - a run past 2026-08-31 fails;
  - v3 − vetoed removes exactly the vetoed trades;
  - day P&L is 0 without a trade, and an unresolved trade is listed and blocks criterion 6;
  - a missing 60-minute observation on a changed trade blocks criterion 7;
  - each verdict row (PENDING_VALIDATION, REJECTED, INCONCLUSIVE, INSUFFICIENT) with fixed inputs;
  - the exit codes 0, 1 and 2.
- [ ] RED; implement; GREEN; the full Python suite passes.
- [ ] Independent review of Tasks 1–3, then report the preview counts to the user.

### Task 4 (after the user's commit): the runs and the result

- [ ] Build from the clean commit, then make the 8 development runs. The tree must be empty before and after.
- [ ] Run the script once with all 8 files.
  - Identity is checked first; if it fails, stop and report without reading P&L.
  - Save the unedited output as `experiments/E015/result-<commit>.md`.
- [ ] Write the analysis (A017) with the three-way decomposition, the criteria and the verdict. Add a lessons entry
  and update the index. Report to the user.
