# MR017 Put displacement chronological signal experiment

## Verdict

**Not Practically Supported.** The first observable 30-minute Put adverse displacement ≥10 bp improved modeled results against availability-matched Time-only on the reused archive. The designated Baseline book still lost $1,070.83 on known outcomes and averaged −$8.85 per resolved trade. Even the contractual upper bound on its absolute schedule was −$162.95. The primary paired interval crossed zero and the unresolved-payoff lower bound was below the $15 practical threshold. The preregistered adverse-tail gate and all support and opportunity-coverage gates passed. The frozen candidate was evaluated on previously opened dates, with approximate model marks and no evidence of executable profitability or independent validation. [Verdict and negative findings](verdict.md)

## Dataset, availability and selection

The archive contains 148 scheduled sessions from April 1 through November 24, 2026. MR017 reconciled 3,552 market decision marks, all 21,312 Policy D candidates, 4,251 MR015 windows and 567 inherited robust zones. The MR016 causal feature exactly matched seven completed and already available SPX closes at each supported decision. There were 3,327 known 30-minute marks (93.7%); 15-minute history covered all 3,552 marks and was used only for descriptive early-history diagnostics. Availability at 10:00:10 was 0 dates, at 10:05:10 71 dates, and at 10:10:10 all 148. The 225 unsupported decisions are fully explained by those two early slots.

E01 recorded 837 qualifying marks (25.2% of supported marks) and 264 origins on 131 dates, including 38 left-censored origins. The 264 origin attempts partitioned into 124 admissions, 124 later origins blocked by the daily cap and 16 unavailable quotes before admission. Seventeen dates had no signal and seven had origins but no admissible quote. The rule admitted on 83.8% of the schedule and 94.7% of dates with an origin. It retained the first admissible origin; no later mark in the same episode could replace an unavailable origin. All six E01 spread/pricing books used the same 124 decision timestamps, with exact IDs remaining configuration-specific.

Control A attempted the first causally eligible quote with the same 30-minute history, admitted on 144 dates and left four known no-trade dates. Its quote-eligible clock was 10:05:10 at the earliest and 10:15:10 at the latest, with median 10:10:10. E01 admissions ranged from 10:05:10 to 11:50:10, with median 10:25:10. Control B had 20 known warm-up dates, 20 dates with no supported historical template origin, and 108 armed dates. Sixty-five had an eligible clock/range attempt and 63 admitted. Its median entry was 10:20:10. The causal stage precedes the output join and records prices solely as entry feasibility.

## Designated performance

The table uses d10w10 Baseline, one admission per date, original clock, frozen Policy D. Win, stop and target rates use resolved trades. Known modeled P&L excludes unresolved results. Drawdowns and losing streaks describe the known outcomes in chronological order with gaps at unresolved positions.

| Book | Admitted / resolved / unresolved | Known modeled P&L | Resolved expectancy | Win rate | Stop rate | Target rate | Profit factor | Known drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Control A | 144 / 142 / 2 | −$5,408.24 | −$38.09 | 54.9% | 44.4% | 48.6% | 0.74 | $7,334.03 |
| Control B | 63 / 63 / 0 | −$729.10 | −$11.57 | 58.7% | 38.1% | 52.4% | 0.91 | $2,612.20 |
| E01 | 124 / 121 / 3 | −$1,070.83 | −$8.85 | 59.5% | 35.5% | 52.9% | 0.93 | $4,228.68 |

E01 resolved 72 winners and 49 losers. Its realized win rate of 59.5% was below the modeled break-even win rate of 61.3%. The maximum known E01 loss was −$721.32, and its longest known losing streak was five, the same length as both references. Deadline-liquidation rates were 11.6% E01, 7.0% A and 9.5% B. Median adjusted entry credit was 2.75 option points for E01 versus 2.83 for A and 2.79 for B; median actual short distance was 12.69 SPX points for E01 and A and 12.89 for B. Retained archived position-window strike penetration was 67/121 E01, 88/142 A and 38/63 B. Full book and payoff distributions are exported.

## Schedule-wide comparison and Control B audit

