# IR012-X: exploratory economic specification (IRACS-ECONOMIC-0.2)

Status: **FROZEN** by the owner's order "IR014-A: Final Calculation Corrections and Economic Run" (2026-12-13), which accepts the engine and clarifications C1 to C6 at reviewed commit `7d949cec1b3d776ce89094206ea487c08ca67f0d` and adds corrections E1 to E5 (section S16). Version 0.2 = version 0.1 plus S16 and the matching edits in S2, S9, S10 and S11. No rule, scenario, threshold or variant changed. The implementation commit that runs it is recorded in the run manifest.
Label on every result: **EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.**
Basis: the owner's acceptance of the [economic backtest plan](../IR012-IR014-economic-path/economic-backtest-plan.md) (commit `3e234f6`), decisions D1 to D5, and the IR014 split. Valuation and construction rules come from the proposed IRACS-VALUATION-0.3 and IRACS-CONSTRUCTION-0.3 ([valuation amendment 001](../../specifications/valuation-amendment-001.md), [002](../../specifications/valuation-amendment-002.md), [construction amendment 002](../../specifications/construction-amendment-002.md)). Nothing here changes an S4 decision, verdict, threshold or protocol text.

The code that implements this is `src/python/iracs/economic.py` (rules and metrics), `economic_run.py` (inputs and assembly), `tools/ir014a_economic.py` (runner) and `EconomicMarkCli.java` (pricing adapter). Section numbers S1 to S15 are cited in the code. Hand-calculated tests: `tests/test_ir014a_economic.py`.

## S1. Scope

One exploratory, model-priced research backtest of the registered S4 policies on the 148 registered dates (2026-04-01 to 2026-11-24). It measures dollars on a modeled one-lot 10-point credit spread. It does not confirm S4, does not test tradability and does not reverse any S4 verdict. Variants, in this order everywhere: **V00, V01, V03, V06, V11, V17, V21**. **V01 (fixed 10:00 entry) is the benchmark.** No variant is added, dropped, tuned or re-selected.

## S2. Inputs and frozen identities

| Input | Identity |
|---|---|
| Entry decisions `(action, clock, side, supported)` | S3-C `RUN-006` `decision-seal.json`, sha256 `da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154`. The runner refuses a different file |
| Entry geometry (strikes, raw credit `r`) | Sealed PKC-C-S2-001, contract PRIMARY (final seal `131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9`). `r` is `normalizedCredit`; a decision joins on `(day, clock, side)` |
| Pricer and configuration | Existing `ZeroDteOptionPricer` and `config/pricing-models.json`, sha256 `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce` (LF line endings; the runner normalizes CRLF and refuses a different file) |
| Later bars | The day files of the 148 registered dates only, through the bar completing 15:50. A date after 2026-11-24 raises an error and is never opened |
| Calendar | The decision seal's 148 dates, in order. They must equal `config/authorized-calendar.json` (sha256 `f3744cefd4e64643c9729ce58dd0df54da84062cc8e4fbbe4306436a3f830e75`) exactly (S16, E4) |

## S3. Scenarios (unchanged from the owner's decision P5)

| | Baseline (primary) | Conservative (stress) |
|---|---|---|
| Entry credit `C` | `r - 0.025` | `0.8 r - 0.05` |
| Exit debit `D(m)` | `clamp(m + 0.025, 0, 10)` | `clamp(1.2 m + 0.05, 0, 10)` |
| Round-trip fee | $2 | $4 |

`m` is the normalized raw spread value (S4). A scenario with `C <= 0` or `C >= 10` cannot be entered: the date is recorded `NOT_EXECUTABLE` with zero P&L. (With the sealed geometry this does not occur: the smallest raw credit is 0.1044.) No minimum credit and no premium-deviation cap (D1, D2). Both scenarios run on every trade. Neither is a market price.

## S4. Entry and marks

