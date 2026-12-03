# M005 / E017 validation on the reference period: design

- Status: **DRAFT design, revision 1** after the first review (2026-12-03: framework kept; five points revised
  before implementation and the reference runs are approved). Nothing is run, and no reference-period data has
  been read for it.
- From: the user's decision on A019 (2026-12-03).
  - Approve A019. E017 (v17) stays PENDING_VALIDATION, and v3 stays the official baseline.
  - Open the reference period 2026-09-01..11-24 for E017 validation, with every rule, parameter, strike selection,
    exit and the simulated pricing frozen first.
  - Use the same four pricing cells and eight criteria, with any sample-size adjustment fixed before the run.
  - Report the development, reference and combined periods separately.
  - Investigate whether the gain comes from trend continuation or from earlier entry timing, keeping earlier entries,
    side switches and added trades apart.
  - Keep the data after 2026-11-24 sealed. No v17 optimization and no v18.
- Category: VALIDATION

## 1. What is frozen

Everything that decides a trade is fixed at commit `5413f53`. Since then nothing has changed in
`tradeevo-app/src/main`, in `odte-spx-credit-spread.json` (v3), in `experiments/E017/` (v17 and its cells) or in the
E004 v3 cells. This was checked with `git diff 5413f53 HEAD`.

**The freeze check before the run** (`git diff 5413f53 <run commit>` must be empty) also covers:
- `tradeevo-core/src/main`, because the rule comparison (Compare, All, BigDecimal values) lives in core;
- the build configuration: every `pom.xml`, `.mvn/` and `mvnw`.

| Item | Frozen as |
|---|---|
| v3 | `odte-spx-credit-spread.json` (version 3) |
| E017 | `experiments/E017/odte-spx-credit-spread-v17.json` and its three cells |
| v3 cells | `experiments/E004/a0.6-b0.6.json`, `a0.6-b1.0.json`, `a1.0-b0.6.json` |
| Engine | `tradeevo-core` and `tradeevo-app` at `5413f53`: rule evaluation, momentum facts, strike selection (delta 0.10, width 10), exits, pricing model; build configuration |
| Criteria | E017's 8 criteria and the priority verdict table (M005 design), with the reference adjustments in §4 |

- **The run checks the freeze:** the engine source (core and app), the build configuration and these config files
  must be unchanged from `5413f53` at the run commit.
- **Validation tooling only.** The new code is a validation script and its tests. They decide no trade.

## 2. Runs

- **8 runs over the whole frozen span,** `--from 2026-04-01 --to 2026-11-24`, from one clean commit: v3 and v17, each
  in the cells (entry, mark) (1, 1), (0.6, 0.6), (0.6, 1.0) and (1.0, 0.6).
  - The (1, 1) runs are traced.
  - The CLI output goes to log files and is not read.
- **Why one span, not two:**
  - the daily state resets and no position carries over to the next day, so a day's trades do not depend on
    earlier days. 15:45 is the planned exit time: a position may close later that day, or be recorded as
    unresolved;
  - one span gives the three periods from the same runs;
  - the development part can be checked against the development runs already scored.
- **Periods are cut by trade date:**
  - **development:** 2026-04-01..08-31;
  - **reference:** 2026-09-01..11-24;
  - **combined:** 2026-04-01..11-24.

  Drawdown and losing streaks are computed within each period, in date order.
- **All 8 runs must complete.** Each run's actual data dates (`dataDates`) must equal the D015 baseline's over the
  span. Closed days (holidays) and missing files are listed separately, from the manifests, and must be the same
  in every run and in D015.
- **Splitting by date is valid** because `BacktestReplay` starts every day flat. A position still open at the end
  of a day is settled that day or recorded as unresolved, so drawdown can be recomputed within each period.
- **Sealed:** no file dated after 2026-11-24 is read. The runs end on 11-24, and the script refuses any later date.

## 3. Order of checks (P&L only after the identity checks)

Stages run in order, and each runs only if the previous one passed:

1. **Runs:** the span is exactly 2026-04-01..11-24 (`dataDates`, trades, trace); one clean commit; equal data and
   pricing hashes; the configs equal the frozen files; at most one trade per date.
