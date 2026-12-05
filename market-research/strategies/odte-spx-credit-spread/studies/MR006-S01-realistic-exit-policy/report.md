# MR006-S01 research report

The [preregistered specification](specification.md) was committed in `ee1658be4937a0b27f1b09f2f7bab586a905056e` before execution on 148 previously opened generated dates through November 24, 2026. The 10:00–12:00 ET morning entry window, both caps, frozen MR005 signals and unchanged production pricing were preserved. [Reviewed outputs and reproduction](README.md)

## Opportunity availability and turnover

Policy D increased the original-clock robust count by **229 versus A**, from 2,061 to 2,290 on the same 21,312 eligible directional spread entries. It had **114 fewer** robust entries than the deduplicated union of the two original policies. The original union is a two-policy availability reference. It can count an entry as robust when either exit qualifies.

| Original VIX clock, primary interval | Baseline assessable | Baseline favorable rate | Robust among paired | Stable zones | Days robust / stable | Days with two non-overlapping |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · 50% target, 60 min, 13:00 | 19,592 | 47.6% | 2,061 / 19,584 | 185 | 138 / 112 | 106 |
| B · 70% target, 60 min, 13:00 | 19,581 | 46.5% | 2,007 / 19,577 | 179 | 137 / 110 | 101 |
| C · 70% target, no hold limit, 13:00 | 19,263 | 48.2% | 2,116 / 19,215 | 196 | 142 / 119 | 59 |
| D · 70% target, strict stop, no hold limit, 15:00 | 19,355 | 49.9% | 2,290 / 19,250 | 216 | 141 / 119 | 65 |
| Legacy · 75% target, 120 min, 13:00 | 19,298 | 47.6% | 2,079 / 19,287 | 189 | 141 / 112 | 48 |

Against A, D retained 1,800 original robust candidates, lost 261 (13 became unassessable), and added 490. Against both original policies at deduplicated side/spread/time level, D retained 2,102 of 2,404, lost 302 (14 unassessable), and added 188. It shared at least one stable constituent with 197 of the 217 original consolidated zones. Policy D can therefore change which hypotheses are selected even when aggregate zone counts are similar.

In the original-clock 10:00–11:00 core, D raised robust counts from 1,067 to 1,139 versus A (10.93% to 11.89% on paired support) and raised stable zones from 89 to 105. Core-only non-overlap fell from 21 dates to nine. Over the full morning, two-opportunity days fell from 106 to 65, because longer positions consumed entry capacity. Median first robust time remained 10:10:10 ET. Median first stable time overall moved from 10:35:10 to 10:30:10. The delayed VIX clock told the same broad story, with 2,040 robust under A and 2,314 under D, 182 and 211 stable zones, and 102 and 68 two-opportunity days. All day counts use 148 opened dates. The external tables also separate put and call, assessability, payoff, MAE, MFE, holding time and observed strike penetration.

## Controlled policy effects

The table uses the designated E01 d10w10 book, original VIX clock, up to two trades. P&L is the subtotal of assessed modeled trades. Same-entry comparisons below use the original A entry timestamps and strikes and require both compared outcomes to resolve.

| Policy | Baseline entries / unresolved | Baseline P&L / PF | Conservative entries / unresolved | Conservative P&L / PF |
| --- | ---: | ---: | ---: | ---: |
| A | 156 / 0 | −$2,603 / 0.77 | 177 / 0 | −$23,228 / 0.13 |
| B | 155 / 0 | −$2,236 / 0.80 | 177 / 0 | −$23,441 / 0.13 |
| C | 129 / 3 | −$1,460 / 0.89 | 154 / 3 | −$18,374 / 0.24 |
| D | 129 / 1 | +$3,322 / 1.24 | 154 / 2 | −$16,928 / 0.34 |
| Legacy | 119 / 2 | −$1,354 / 0.88 | 133 / 3 | −$17,026 / 0.23 |

