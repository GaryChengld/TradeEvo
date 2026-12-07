# M021 — Rapid Loss Development & Stop Overshoot: research design (dual baseline)

- **Status: revision 1, FROZEN (2026-12-07) for continuous execution under the Standard Research Execution Protocol.**
  Revision 0 (a draft of the same day) is replaced; its questions are kept. Frozen **before** any M021 coverage or
  M021 outcome was read. Every definition below is final; a change is a scientific-definition change and a STOP.
- **Authorization (user, 2026-12-07):** implementation, synthetic tests, provenance verification, outcome-free coverage,
  diagnostic analysis and the Final Research Report, continuously. **Not authorized:** a closing commit, push, any
  backtest or scoring against criteria, any change to a strategy, the engine, the collector, the pricing simulator or
  a formal record, a new strategy, sealed data, paper trading.
- **Character.** Diagnostic research on opened data, not a strategy-improvement experiment: no new stop rule, no
  parameter change, no candidate, no adoption decision. Findings are observations; none is a rule.
- **Standing statements:** BACKUP NOT AVAILABLE. v25 UNVALIDATED (Development Baseline, ledger D-001). Cumulative
  overfitting risk. Shared-data statistical dependence. Option prices are simulator model prices, not fills. Observational,
  not causal.

## 1. Objective and the four questions it separates

For **Official Baseline v3** and **Development Baseline v25** (ADD ±500) separately and together: how quick losses form,
how stop overshoot arises, and in which market conditions. The study separates risks that are:
1. **common** to both versions; 2. **alleviated** by the ADD threshold change; 3. **new** in v25 (including
replacement entries); 4. present in both and not addressed by either.

## 2. Frozen inputs (no new backtest, no new data, no sealed data)

| Input | Identity |
|---|---|
| E022 r3 bindings | `E022/phase2-r3/bindings.json`, SHA-256 `9e4bb7e2a7838bede19f66ac78bbcb69696a6512a6fa8510c6cd3a062e3c48b3` |
| E022 r3 storage manifest | `E022/phase2-r3-storage.json`, SHA-256 `6fb9d14a77bce59358bc5b0a54e2545ffd8100f208864114e0bb62efd3b05f59` |
| v3 run records (4 cells) | the pinned runs named in the bindings (`v3Runs`), full SHA-256 from the bindings |
| v25 run records (4 cells) | E022 arm E runs under `E022/phase2-r3/cand/run-E-<cell>/`, full SHA-256 from the r3 storage manifest |
| E022 score / descriptive records | `E022/phase3/score.json` `44fc33f7…`, `descriptive.json` `9bf46e89…` (cross-checks only) |
| Raw data | the 148 files 2026-04-01..2026-11-24, overall hash `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`; **verified, not parsed** (the run records already carry every fact used) |
| Valid days | 146 (development 95, reference 51), list hash `02bd591a…`, from E008's frozen manifest |
| Pricing cells | base `a1.0-b1.0` (primary); sensitivity `a0.6-b0.6`, `a0.6-b1.0`, `a1.0-b0.6` |

Order: **verify provenance → parse → analyze.** Raw files are opened only by name in the frozen range (never a later
file). Any mismatch, unreadable record or unexpected format is a STOP. The path-level fields (step marks, step SPX/VIX)
exist only in the base cell's run (trace on); the three other cells have trade-level records only. This is a fact of the
frozen records, stated here before coverage; path questions for the three cells are `UNANSWERABLE` by design.

## 3. Trade identity and the comparison

**Identity key:** (date, side, shortStrike, longStrike, entryTime). Per valid day, v3 trade A (or none) and v25 trade B
(or none) are classified **once, by the key only**:

| Class | Rule |
|---|---|
| `NO_TRADE_BOTH` | neither |
| `COMMON_IDENTITY` | A and B have the same key |
| `NO_TRADE_AFTER_REMOVAL` | A only (v25 no trade that day) |
| `NEW_AFTER_NO_TRADE` | B only |
| `ENTRY_TIME_CHANGE` | same side, same strikes, different entry time |
| `SAME_SIDE_REPLACEMENT` | same side, different strikes (any entry time) |
| `OPPOSITE_SIDE_REPLACEMENT` | different sides |

Removed identities = A in the last four removed classes; new identities = B in the replacement classes and
`NEW_AFTER_NO_TRADE`. **A vanished identity is never read as a risk that is resolved.**

**Consistency gate (STOP):** for every `COMMON_IDENTITY` day, in every cell, `entryFill`, `exitFill`, `exitTime`,
`exitReason` and `netPnl` of A and B must be equal (exact JSON values). A difference is an unexplained inconsistency.

## 4. Frozen measures

