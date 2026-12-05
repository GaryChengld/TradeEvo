# MR010 results — Market Context Signal Experiments

**The higher retrospective Call opportunity rate for ADD divergence did not translate into better chronological modeled performance.** At the preregistered `d10w10` spread and one-trade cap, ADD divergence earned about **$0.63 per assessed trade**, with a near-flat assessed P&L and slightly worse win rate, payoff and drawdown than ADD agreement. VIX contraction reduced observed adverse SPX excursion, while its chronological book lost modeled money. Adding ADD divergence to Call Consolidation produced the most promising descriptive result, but its paired improvement fell short of the practical target. No experiment earned the independent-validation verdict.

## Study and controls

The assigned scope was Call spreads, 10:00–12:00 ET, with 10:00–11:00 as core. Policy D targets 70% of entry credit, stops strictly beyond 100%, has no holding-duration cap and liquidates by 15:00 using the last eligible valuation. The original-clock Baseline and Conservative joint stress retain their inherited friction and pricing. Archived TradingView labels supply assumed availability. Completed histories and exact matches are required. The 148 opened sessions span April 1–November 24, 2026, and provide 3,552 timestamps and 10,656 Call candidate cells. The [reconciliation](mr009-reconciliation.md) preserves MR009 results and documents the untested joint ADD/TICK hypothesis, practical-threshold gap and lack of a separate pre-option MR009 result freeze.

Control A reproduced frozen `T-CALL-0`; Control B reproduced MR005 E01 Call Consolidation. Exact quote identity, decision disposition including zero trades, positions, exits and assessed payout matched **3,552 MR006-S01 control book-days** and **3,820 MR007 control position records**. The study ran 96 independent books across eight variants, three spreads, two pricing cases and two caps. Position counts overlap across variants. No signal used future outcome labels, and the options runner required the committed market-only receipt first. [Frozen specification](specification.md) · [Market-only receipt](market-freeze.json)

## Chronological performance and verdicts

Primary `d10w10`, one trade per day. USD per spread. Assessed P&L excludes unresolved exits. Genuine zero-trade dates are retained in daily comparisons. Parent references are included for comparison.

| Book | Baseline admits / unresolved | Win rate | Baseline expectancy / P&L | Baseline PF / drawdown | Conservative expectancy / P&L | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A · Time-only | 144 / 1 | 59.4% | −$9.15 / −$1,308 | 0.94 / $4,244 | −$153.97 / −$22,018 | Reference |
| B · Call Consolidation | 115 / 1 | 66.7% | +$28.74 / +$3,277 | 1.27 / $2,443 | −$122.15 / −$13,803 | Reference |
| E01 · ADD agreement | 141 / 3 | 62.3% | +$17.65 / +$2,435 | 1.15 / $2,205 | −$140.09 / −$19,473 | Further exploratory research required |
| E02 · ADD divergence | 118 / 1 | 61.5% | +$0.63 / +$74 | 1.00 / $3,379 | −$116.77 / −$13,779 | Not supported |
| E03 · VIX contraction | 142 / 0 | 55.6% | −$20.16 / −$2,862 | 0.86 / $3,864 | −$156.49 / −$22,065 | Not supported |
| X03 · VIX expansion | 141 / 0 | 62.4% | +$6.90 / +$972 | 1.05 / $3,357 | −$126.51 / −$17,711 | Reference |
| E04 · Consolidation + ADD divergence | 60 / 0 | 76.7% | +$83.08 / +$4,985 | 2.25 / $677 | −$52.23 / −$3,082 | Further exploratory research required |
| E05 · Consolidation + VIX contraction | 100 / 1 | 64.6% | +$23.12 / +$2,288 | 1.21 / $1,648 | −$103.21 / −$10,218 | Not supported |