E01 vs A produced a known subtotal advantage of **$4,337.41**, or **+$29.31 per scheduled session** as an incomplete contribution. The resolved daily-pair estimate was **+$29.47** on 144 scheduled dates (95% five-session block CI −$1.36 to +$61.68). There were 121 jointly resolved traded dates, four unresolved daily comparisons, and 148 scheduled dates. One shared unresolved entry yields a known zero relative difference by identity without entering the jointly resolved count. Applying the inherited contractual payoff bounds to unresolved admissions gives a full-schedule relative range of **+$10.53 to +$44.31 per session**. The lower bound is below $15, the paired interval crosses zero, and absolute modeled expectancy is negative. E01's known contribution per scheduled session was −$7.24, versus −$36.54 for A. The absolute E01 schedule bounds were −$3,162.95 to −$162.95 in total.

Control B uses the preceding 20 authorized sessions and an outcome-free deterministic template, with contemporaneous clock and range eligibility. It cleared its secondary support gates (145 resolved daily pairs, 57 jointly resolved traded dates). E01 minus B was **−$4.65** per complete-case session (95% CI −$40.70 to +$28.43), with a known contribution of −$2.31 per scheduled session and a full-schedule range of −$16.44 to +$3.83. Outside B's warm-up, the estimate was −$6.11 (95% CI −$39.38 to +$26.23, 127 resolved pairs), with a full-schedule range of −$8.59 to −$0.77 across 128 scheduled dates. Template selection uses no current-day outcome; the control is a lower-frequency clock/range reference with its own date and time composition.

## Date, timing and frequency

| Primary A comparison | Dates | E01 minus A known contribution |
| --- | ---: | ---: |
| Same timestamp, both resolved | 34 | $0.00 |
| Different timestamps, both resolved | 87 | +$7,136.49 |
| Reference alone, resolved | 19 | −$2,892.46 |
| E01 alone, resolved | 0 | $0.00 |
| Neither admitted | 4 | $0.00 |
| Unresolved comparison | 4 | +$93.38 incomplete |

On the 87 shared dates with different admission times, E01 entered a median 30 minutes later and had 3.48 bp less observed 30-minute adverse movement on average. A won on 17 of the 19 resolved dates E01 skipped and lost on two. The improvement over Time-only therefore came from the different shared-date entries. Trading fewer days reduced exposure while costing profitable reference days.

In 20,000 without-replacement draws matching 121 resolved trades, the Control A median known P&L was −$4,620.90 (unstratified) and −$4,750.12 (matched by period). E01's −$1,070.83 was above roughly 99.9% of draws in either diagnostic, making the simple trade-count explanation inadequate. These are retrospective draws. Control B's 63 resolved trades cannot support a size-matched 121-trade draw without replacement. The common-date and paired references remain separate diagnostics.

## Observed underlying risk and tails

| d10w10 Baseline admits | 30m mean adverse bp | Median | p75 | p90 | p95 | Maximum | >20 points | >30 points | Strike penetration |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:|
| Control A | 15.91 | 11.18 | 22.63 | 34.47 | 52.99 | 88.52 | 17.4% | 8.3% | 34.0% |
| Control B | 14.05 | 9.47 | 19.26 | 34.77 | 45.04 | 66.26 | 15.9% | 6.3% | 31.7% |
| E01 | 14.69 | 9.95 | 21.14 | 32.96 | 48.20 | 68.04 | 16.9% | 8.9% | 30.6% |

On 124 common A-admitted dates, E01 reduced adverse excursion by 2.36 bp (95% CI −4.50 to −0.03), smaller than MR016's 5 bp reference. The p95 difference was −4.78 bp with a −2.42 pp change in strict >20-point exceedance, so the overall tail gate passed. July–September's common-date p95 was nevertheless 10.04 bp higher, and the all-admission >30-point rate was slightly higher. Against B, the common-date mean difference was +0.33 bp (95% CI −2.15 to +2.99) and p95 +1.75 bp. The worst observed continuation at an E01 admission was June 10, with 68.04 bp of adverse excursion and a modeled −$370.93 stop. June 17 had the largest modeled loss despite a different price-path rank. Fixed path horizons estimate market exposure after admission regardless of exit timing. The separate variable deadline duration, observed strike clearance and realized trade-window penetration are retained.

## Opportunity capture

| d10w10 Baseline | Favorable precision | Profitable precision | Robust precision | Stable robust precision | Opportunity-date capture | Favorable-window recall | Stable-zone recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 66/142 | 78/142 | 21/140 | 17/140 | 66/119 | 66/268 | 17/125 |
| B | 29/63 | 37/63 | 13/63 | 9/63 | 29/119 | 29/268 | 9/125 |
| E01 | 61/121 | 72/121 | 15/121 | 9/121 | 61/119 | 61/268 | 9/125 |