- **70% target, B versus A.** Baseline P&L improved $367 chronologically and $678 on the same 156 entries. The baseline target count fell from 35 to 14, with the average win/loss ratio rising from 0.64 to 0.66. Paired daily improvement was +$2.48 with a 95% block interval of −$2.02 to +$7.37. Conservative P&L fell $213 chronologically and $43 on fixed entries. The higher target alone gave mixed payoff evidence.
- **Remove the hold limit, C versus B.** Baseline subtotal improved $775 with 26 fewer admissions. The same-entry change was +$1,062 on 153 jointly assessed entries. Paired daily baseline change was +$5.82 [−$10.15, +$21.06]. Conservative performance improved $5,067 chronologically and $1,422 at fixed entries, although the book still lost substantially. The one-trade baseline and conservative subtotals improved $605 and $885, with intervals crossing zero. Removal materially changed exposure and the ability to place a second order.
- **Extend the deadline, D-inclusive versus C.** Morning entries were identical for this contrast. The baseline two-trade subtotal improved $4,782 chronologically, with paired daily change +$30.39 [+$9.79, +$50.97], and +$4,996 across 152 jointly assessed A-anchored entries. The conservative changes were +$1,446 chronologically and +$1,688 on 172 jointly assessed fixed entries. Its paired daily interval crossed zero. The analogous chronological one-trade subtotal changes were +$3,866 baseline and +$662 conservative.
- **Strict versus inclusive.** The original gross comparator includes equality. The new D stop strictly requires `D > 2*C` and the target requires `D <= 0.30*C`. None of the 21,312 candidate entries in each of the four clock/price combinations produced a differing event or assessment between D and its inclusive audit. No inclusive D stop executed at exact equality. All same-entry and chronological deltas were zero. A synthetic equality test demonstrates a case where the two policies diverge.

The fixed-entry results are per-entry counterfactuals. The chronological results reflect observed event availability, non-overlap, daily caps and re-arming. The tables also provide unresolved bounds and leave unresolved days outside paired daily contrasts. None of the policies was selected from these observed outcomes.

## Payoff, signal capture and robustness

Among all original-clock baseline assessable candidate outcomes, median modeled net P&L rose from $18 under A to $103 under D, median marked MAE from $50 to $94, median MFE from $55 to $111, and median hold from 60 to 115 minutes. Observable short-strike breach rose from 5,980/19,592 (30.5%) to 9,159/19,285 (47.5%) on available support. Among robust-paired candidates, median baseline net P&L rose from $114 to $147 and hold from 30 to 70 minutes. Put robust counts increased from 1,056 to 1,225 and call counts from 1,005 to 1,065. Stable zones rose from 102 to 127 for puts and 83 to 89 for calls.

Call Consolidation raw cell precision rose from 226/2,052 (11.0%) to 253/2,041 (12.4%), and recall rose from 22.5% to 23.8%. Deduplicated directional timestamp precision rose from 90/684 (13.2%) to 107/681 (15.7%). Captured robust dates rose from 45 to 52. Conditioned lift over time/configuration references decreased from +6.41 to +5.93 percentage points, and was +4.90 points for D on the delayed clock. Actual original-clock baseline entries in the designated two-trade book had lower cell precision (13.5% to 11.8%) and recall (5.9% to 4.0%). Longer positions reduced admission even as more raw alerts coincided with robust labels.

| E01 d10w10 | A, one trade | D, one trade | A, up to two | D, up to two |
| --- | ---: | ---: | ---: | ---: |
| Original clock, baseline | −$1,651 | +$3,277 | −$2,603 | +$3,322 |
| Original clock, conservative | −$15,195 | −$13,803 | −$23,228 | −$16,928 |
| 15-minute clock, baseline | See book table | +$4,228 | See book table | +$4,555 |
| 15-minute clock, conservative | See book table | −$12,411 | See book table | −$15,241 |

In the original-clock two-trade comparison, average win roughly doubled from $100 to $202 and average loss from $157 to $322. The win/loss ratio moved from 0.64 to 0.63, while the win rate rose from 54.5% to 66.4% against a D empirical break-even rate of 61.5%. The conservative D book won 36.2% against a 62.6% break-even rate. Original-clock two-trade D unresolved-exit bounds were approximately +$2,600 to +$3,600 baseline and −$18,436 to −$16,436 conservative. D versus A improved paired baseline daily P&L by $40.05 [+$12.44, +$65.43] on 147 jointly resolved dates. D versus its own time-only control yielded +$24.50/day [−$18.50, +$67.59], leaving that advantage uncertain. Intervals reflect a trading-day block resample of the opened archive.