All money is USD per one-lot spread (x100 of the price quantity). Exact decimal arithmetic (`Fraction` on the JSON
decimal text); equality tolerance for cross-checks 1e-6 USD.

**4.1 Stops.** `STOP_LOSS` exits. **Rapid stop:** a `STOP_LOSS` with `holdMinutes <= 5` (5-minute) or `<= 10`
(10-minute): the existing formal definition. Rates are reported on both denominators (all trades; all stop trades)
and per valid day.

**4.2 Overshoot (E008/E022 definition).** Gross stop overshoot of a stop trade =
`max(0, (exitFill - slippage) - stopLossMultiple * entryFill) * 100`, with `slippage` and `stopLossMultiple` from the
run's own settings (equal to the bound configuration's). Reported: total; per stop; per trade; per valid day.

**4.3 Loss decomposition of a stop trade (exact identity).**
`-netPnl = T + O + S + K`, with `T = (stopLossMultiple - 1) * entryFill * 100` (theoretical threshold loss, before exit
slippage), `O` the gross overshoot, `S = slippage * 100` (execution slippage at the exit), `K` the commission term
(0 when `commission = 0`, which holds in all four cells; any other value is a STOP). A stop trade with
`|residual| > 1e-6` is a STOP (frozen mechanism mismatch). "Observed model-based loss" is `-netPnl`.

**4.4 Worst losses.** Worst single loss; sum of the worst 5 and worst 10 trade P&L values (P&L, ascending).

**4.5 Path measures (base cell, trace rows after entry up to and including the exit row of the same date).**
- *Loss path:* model mark per step; mark-implied unrealized P&L `(entryFill - mark_t) * 100` (before exit slippage).
- *Mark identity check:* the exit row's mark plus `slippage` equals `exitFill` within 1e-9; otherwise the trade's path
  is `UNANSWERABLE` and counted.
- *One-step stop:* a stop whose exit row is the first step after entry. *Steps in loss before exit:* number of steps with
  mark above the entry model price. *Final-step share:* `(markExit - markPrev) / (markExit - entryPrice)` where `markPrev`
  is the previous step's mark (the entry model price at the first step); reported when the denominator is positive.
- *Adverse SPX movement:* CALL `spx_t - spxAtEntry`, PUT `spxAtEntry - spx_t`, from the step facts; value at the exit
  step and the maximum before and at exit. *VIX movement:* `vix_t - vixAtEntry`, at the exit step and its maximum.
- No order inside a 5-minute bar is inferred and no fill at the stop level is assumed; marks are model prices.

**4.6 Entry-time information (known at entry):** entry time; `minutesToClose`; SPX; VIX; `entryEmPts`; initial short
strike distance `|shortStrike - spxAtEntry|` and its ratio to `entryEmPts`; ADD value; rule results; scores; side.

**4.7 Fixed groupings (not searched, not tuned).**
- *Entry-time bands:* [10:00,11:00), [11:00,12:00), [12:00,13:00), [13:00,14:00), [14:00,15:00]. The after-14:00 band is a
  fixed diagnostic group; M018 is **not** retested and no cutoff is searched.
- *Distance / expected move bands:* [0,0.5), [0.5,1.0), [1.0,1.5), [1.5, +inf).
- *ADD strength S* (CALL `-ADD`, PUT `+ADD`, entry-time ADD): `S<=0`, (0,150], (150,300], (300,500], (500,1000],
  `>1000` (the E022 frozen groups; ±1000 is not tested; no gate is derived).
- *Trade outcome groups for contrasts:* `RAPID_STOP` (stop, hold <= 10), `OTHER_STOP`, `TAKE_PROFIT`; any other exit
  reason is reported by count (none expected).
- *Entry-time rule combination:* the sorted names of the rules with result `TRUE` that belong to the trade's side
  (names with the side prefix) plus `positive-gamma`; counts and sums per combination.
- *Months:* calendar months of the trade date; sides CALL / PUT.

**4.8 ADD-binding (two separate labels, never inherited).** A trade is decision-binding **under its own version's
rules** if its side's ADD rule is `TRUE` and (side score - 1) is below `scoreThreshold` (weight 1; v3's 57 of 111 is
checked against the E022 frozen value, a STOP if different). v25's label is computed from v25's own entry rule
results. For a v25 trade the v3 label is shown **only** for `COMMON_IDENTITY` days (the same trade), side by side;
replacement trades carry the removed v3 trade's label in a separate field and no label is copied.

## 5. Daily risk-event comparison (all 146 valid days; no-trade day = 0 P&L)