- Entry uses the sealed decision and the sealed geometry for that `(day, clock, side)`. If the decision is ENTER but the geometry is not `VALID` (for example `UNKNOWN / NO_VIX`), the date is `NOT_EXECUTABLE`, stays in every table with zero P&L, and is never replaced by another clock or side.
- A mark exists at label `u` (5-minute grid, `u > entry`) when the bar completing `u` and the VIX row of the same time are both `AVAILABLE` under the registered observation rules (`iracs.data`). Its inputs are that bar's close and that VIX value. The mark is the existing pricer's value of the short leg minus the long leg at time `u`.
- Normalization (valuation amendment 002): within 1e-12 of 0 or 10 becomes 0 or 10; below -1e-12 or above 10 + 1e-12 is `INVALID`; otherwise it is used as is. A leg that fails to price gives `PRICING_ERROR`. `UNKNOWN`, `PRICING_ERROR` and `INVALID` marks are never used for a trigger or a fill.
- No exit test at the entry bar. The first test is `T + 5`.

## S5. Exit rules and the deadline

At each usable mark in time order, with `D` the scenario's adjusted debit: stop if `D >= 2.00 C`; else take profit if `D <= 0.30 C`; else, at the 15:45 mark, close at the deadline. Stop and target are inclusive with a tolerance of 1e-12 option points. Priority at one mark: stop, then target, then deadline. The fill is the debit of the triggering mark (zero delay). A stop is a trigger, not a price: the loss can exceed the credit and is limited by the clamp at 10. The primary run never reads a mark after the 15:45 bar.

## S6. Delayed-fill sensitivity (D4)

Same triggers as S5, same marks. The fill is the debit of the mark **one bar after** the trigger. This includes the deadline: a stop or target at 15:40 fills at 15:45, and anything triggered at 15:45 (including the deadline close) fills at the **15:50** mark. The 15:50 bar is before the 16:00 close and is read only by this sensitivity. The deadline itself is not changed; the sensitivity measures fill latency. If the fill mark is missing or unusable, the trade is `UNRESOLVED` with reason `DELAY_FILL_UNAVAILABLE`. The engine never skips ahead to a later bar and never reuses the trigger mark's price. The delayed results are reported next to the zero-delay results and are not blended into them.

## S7. Gaps

A clock after entry with no usable mark is counted as a gap and is not tested. Nothing is carried forward, interpolated or repaired. A trade that exits on an observed mark after one or more gaps is **resolved on that mark** and is flagged `gaps_before_exit > 0`; the report gives the number of such trades and their P&L so the effect of possible hidden triggers can be seen. A gap-exposed trade is not dropped or relabeled.

## S8. Unresolved trades and their P&L bounds

A trade is `UNRESOLVED` when it has no trigger and the 15:45 mark is unusable (`DEADLINE_MARK_UNAVAILABLE`), or in the delayed sensitivity when the fill mark is unusable (`DELAY_FILL_UNAVAILABLE`). No stale, interpolated, intrinsic or settlement price is used. The contractual bounds on net dollars, for one lot, include the scenario adjustments and the fee:

- lowest: `(C - 10) x 100 - fee`, because the adjusted debit never exceeds 10;
- highest: `(C - D(0)) x 100 - fee`, because the adjusted debit is never below `D(0)`, the scenario's debit at a raw value of 0.

| | Baseline | Conservative |
|---|---|---|
| `D(0)` | 0.025 | 0.05 |
| Lowest | `(C - 10) x 100 - 2` | `(C - 10) x 100 - 4` |
| Highest | `(C - 0.025) x 100 - 2` | `(C - 0.05) x 100 - 4` |
| Example `r = 0.50` | `C = 0.475`: **-954.50** to **+43.00** | `C = 0.35`: **-969.00** to **+26.00** |

Clarification C1 (see S15): amendment 001 proposed a highest bound of `C x 100 - fee`. This specification uses the adjusted-debit floor, which is exact and tighter by `D(0) x 100` ($2.50 and $5.00). Every resolved trade lies inside its bounds (tested).

## S9. Unresolved trades in economic statistics

Never imputed and never excluded. Every metric is computed twice and reported side by side:

- **ADVERSE**: each unresolved trade at its lowest bound;
- **FAVOURABLE**: each unresolved trade at its highest bound.

The count of unresolved trades is the first number in every table. When there are none, the two treatments coincide exactly. For a difference A minus B, the lower value pairs A adverse with B favourable and the upper value pairs A favourable with B adverse, as S4 treated unknowns. The bootstrap is run on each bound series; there are no PASS or FAIL labels.