2. **Development reproduction, first layer (identity only):** on development dates, each of the 8 new runs has the
   same entry identities as the matching development run from `5413f53`. The second layer, P&L, comes in stage 6.
3. **Traces:**
   - **The v3 (1, 1) trace** is aligned with D015 on every step of the whole span, with no missing or extra step.
     v3 step parity holds on every step: decision, reason, side, candidate, candidates, scores, rule results, and
     every fact except the four momentum fields.
   - **The v17 (1, 1) trace** is aligned with D015 on every step up to and including 15:45 each day.
     - After 15:45 the engine keeps replaying while a position is open. A later legal v17 close can therefore
       change the tail steps relative to v3.
     - These tail steps are checked against v17's own trades instead: they exist only while v17 holds a position
       that day, and they stop at its exit.
     - A test covers this case.
   - **Fact parity:** the four momentum facts equal the exact-label candle preview, in presence and value, on
     every step of each run's own trace, including v17's tail steps.
   - **When the reference candles are read.** The backtests read the reference candles when they run. The
     validation script reads them for the first time here, through a guard that allows dates up to 2026-11-24.
4. **Reference preview:** the same three replays as for development (v3, removal only, v17) on the reference trace
   and candles.
   - **No expectation exists for the reference**, so the counts are recorded, not checked against a target.
   - **Stop and report:** the preview's counts and the day-by-day identities are written to a file and shown to the
     user **before stage 5**. No P&L has been read at that point.
   - **The approval is bound to the inputs.** The preview file records the SHA-256 of every input:
     - the 8 new runs (with their IDs);
     - the D015 baseline;
     - the 8 scored development runs (with their IDs);
     - every raw candle file the preview read.

     The approval names the preview file and its SHA-256.
   - **Before scoring reads any P&L field, it verifies three things:**
     - the approved preview file is the same file (same SHA-256);
     - every input listed in it is unchanged (same SHA-256);
     - the stage 5 identity checks have passed.
   - **If any input changed** between preview and scoring, the preview is resubmitted for approval.
5. **Entry identities:**
   - both (1, 1) runs equal the preview over the whole span;
   - each other cell equals its own (1, 1) run;
   - the v17 rule results agree with the facts.
6. **P&L reconciliations:**
   - **development reproduction, second layer:** on development dates, each run's trades equal the scored
     development runs, P&L included;
   - the v3 trades equal the D015 baseline's over the whole span, P&L included;
   - on the unchanged days, entry fill, exit time, exit reason and net P&L are equal in every cell;
7. **Scoring:** the criteria, the verdict, the three-period report and the timing investigation.

**This adds one user gate after stage 4.** The reference identity changes are new information, and the user sees
them before any P&L is read.

## 4. Criteria on the reference period (fixed before the run)

**The verdict uses the reference period only.** The development period selected the rule, so it is reported but not
judged again. The combined period is descriptive.

The eight criteria are E017's, applied to reference dates:

| # | Criterion (reference period) |
|---|---|
| 1 | Net P&L, base cell (1, 1): v17 > v3 |
| 2 | Net P&L ≥ v3 in at least 3 of the 4 cells; a cell with an unresolved trade in either run does not count |
| 3 | Profit factor, base cell: v17 ≥ v3 |
| 4 | Maximum drawdown, base cell: v17 ≤ v3 |
| 5 | Expectancy per resolved trade, base cell: v17 ≥ v3 |
| 6 | Trades within 80 %–120 % of v3's reference trades, the band computed from the run (5·n17 ≥ 4·n3 and 5·n17 ≤ 6·n3) |
| 7 | Changed days by entry identity, day P&L 0 without a trade, unresolved days listed and blocking; better than v3 on more days than worse |
| 8 | Near-strike rate at 60 min not higher than v3's; both denominators positive; a missing observation on a changed-day trade blocks it |

**Sample-size adjustments (fixed now):**
- **Changed days:** fewer than 5 gives INSUFFICIENT, as in development.
- **Base sample:** fewer than 20 v3 trades in the reference period also gives INSUFFICIENT. The reference period has
  about 59 trading days, against 95 in development.