Per day and version: stop (bool), rapid-5, rapid-10, overshoot USD, observed loss USD (`max(0, -netPnl)`).
- **Presence class** for stop / rapid-5 / rapid-10: `COMMON` (both), `ALLEVIATED` (v3 only), `NEW` (v25 only), `NONE`.
- **Magnitude class** for overshoot and observed loss: `COMMON_REDUCED`, `COMMON_INCREASED`, `COMMON_EQUAL` (event in
  both, by exact comparison), `ALLEVIATED` (v3 only), `NEW` (v25 only), `NONE`. Paired difference `v25 - v3` per day,
  totals and means. **Presence, disappearance and magnitude change are recorded separately;** no severity threshold is
  searched. A cross-table of identity class x presence/magnitude class is reported, so a replaced trade with an equally
  severe loss is visible (it is `COMMON`, not `ALLEVIATED`).

## 6. Analyses and outputs

1. Population and risk tables for v3 and v25, per cell, for combined / development / reference, with sample size,
   denominator, missing count, economic result and risk result for every group of §4.7 and each of:
   all trades; all stops; rapid-5; rapid-10; overshoot; ADD-binding vs non-binding; ADD strength groups; entry-time
   rule combinations; entry-time bands; short-strike distance bands; month; side.
2. Overshoot panel (§4.2–4.4) with its decomposition and concentration (top-3 share, by month, by side).
3. Identity comparison (§3) and daily risk-event comparison (§5), per cell.
4. Path diagnosis (§4.5) for the base cell: contrasts `RAPID_STOP` / `OTHER_STOP` / `TAKE_PROFIT`, both versions.
5. Pricing sensitivity: all trade-level tables for the other three cells; path items `UNANSWERABLE` (reported with
   missing field, affected trade count, valid sample, distribution). The four cells are one market sample.
6. Missing-data report: fields absent from a record, affected counts, valid samples; interpolation is **not** used.
7. Answers to M21-A1…A10 (below) in the Final Research Report.

**Cross-checks (STOP on mismatch):** per version, base and each cell: trades, total net P&L, stop count, first5, first10,
gross overshoot, worst 5 and worst 10 against E022 `descriptive.json` (1e-6); v3 binding count 57; period sizes 146/95/51.

## 7. Questions the report must answer
A1 In which market state do rapid stops occur? A2 Are they concentrated in rule combinations or time bands? A3 Is the
initial short-strike distance observationally related to rapid loss, stops and overshoot? A4 Which risk events did v25
alleviate? A5 Which remain in both? A6 Does v25 create new risk, especially replacement-entry risk? A7 What are the
observable components of gross overshoot and how does it form? A8 Is risk concentrated in few trades, months or one side?
A9 Are the diagnostic conclusions consistent across the four pricing cells? A10 Which important questions cannot be
answered from the data? Then future research directions only: no new stop rule, parameter or threshold is designed.

## 8. Execution record (continuous; each phase leaves its own record)

1. Implementation `scripts/m021-rapid-loss.py` and synthetic tests `scripts/test_m021_rapid_loss.py` (no real data).
2. Provenance verification (`provenance.json`), then coverage (field presence only, `coverage.json`), then analysis
   (`diagnostic.json`, `summary.json`), `runtime.json`, create-only storage manifest with SHA-256 for every output,
   storage verification, Final Research Report. Outputs in `sharedData/ODTE-SPX/backtest-results/M021/`
   (create-only, UTF-8, LF, no BOM); a new file per run.
3. **Code identity:** no implementation commit is authorized, so the code is bound by file SHA-256 values recorded in
   `provenance.json` and `runtime.json` (SREP §7), not by a clean-clone commit; the engine is not run. This is a disclosed
   limitation.
4. **STOP** on: integrity failure; provenance mismatch; an unexpected implementation defect; a scientific-definition
   change; unauthorized data access; a frozen-configuration mismatch; a scope expansion; missing data that makes the
   primary study impossible. A local gap is marked `UNANSWERABLE` by the rule above and does not change a definition.
5. Not done in this phase: a closing commit, M021 analysis id and index closing, any Development Baseline change.

## 9. Limitations
Same opened history as E003–E022; small groups (rapid stops are few) are described with counts and are never inferred
from; model prices, not fills; 5-minute granularity hides intra-bar paths; path data only in the base cell;
observational contrasts are not causal; v25 findings are not evidence of its edge; cells are not independent samples.

## 10. Changes from revision 0 (user decisions of 2026-12-07)
Identity classes expanded to seven (§3); daily risk-event comparison added (§5); loss decomposition and the
consistency gate added; the 14:00+ band is a fixed diagnostic group with no M018 retest; missing path data is
`UNANSWERABLE` with no interpolation or rerun; ADD-binding labels computed per version and never inherited; execution is
continuous under the SREP; no closing commit.
