# MR002 design

## Scope and clocks

MR002 uses the audited MR001 generated daily profiles and candidate datasets. There was no separate corrected MR002 source available at study start. Use actual modeled available-at seconds on the local ET clock for both entry and exit. Segment boundaries and cumulative cutoffs are half-open. The opening segment is included. Study labels use hindsight and describe candidate opportunity, with no rule inference or parameter search.

A source bar labeled 09:35 completes at 09:40. A matching indicator is modeled available about ten seconds after its nominal label. The expected first admissible valuation is 09:35:10 if the 09:30 source candle exists. The 09:35 first-candle fallback permits 09:40:10 at the earliest with valid VIX. The terminal intrinsic mark follows the original MR001 convention.

## Cases and liquidation

| Case | Entry cutoff, exclusive ET | Exit deadline ET | Scheduled liquidation observation |
| --- | --- | --- | --- |
| A | 12:00 | MR001 policies | Original outcomes |
| B | 12:00 | 13:00 | 12:55:10 |
| C | 12:30 | 14:00 | 13:55:10 |
| D | 14:00 | 14:00 | 13:55:10 |
| E | Full session | MR001 policies | Original outcomes |

Capped cases re-evaluate the fixed exit rules in chronological order. If a position is still open at the scheduled liquidation observation and a price is available, use that mark and record the deadline exit. An already observable target, stop, ambiguous event or time exit remains in effect. The scheduled observation takes precedence over a coincident fixed trigger, consistent with the original timed-exit convention. A position without its required mark or sufficient observable holding interval is unassessable unless it has an earlier valid policy exit. No subsequent price or carry-forward of an earlier observation is used to fill a missing scheduled mark. The oracle's search is capped at the same allowed observation time, with no requirement to settle on that mark.

Uncapped outcomes and baseline paths come directly from MR001. Its output did not retain the IV-perturbed paths or intrabar debit proxies. The replay rebuilds these up to the deadline from the audited archived profiles with the existing production calculator and checks every reconstructed baseline prefix against the original stored path. Cases C and D share the valuation replay. Exact strike, VIX, expiry, slippage, cost and quality assumptions are inherited from MR001. The five scenarios and provisional opportunity gate remain frozen.

## Coverage, concentration, and risk

Baseline rates use assessable cells. Robust rates use cells jointly assessable in baseline and conservative assumptions. Robust qualification requires both scenarios to be favorable for the same entry, spread and policy. Day-level results use all 145 analyzable opened days, and report the three unassessable profiles separately. Lack of observed opportunity is flagged as insufficient for an absence finding when some scheduled morning timestamps lack any assessable cell, or any jointly assessable cell for robust coverage. Unknown intrabar event ordering remains unassessable for qualification. First-event clocks deduplicate configurations and policies at each date, mode, direction and timestamp. The report counts days containing any qualifying entry separately from stable windows. See the [MR001 gate and pricing design](../MR001-opportunity-discovery/design.md).

Within a direction and exit mode, consolidate adjoining eligible entries when a common spread/policy cohort supports both neighboring marks. Merge overlapping compatible cohorts through shared timestamps. Preserve singleton zones, continuous robust-core intervals, and constituent references. Keep zone counts separate from individual cohort windows and split the per-segment counts at segment boundaries.

Case E fixed-outcome risk comparisons use morning entries before 12:00 and late entries from 14:00. Express MAE and P&L per spread in USD and across defined risk normalizations. Use observed SPX closes between entry and exit for breach and minimum signed strike distance. Five-minute debit changes use consecutive valid marks through each hold. Compare pooled results and strata by direction, spread, policy and realized holding-time band. A paired-strata diagnostic uses cells with at least 20 outcomes in each time period and weights the cell medians equally. Entry-time pricing shocks reprice both unchanged strikes at adverse moves of 5, 10 and 20 SPX points, holding VIX, time and the existing pricing model fixed. Short-spread Gamma is a central finite difference at plus/minus 5 points, measured in USD per SPX point squared. The extra friction diagnostic doubles fees and slippage at the same baseline exit, so it isolates fill-cost impact without introducing a new optimized exit policy.

## Descriptive selection

Use Scenario B fixed exits to combine morning entry and an early exit deadline. Both selectors admit robust candidates and can choose at most one representative from any zone. Two selections must have disjoint holding periods even if baseline and conservative exit times differ. Earliest-first ranks by entry then earliest joint completion. Quality-first ranks by worst-scenario marked MAE relative to credit, then best lower-scenario return on risk, then robust-zone stability and earlier completion. Report both per-trade and per-day modeled summaries, including zero selection days. These are retrospective descriptions of the filtered opportunity universe.