- **Criterion 6:** the band is relative to v3's own reference count, 80 %–120 % with both bounds included.
- **20 v3 trades is the lowest evaluable sample, not evidence of power.** A pass still applies only to this
  reference period and the simulated pricing.
- **No other threshold is changed.**

**Verdict on the reference, in priority order (the first matching row decides):**

| Order | Condition | Verdict |
|---|---|---|
| 1 | Fewer than 5 changed days, or fewer than 20 v3 trades | INSUFFICIENT |
| 2 | All changed days resolved, **and** criterion 7 has more worse days than better | NOT VALIDATED |
| 3 | No unresolved trade in the base cell, **and** criterion 1 fails | NOT VALIDATED |
| 4 | Criteria 1–8 all pass | VALIDATED (reference) |
| 5 | Otherwise | INCONCLUSIVE |

- **VALIDATED (reference)** makes E017 eligible for the user's adoption decision. v3 stays the official baseline
  until the user decides, and the development and combined periods remain descriptive. The final check on the data after
  2026-11-24 stays the user's call, and that data stays sealed.
- **Unresolved trades** in the base cell make criteria 1, 3, 4 and 5 not evaluable, as in development.

## 5. Report

### 5.1 Three periods

For each period (development, reference, combined), arm (v3, v3 − changed, v17) and pricing cell:
- net P&L, profit factor, win rate;
- **average win / |average loss|**;
- expectancy per resolved trade;
- maximum drawdown;
- trades, trades per trading day, unresolved trades;
- exits by reason, and per side.

### 5.2 Change classes per period

For each period:
- **Classes:**
  - earlier same side, earlier other side;
  - **same time, other side**;
  - same time, same side, different strikes;
  - later same side, later other side;
  - added, removed.

  The entry identity is unchanged only when the time, side and strikes are all the same. Every other case is a
  changed day and enters the decomposition.
- **Per class:** days, removal contribution, addition contribution and their sum, in every cell.
- **Added trades:** listed, with their share of the period's total difference ("not applicable" when that is 0).
- **Daily table:** v3, removal-only and v17 identities, with side switches marked.

### 5.3 Continuation or earlier timing? (descriptive, fixed now, no pass/fail)

On each period's changed days, base cell:

1. **Shift size.** Day P&L difference (v17 − v3), grouped by the entry-time shift:
   - earlier by more than 60 minutes;
   - earlier by up to 60 minutes;
   - later;
   - added.

   Also grouped by whether v3's own entry was at or after 12:00.
2. **Strike distance, signed by side.**
   - The initial distance is (short strike − SPX at entry) for a CALL and (SPX at entry − short strike) for a
     PUT, each divided by that trade's own `entryEmPts`.
   - Paired differences are v17 minus v3, per class.
   - **Spearman correlation** between the distance difference and the day P&L difference. It uses only days where
     both runs entered, both distances are valid and both day P&L values are comparable (resolved). The sample
     size is reported, and the correlation is marked undefined when it cannot be computed.
   - **The distance is not only a timing effect.** It depends on the entry time, the side and the strike at once,
     so a wider distance is not attributed to timing alone.
3. **Continuation score at the entry step.** For each v17 entry on a changed day: was the continuation rule TRUE for
   the entered side at the entry step?
   - **TRUE** only says that side received the 2 points at that step. It does **not** show that the 2 points caused
     the entry.
   - **FALSE or UNKNOWN** says that side did not receive them (UNKNOWN scores no points).

   P&L differences are reported per group. The report may say in which shift groups and score groups the gains
   are concentrated. It does not say that the points caused them.
4. **Zero-shift changed days** ("same time, other side" and "same time, same side, different strikes") form their
   own descriptive group, apart from the shifted days.
5. **Reading:** the report states where the gains are concentrated:
   - by shift size;
   - by whether v3 entered after 12:00;
   - by distance difference;
   - by continuation-score group.

   It makes no causal claim. It does not separate continuation from timing.

### 5.4 Path guards per period

Near-strike at 60 minutes and in the money at the close, each with events, observable denominator and missing count.

## 6. Implementation (for the plan)