| Paired Baseline comparison | Resolved dates / both books assessed a trade | Estimated USD per resolved session (95% block interval) | Resolved difference subtotal ÷ 148 | Family p |
| --- | ---: | ---: | ---: | ---: |
| E02 vs E01, primary | 145 / 115 | −$17.86 [−56.90, 17.92] | −$17.50 | .345 |
| E02 vs A | 146 / 117 | +$11.54 [−39.66, 59.55] | +$11.38 | 1.000 |
| E01 vs A | 144 / 138 | +$27.30 [−12.74, 67.85] | +$26.56 | .744 |
| E03 vs X03 | 148 / 141 | −$25.91 [−60.42, 11.07] | −$25.91 | .744 |
| E04 vs B | 147 / 60 | +$11.62 [−16.74, 41.29] | +$11.54 | 1.000 |
| E05 vs B | 147 / 99 | −$6.72 [−24.32, 14.30] | −$6.68 | 1.000 |

All designated books cleared the frozen support gates. The positive absolute expectancy target was $10, the practical paired target was $15 per scheduled session, and advancement additionally needed positive paired uncertainty, chronological stability and sufficient market-risk support. Neither E01 nor E04 cleared every positive gate. E02's Baseline resolved expectancy interval was [−$47.59, $45.18]. Its unresolved exit puts the book's total within [−$544, $456] and the E02-minus-E01 full-schedule difference within [−$4,024, −$24]. Its average win/loss was $210/$335 (0.63), with a 61.4% break-even win rate and a $465 95th-percentile loss. E01's corresponding figures were $222/$320 (0.69), 59.1% and $422. E02 Baseline paired effects vs E01 were negative across all three spreads (−$3.74, −$17.86 and −$10.47 per resolved day) and in April–June and October–November, with a positive July–September estimate. E02's three time-only comparisons favored E02 by $11.11–$13.01/day with wide intervals.

## Opportunity quality and filters

At raw signals in the designated spread, precision counts use assessable denominators and recall counts use all 373 eligible robust opportunities. Stable zone coverage uses 88 distinct inherited zone IDs represented by this spread.

| Variant | Raw stamps / dates | Baseline favorable / profitable precision | Robust precision | Robust raw / actual entry recall | Stable zone raw / actual coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 3,552 / 148 | 48.7% / 62.1% | 11.6% | 100% / 5.1% | 100% / 6.8% |
| B | 727 / 118 | 55.4% / 66.1% | 13.2% | 24.1% / 3.5% | 37.5% / 9.1% |
| E01 | 977 / 141 | 46.3% / 62.5% | 12.0% | 30.0% / 4.8% | 52.3% / 14.8% |
| E02 | 391 / 121 | 50.8% / 60.6% | 11.8% | 11.5% / 4.6% | 29.5% / 13.6% |
| E03 | 1,561 / 142 | 50.5% / 62.9% | 12.2% | 50.4% / 4.3% | 71.6% / 11.4% |
| X03 | 1,236 / 141 | 48.1% / 63.3% | 10.7% | 34.6% / 4.0% | 46.6% / 8.0% |
| E04 | 107 / 60 | 65.7% / 77.1% | 10.6% | 2.9% / 1.9% | 8.0% / 6.8% |
| E05 | 355 / 100 | 55.4% / 65.1% | 15.1% | 14.2% / 3.8% | 29.5% / 11.4% |