All three E01 configurations had positive D baseline subtotals and negative D conservative subtotals under both clocks and both caps. For original-clock baseline two-trade variants, E02 worsened from −$1,270 to −$1,800. E03 worsened from −$1,284 to −$5,699 and retained negative conditioned lift (−7.77 percentage points under D). Its MR005 verdict remains limited to a low-prevalence comparison. E04 unconditional one-slot and two-slot delays moved from −$1,813 and −$1,620 under A to +$4,472 and +$3,446 under D. Persistence-required variants went from +$108 and +$1,008 to +$3,638 and +$2,274. All four original-clock conservative E04 two-trade books remained negative. The original-clock call time-only two-trade total improved from −$7,767 to −$605 baseline and from −$45,935 to −$35,741 conservative. Each variant has independent admissions. [Full book and signal tables](README.md#reviewed-artifacts)

## Afternoon exposure

The original-clock E01 d10w10 two-trade D books show how the later deadline changes exposure.

| Afternoon measure | Baseline | Conservative |
| --- | ---: | ---: |
| Positions entered | 129 | 154 |
| Still open at 12:00 / 13:00 / 14:00 ET | 97 / 65 / 39 | 79 / 42 / 25 |
| Reached 15:00 liquidation proxy / unresolved there | 18 / 1 | 12 / 2 |
| After-13:00 mark change support | 62 | 38 |
| Gross incremental gains / losses after 13:00 | +$6,919 / −$2,513 | +$3,432 / −$2,175 |
| Net mark change on that support | +$4,407 | +$1,257 |
| Stops after 13:00 / after 14:00 | 10 / 3 | 8 / 3 |
| After-13:00 bar short-strike breach / observed positions | 27 / 64 | 9 / 41 |
| Additional marked MAE, median / 95th percentile | $0 / $122 (20) | $0 / $124 (19) |
| Adverse excursion from afternoon checkpoint, median | $26 (20) | $44 (19) |
| Median spread Gamma at 13:00 / 14:00 / 15:00 proxy, USD per SPX point squared | −0.39 / −0.71 / −1.24 | −0.55 / −0.85 / −1.78 |

The after-13:00 change uses the scheduled 12:55:10 ET checkpoint and a resolved subsequent exit. Additional MAE requires a complete scheduled mark path. Gamma uses a ±1 SPX point centered difference, fixed strikes and contemporaneous scenario pricing, with support of 62/38/18 baseline and 39/25/11 conservative across the three checkpoints. Missing marks and bar breaches retain separate denominators. Forced liquidation uses the 14:55:10 mark on the regular grid. A mark that first becomes available at 15:00:10 is ineligible. Missing liquidation proxies remain unresolved. OHLC excursions and modeled marks leave actual fills and intrabar ordering unknown.

Compared with A, the designated original-clock two-trade baseline book doubled median hold from 60 to 120 minutes. Median MAE rose from $65 to $151, the MAE 95th percentile from $336 to $362, and stop exits from 12 to 41. Median stop overshoot fell from $29 to $26 while its 95th percentile rose from $170 to $176. Maximum assessed chronological drawdown fell from $3,736 to $2,227. Conservative median MAE rose from $198 to $227 and stops rose from 78 to 92, while drawdown fell from $23,228 to $17,166. Effects differed across signals. For E03, two-trade baseline drawdown widened from $3,343 to $7,164.

## Decision, validation and limits

Use D as the primary user-defined policy for later authorized option-based Track B studies. Retain A and the 75% legacy policy as comparisons, along with both clocks and pricing stresses. D improved modeled baseline availability and the focal chronology relative to A. The original legacy union remained broader and results remained sensitive to stress. The 70% target alone showed mixed changes. The later deadline accounted for most of the focal baseline improvement and added afternoon exposure. These exploratory comparisons on the opened dates preserve the MR005 verdicts.

All 64 Track B tests passed, covering expiration, missing and late marks, strict stop equality, target boundaries, adverse ordering, Gamma, bounded pricing and position blocking. Independently checked full per-day replay fingerprints, gross and net arithmetic, caps, overlap and cutoffs. Three rerun dates matched byte for byte after decompression. A and the 75% legacy policy reconciled to their archived candidates and ledgers. The full artifact set includes 127,872 candidate-policy records, 1,584 independent chronological books, 226,799 modeled book trades, 245,628 fixed-entry comparison records and five charts. Repeated variants reuse the same market paths and are analyzed separately.

All dollars use modeled marks and frozen fill assumptions. The VIX delay is hypothetical because original indicator receipt times are unavailable. Gamma and deadline marks are model estimates. Missing exit marks reduce assessed coverage. Displayed drawdowns use assessed marks and close events. The holdout remains sealed and MR007 awaits separate authorization. [Run IDs, output files and reproduction](README.md)