- **Script:** `scripts/e017-validation.py`. It reuses the E017 script's loader, replays, parity, identity,
  decomposition and criteria functions, with:
  - the guard date raised to 2026-11-24;
  - period cutting;
  - the reference verdict;
  - the development-reproduction check;
  - the stage-4 stop file;
  - §5.3.
- **Modes:**
  - `--preview-reference`: stages 1–4 on the runs and the candles, with no P&L; it writes the stop file;
  - `--score`: stages 5–7, only with a preview file the user has approved.
- **Tests** cover:
  - the v17 trace after 15:45 differing from v3 because of a later legal close: accepted when it matches v17's own
    position, and refused otherwise;
  - the preview approval bound to the file and run hashes: a changed run file or preview file stops scoring before
    any P&L field is read;
  - the "same time, other side" class;
  - the signed distance, and the Spearman correlation's sample and undefined cases;
  - the guard (2026-11-25 refused);
  - period cutting and per-period drawdown;
  - the development-reproduction check;
  - no P&L before stage 6;
  - the reference verdict rows, including the 20-trade minimum;
  - the win/loss ratio;
  - the §5.3 groupings.
- **No engine or config change.**

## 7. Limitations

- **One reference period of about 59 trading days.** A pass is still a small-sample result.
- **The reference period was seen before.** A005–A008 reported reference results for earlier experiments. It has
  not been used to design or tune E017, but it is not unseen data in the strict sense. The final validation reserve
  after 2026-11-24 stays sealed.
- **Simulated P&L,** with no option-quote API.
- **§5.3 is descriptive.** It cannot prove the mechanism.

## First review (2026-12-03) — findings and changes

| # | Point | Change |
|---|---|---|
| 1 | Full-span runs split by date kept | The freeze check also covers `tradeevo-core` and the build configuration; all 8 runs must complete; actual data dates equal D015's, with closed and missing days listed; two-layer development reproduction (identity, then P&L) |
| 2 | Trace alignment | v3 aligned with D015 on every step; v17 aligned up to 15:45 and checked against its own position afterwards; the four facts checked on every step of each run's own trace; a test for a later legal close |
| 3 | Verdict on the reference only | INSUFFICIENT below 5 changed days or 20 v3 trades; band 80–120 % inclusive; 20 is the lowest evaluable sample; development and combined are descriptive; v3 stays official |
| 4 | User gate after the preview (and second review: inputs bound) | The backtests read the reference candles first, and the script reads them at stage 3; the approval is bound to the preview file and the 8 run IDs by SHA-256; scoring checks them, and that the stage 5 identity checks passed, before reading P&L; changed inputs mean a new preview approval |
| 5 | Timing analysis stays descriptive | Distance signed by side over each trade's own `entryEmPts`, differences v17 − v3, Spearman on comparable days with n reported; a "same time, other side" class; a TRUE continuation score shows only that the side got the 2 points, with no causal claim |

## 8. Design calls for review

1. **8 runs over 04-01..11-24,** cut into periods by date, with a development-reproduction check against the scored
   development runs.
2. **The verdict is judged on the reference period only.** Development and combined are reported.
3. **Sample adjustments:** INSUFFICIENT also below 20 v3 reference trades; criterion 6's band is relative to v3's
   reference count; nothing else changes.
4. **A user gate after the reference preview** (identity counts only), before any P&L is read.
5. **The timing investigation (§5.3)** is descriptive and fixed now: shift size, strike distance, continuation-scored
   entries.
6. **The data after 2026-11-24 stays sealed;** no v17 change and no v18.

## Second review (2026-12-03) — approved for implementation

| # | Point | Change |
|---|---|---|
| 1 | §2 wording | 15:45 is the planned exit, not a guaranteed close; splitting by date rests on the daily state reset and no position carrying over |
| 2 | §5.3 wording | The claim that same-time entries give identical trades is removed; zero-shift changed days form their own group; an UNKNOWN rule result counts as no points |
| 3 | Inputs bound to the approval | The preview file fingerprints the 8 new runs, D015, the 8 scored development runs and every candle file it read; scoring checks all of them and the preview's SHA-256 before reading P&L; any change means a new preview and approval |