- **E02 reproduced the descriptive opportunity separation.** Within the same date, time, directional return/range and spread, E02 raw candidates were +11.22 percentage points [6.36, 16.59] in favorable Baseline outcomes and +$15.31 [6.56, 26.23] in modeled net P&L versus E01 (77 dates). Actual admission erased that advantage. On the 115 dates both books entered and resolved, their subtotals were +$352 and +$3,997. E02's 373-robust audit was exhaustive: 275 absent patterns, 55 missing histories, 12 suppressed by re-arm, 11 blocked by open positions, 3 by the cap and 17 entered. No robust cell in this comparison had a missing entry mark. The raw any-of-three timestamp view reported 13.9% robust precision and 12.0% recall for E02. Neither figure is fixed-spread entry precision.
- **E04 changed selection materially.** It removed 85.3% of B's raw timestamps and 47.8% of Baseline admissions. On 23 comparable dates, E04's raw favorable rate was +9.42 points [1.85, 17.90] relative to evaluated consolidation without the condition. Per-trade expectancy and win rate improved materially in the entire book, and stops fell from 31.6% to 16.7%. Raw robust precision fell and raw stable zone coverage dropped from 37.5% to 8.0%. Within the 60 dates where both books had a resolved trade, E04 made +$4,985 and B made +$5,128. The aggregate gain over B therefore came from avoiding other B days. E04's paired Baseline lead remained positive across spreads (+$8.45, +$11.62 and +$8.22) and chronological periods, with broad uncertainty. Much of its modeled P&L came after 11:30 and at VIX between 15 and 25, the dominant regime.
- **E05 improved some labels and reduced coverage.** It removed 51.2% of B raw signals and 13.0% of admissions. It had higher robust precision and more actual robust entries (14 versus 13), while win rate, expectancy, total Baseline P&L and paired results were lower. Its matched raw favorable contrast was +7.86 points [1.60, 15.89] across 50 dates, with no clear modeled P&L difference. On the 99 active resolved shared dates E05 earned +$2,288 versus B's +$1,885. Opportunities on B-only days reversed that edge across the full schedule. E05's paired Baseline effect was negative across spreads and all three periods.

## Observed risk and time of day

- **E03 reduced matched Call-side adverse SPX movement**, by **2.15 bp** at 30 minutes [1.18, 3.22 bp less], p=.000029. This met the frozen 1 bp risk target. The comparison used 528 contraction and 487 expansion timestamps on 132 supported dates. Its adverse effect kept its sign across periods and the 5/15/60/90/120-minute and variable pre-15:00 comparisons. The raw 30-minute p95 was higher for contraction (34.24 vs 31.89 bp). In the core, the estimate was −0.94 bp [−1.94, 0.13]. Actual spread selection and exits can differ substantially from raw opportunities. E03's chronological median modeled MAE was $199 versus X03's $164, stop rates were 40.1% vs 36.9%, and assessed Baseline profitability was worse.
- **E02's observed risk was lower in matched underlying paths** (−2.08 bp [−3.33, −1.06], 85 dates), and the raw fixed `d10w10` short-strike crossing rate at 30 minutes was 20.7% vs E01's 27.4%. E02 still underperformed E01. For E04 the 30-minute extra condition had a −0.48 bp estimate [−2.07, 0.98]. E05 had −1.13 bp [−2.06, −0.24] on 51 dates with sign reversal in Oct–Nov. The latter comparisons are exploratory. Risk tables report tail distributions, fixed-distance and actual-strike crossings, and a distinct varying-duration pre-15:00 analysis.
- **Core performance stayed mixed.** E02 generated 194 signals and admitted 86 Baseline trades before 11:00, losing $2,039. E01's 119 core admits earned $2,208. E03 made 135 of 142 entries in the core and lost $2,874 there. E04's 20 core entries earned $2,079, while 23 entries during 11:30–12:00 contributed $2,877. B had 74 core entries and earned $2,637. The six fixed buckets in the external tables report signal and assessed opportunity frequencies, observed market risk, and estimated performance. No new entry window was chosen.
- **Concentration matters.** E02's 107 entries with VIX in [15,25) lost $482, and two entries at VIX ≥25 contributed $602. The largest paired E02 deficits included July 29 (−$753) and June 11 (−$634), against a June 24 gain of +$642. E04 was positive in both complete and partial OR strata, with +$4,810 of $4,985 in the 15–<25 VIX group. These thin regime contrasts are context, with no effect gates or selection rules.

## Stress, second trades and selected afternoon survivors

All designated original-clock Conservative books lost modeled money, with shorter holds, more stops and larger drawdowns in most comparisons. E02's median hold fell from 115 to 62.5 minutes and win rate from 61.5% to 38.1%. Its paired position vs E01 improved by +$37.78/day under stress (interval [−8.36, 81.87]), with continued absolute losses. E04's adjusted stress loss was smaller than B's by +$73.43/day (unadjusted secondary interval [45.40, 103.90]) and its absolute expectancy was −$52.23. These are the inherited joint stresses on both prices and costs. The accepted approximately 20% valuation tolerance is an engineering research assumption. Baseline estimates provide no evidence of realized execution prices.