Clarification (E5): the treatments are **contractual bounds only for quantities that are linear in the trades**: total net P&L, mean per date, mean per trade, return on capital at risk, the total difference A minus B, and the net of gap-exposed trades. Every other figure (win rate, profit factor, Sharpe, drawdown and its duration, median, best and worst trade, streaks, standard deviation, bootstrap intervals) is a **scenario result** under the adverse or the favourable treatment and is **not a guaranteed bound** on the true value; a hand-worked example is in the tests (Sharpe).

## S10. Populations and standard metrics

- **Full calendar (primary):** all 148 dates for every variant. A date with no trade (decision NO_TRADE, or ENTER not executable) is a zero in the daily series and is counted by reason.
- **Common support (secondary):** for a pair A and B, the dates on which both are `supported` in the sealed decisions (SD-EST-6, SD-EST-10). The set comes from decisions only, never from P&L. Reported for each variant against V01 and for the registered PCMP pairs V03/V11, V06/V03, V17/V03, V21/V03.

Per variant, scenario, fill rule, population and treatment (for a common-support population, **both policies of the pair** are reported on the identical dates, S16 E2): dates, trades, dates without a trade by reason, unresolved count, total net, mean net per calendar date and per trade, median, win rate, average win and loss, profit factor, best and worst trade, daily standard deviation, daily Sharpe (and its 252-day scaling, labelled descriptive), maximum drawdown in dollars, longest time below the running peak (dates), longest losing streak (trades), capital at risk (sum of `(10 - C) x 100`) and return on it, exit counts (stop, target, deadline, unresolved), mean holding minutes, gap counts, clamp counts, and the market/adjustment/fee decomposition of S12. A per-trade file carries every trade's fields so any number can be re-derived by hand.

## S11. Differences and the descriptive bootstrap (D5)

For A against B on a population: total and mean difference per date, low and high (S9). A moving-block bootstrap of the mean difference (overlapping blocks of length 5, and 10 as a sensitivity; 10,000 draws; fixed seed **20261214**; blocks truncated to the series length) gives the 2.5th and 97.5th percentiles. It is skipped (None) when there are fewer than two blocks of dates. These are descriptive. They are not tests, carry no verdict label and do not feed any selection.

## S12. Mechanical stress effects versus market losses

Every resolved trade splits exactly: `net = market + scenario adjustments - fee`, where `market = (r - m_fill) x 100` is the model P&L with no scenario price adjustments and `scenario adjustments = (C - r) x 100 - (D - m_fill) x 100` (including any clamp). Totals of the three parts are reported per variant and population. Every stop is classified:

| Class | Meaning |
|---|---|
| `MECHANICAL_UNCHANGED_VALUE` | the stop is already met at an unchanged raw value (`D(r) >= 2C`: Baseline `r <= 0.075`, Conservative `r <= 0.375`); no market move is needed |
| `ADJUSTMENT_ASSISTED` | not mechanical, but the adjustment-free stop (`m >= 2r`) is not met; the scenario adjustments made the difference |
| `MARKET` | the adjustment-free stop (`m >= 2r`) is also met |

Also reported for every trade: `stop_at_unchanged_value` and `target_structurally_impossible` (Baseline `r < 13/120`, Conservative `r < 13/48`), known at entry from `r` alone. A target that is met always implies the adjustment-free target, so only stops are classified. The Conservative result is read together with this split.

## S13. Look-ahead and selection controls

- Decisions and geometry are sealed and unchanged; they are read before any P&L exists, and no policy sees a mark.
- A mark at `u` uses the bar completing at `u` and the VIX at `u`, nothing later. Marks after 15:45 are used only by S6.
- The variant list, scenarios, thresholds, seed, draws, blocks and report layout are fixed here. No result changes any of them. One run, new output directory, no overwrite, no retry without approval.
- The 20 dates with recorded real positions are not treated differently. Dates after 2026-11-24 are never opened.
- V21 is evaluated with the same treatment as every variant and is not ranked first or favoured.

## S14. Out of scope