E01 captured 41.2% of all scheduled dates and 51.3% of known favorable dates. It had higher favorable precision than A, with lower favorable-date capture, robust precision and stable-zone recall. At most one exact favorable window per date implies an upper bound of 119/268 (44.4%) windows. The analogous stable-zone bound is 76/125 (60.8%). The stable-zone denominator uses inherited stable zones with at least one d10w10 member. Scenario profitability and the original Baseline favorable classification use separate assessments.

E01 entered within 61 windows, before the first favorable window on 30 dates, between windows on four dates and after the final favorable window on six. Among the 34 outside-window entries with a later favorable window, the existing admission consumed the cap. Twelve admitted dates had no observed favorable window and 11 had insufficient window assessment. In 207 uncaptured favorable windows, the exclusive primary reasons were 115 below threshold, 41 qualifying inside an earlier episode without an in-window origin, 39 cap-blocked qualifying origins and 12 wholly lacking 30-minute history. Other causes can overlap at individual marks. There were 59 early favorable marks with unavailable history in uncaptured windows; 40 windows began at such a mark and 12 were entirely blocked. Among 58 uncaptured favorable dates, the first-window reasons were 21 below threshold, 24 without an origin in that window, eight entirely history-blocked and five cap-blocked. Earlier 15-minute values were compared descriptively.

## Chronology, concentration and sensitivity

| Period | E01 admissions / unresolved | Known E01 P&L | E01 minus A complete-case dollars/day |
| --- | ---: | ---: | ---: |
| April–June | 42 / 2 | +$2.99 | +$19.57 |
| July–September | 55 / 0 | −$1,011.37 | +$45.52 |
| October–November | 27 / 1 | −$62.44 | +$14.16 |

The relative A advantage persisted outside October–November (+$33.33 per resolved scheduled pair), while E01's absolute known loss excluding those months was −$1,008.38. September contributed the largest monthly relative improvement (+$111.21 daily against A); July was the largest absolute loss (−$2,086.86). The core window captured 52 favorable dates from 103 admissions with known −$1.48. This is descriptive and keeps entries from 11:00 onward in every designated result. Top 1/3/5/10 winning dates contributed $284/$781/$1,261/$2,394, or 2.0%/5.6%/9.1%/17.2% of gross winnings. All one-date deletions left net payoff negative, spanning −$1,355.04 to −$349.51. The charts preserve both the strongest contributor and failures.

| E01 spread | Baseline known P&L | Baseline resolved expectancy | Baseline complete-case advantage vs A | Conservative known P&L | Conservative complete-case advantage vs A |
| --- | ---: | ---: | ---: | ---: | ---: |
| d10w10 | −$1,070.83 | −$8.85 | +$29.47/day | −$13,501.40 | +$23.42/day |
| d10w5 | −$894.59 | −$7.39 | +$17.72/day | −$8,005.73 | +$14.51/day |
| d20w10 | +$1,428.99 | +$11.81 | +$24.18/day | −$8,095.43 | +$19.85/day |

The d20w10 absolute Baseline schedule bounds span −$870.58 to +$2,129.42. The secondary spread does not change the primary conclusion. The same 124 original d10w10 entries were admitted under both prices, with 121 jointly resolved. Conservative reduced mean P&L by $97.84 on the paired entries and increased stop frequency by 22.3 pp on that support. Compared with B in d10w10 Conservative, E01's complete-case estimate fell to −$44.32/day (95% CI −$72.93 to −$15.41). The accepted approximate 20% engineering tolerance does not measure actual quote error, and Conservative represents a joint adverse price and cost stress. The full context, spread, entry-credit, realized strike, exit and period diagnostics appear in the external dataset. No subgroup was used to change eligibility.

## Next research question

If separately authorized, diagnose why the first qualifying **shared-date** entry reduces losses relative to early Time-only while realized win/loss asymmetry leaves absolute expectancy negative against the clock/range reference. Reuse the existing ledgers and observe adverse move timing versus Policy D stop behavior; this question requires no expansion to additional entry filters. Track A's Expected Move normalization, delta-based strikes, score interactions and lifecycle differ from the standalone fixed-distance Policy D experiment. Treat the risk observation as a future comparison question, without transferring an entry rule or changing earlier verdicts.

External payoff run `20261205T232715Z-066932252d` contains the full [schemas](artifact-schema.md), all 148 dated charts and deterministic positive, negative, missing and contradictory cases. The [validation record](verification.md) documents exact source boundaries and both stage reproductions.