The first position matched exactly between caps for every book. Actual designated Baseline second trades were E01 30 / +$461, E02 20 / −$167, E03 43 / +$2,169, E04 2 / +$382 and E05 7 / +$366. E02 second-trade expectancy was −$8.33; E03's was +$50.44, reducing the two-trade loss to approximately −$693. E04's two second gains are thin support. Under Conservative pricing E02 had 34 second entries and lost $2,960 on them. Pricing changed admission: for E02's two-trade books the scenarios shared 132 positions, with six Baseline-only and 20 Conservative-only admissions. Daily and book files report actual second-position win rates, average win/loss, payoff ratio, terminal bounds and exit distributions for all variants.

| Designated Baseline book | Open at noon / 13:00 / 14:00 | Resolved liquidation / unresolved cutoff | After-13:00 comparable marks | Incremental gains / losses | Stops after 13:00 / 14:00 | After-13:00 SPX short breaches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B | 83 / 57 / 37 | 16 / 1 | 55 | $6,115 / −$2,433 | 9 / 3 | 25 |
| E01 | 96 / 58 / 37 | 14 / 3 | 53 | $6,186 / −$3,048 | 10 / 5 | 29 |
| E02 | 82 / 51 / 33 | 13 / 1 | 49 | $5,442 / −$4,196 | 10 / 6 | 25 |
| E03 | 77 / 47 / 29 | 14 / 0 | 47 | $4,734 / −$2,586 | 10 / 4 | 25 |
| E04 | 52 / 35 / 22 | 9 / 0 | 35 | $4,106 / −$879 | 2 / 1 | 12 |
| E05 | 76 / 54 / 34 | 17 / 1 | 52 | $5,522 / −$2,366 | 6 / 2 | 23 |

Survivors are selected by prior exits; active counts include unresolved positions explicitly marked as such. E02's after-13:00 added-MAE p95 was $228 on 25 complete path records versus E04's $88 on 17. Archived modeled Gamma at 13:00 was available for 18 of E02's 51 and 16 of E04's 35 open positions. Associated exposure quantiles and missingness are in `afternoon-exposure.csv`. Only 774 selected price paths needed recovery across 109 dates (60,283 deduplicated model-leg requests); all new admissions and fixed exits came from archived marks, and no new Gamma was modeled.

## Cases, reproducibility and disposition

The 11 SVGs cover the frozen medians and inclusion/exclusion criteria. E02's median gain was Aug 5 at 10:25:10 (+$216), and its median loss was Sep 14 at 10:45:10 (−$340). E04 excluded B's Apr 9 10:45:10 loss (−$348) and retained B's Apr 8 10:15:10 gain (+$262) at the same mark. The Apr 20 10:25:10 missed stable robust opportunity is included as hindsight context. Charts show OHLC, OR, VWAP, ADD, VIX, available TICK and decision/exit markers. The accompanying JSON preserves source series and modeled outcomes.

- Preregistration `6973940033ce253c4859df7c0ecab7a475164692`; first market-stage freeze `140408736be81a610d090d05261662dd623f717e`. Market run `20261205T044913Z-d82a2eec7b`, reproduced in `20261205T045724Z-71d48a1f39`.
- Chronological primary `20261205T045558Z-7e21838d24`, reproduced in `20261205T045820Z-01793ff27c`. All two market outputs and 28 chronological artifacts matched byte for byte. All runs use the external root described in the [artifact guide](README.md).
- All 86 Track B tests passed, including six MR010 tests. Parent labels, archived control decisions and exit ledgers reconciled. The holdout stayed sealed. Delay sensitivity is optional and was left to the existing archived sensitivity work. The historical receipt and option-quote calibration limitations carry forward.
- No experiment advanced. E04 is the clearest follow-up candidate for **further exploratory research**, because the descriptive quality improvement came with severe coverage loss and an uncertain paired effect. If separate research is authorized, prioritize distinguishing day selection from within-day timing, with the original Consolidation control and unchanged E04 definition. Preserve the VIX underlying-risk result as a separate risk observation. Do not advance E02 or E03 as entry signals on this evidence.