Production Java strategy and the liquidation contract (IR013); Python/Java parity and the production-equivalent backtest (IR014-B); any new variant, threshold, filter or optimization; market-price validation; position sizing; compounding; tax; margin.

## S15. Clarifications for the calculation-correctness review

| ID | Clarification (owner request) | Rule adopted |
|---|---|---|
| C1 | Adjusted debit limits and unresolved bounds | S8. Bounds use the clamp at 10 and the floor `D(0)`, with fee. Departs from amendment 001's proposed highest bound by `D(0) x 100` |
| C2 | Delayed fills at missing bars and at the deadline | S6. Fill at the next bar, exactly; missing means `UNRESOLVED`; the deadline close fills at 15:50 in the sensitivity only |
| C3 | Unresolved trades in statistics | S9. Both treatments, never imputed or excluded, count shown first |
| C4 | Mechanical stress versus market losses | S12. Exact three-part split and a three-class stop classification |
| C5 | Gap-exposed trades (left open by amendment 001) | S7. Resolved on the observed mark, flagged, counted and reported |
| C6 | Scenario credit not positive | S3. `NOT_EXECUTABLE`, zero P&L, recorded (does not occur in the sealed geometry) |

## S16. Final corrections E1 to E5 (owner order of 2026-12-13)

| ID | Correction | Rule adopted |
|---|---|---|
| E1 | Drawdown duration | Equality with the running peak ends a drawdown. A date counts as "below the peak" only if cumulative P&L is strictly below it. Tests: flat equity, a series that sits on the peak, recovery exactly to the peak, a run still open at the end, two runs |
| E2 | Common support | For each pair (every variant against V01, and V03/V11, V06/V03, V17/V03, V21/V03) the results hold both policies' complete metrics, under both treatments, on the identical dates where both are `supported` in the sealed decisions (`common_support` in `results.json`). V00 is supported on no date, so its common populations are empty and are reported as empty |
| E3 | Reporting | Adverse and favourable treatments in every table; monthly and PCS/CCS breakdowns per variant, scenario and fill (`breakdowns`; dates with no trade or no executable trade form `NO_TRADE_DATE`, so the groups partition the calendar); paired differences with bootstrap intervals (blocks 5 and 10); `daily.jsonl` with the net P&L and the cumulative P&L (both treatments) of every variant, scenario, fill and calendar date, including no-trade, not-executable and unresolved dates; `trades.jsonl` with every trade. **Intrabar diagnostic: DEFERRED.** It needs a second pricing pass at each bar's high and low, is diagnostic only, and would not change any trigger, fill or number here; the deferral is stated in `results.json` and `report.md` |
| E4 | Reproducibility | The output directory is created first, so a name that is not available fails before any calculation; a failure after that writes `FAILED.json` and is not retried. Registered identities checked before pricing: the decision seal sha256; the authorized calendar file hash and the exact 148 dates; one decision per registered variant and date, valid actions, and the registered ENTER and supported counts (V00 0/0, V01 132/132, V03 67/79, V06 74/79, V11 51/84, V17 67/79, V21 77/79); the geometry's final seal `131c1144...2ab9` (manifest hash, records hash, exactly the 148 PRIMARY days, one published record set per day in either sealed layout with matching identity, manifest, marker and rows hashes, 24 clocks x 2 sides per day, 7,104 rows); a raw day file for every registered date. The pricer is checked by repricing every executable entry's two legs and comparing them with the sealed geometry's own premiums and spot; any difference stops the run before any result. The manifest records the input hashes, the repository commit (the run refuses a tree with uncommitted tracked changes), the pricer and adapter source and class hashes, the Java version, the entry-reprice result and the sha256 of every output file |
| E5 | Unresolved treatments | Total P&L has contractual bounds. Nonlinear metrics are scenario results, not guaranteed bounds (S9) |

Authorization for the run: the owner's order permits reading SPX and VIX bars for repricing over the 148 registered dates only, and one exploratory historical run of V00, V01, V03, V06, V11, V17 and V21, with both scenarios, zero-delay and one-bar-delay fills, on the full calendar and on common support. No automatic retry. No date after 2026-11-24 is opened.
