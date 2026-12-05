# MR014 final report

The apparent directional-risk benefit of outside states reversed after same-session price and clock matching. The archived below-OR Call association also reversed when each date received equal weight. Both findings are follow-up observations on reused sessions. They do not advance an OR-based signal experiment or change C01/C02. [Frozen market findings](market-findings.md) · [Specification](specification.md)

## Observed SPX risk and support

Of 148 opened sessions, 71 had the complete 09:30–10:00 ET Opening Range. They contributed 810 inside, 472 above and 422 below decision marks, including 852 core marks across states. The other 77 dates lacked the opening candle and kept unknown full-range states. There were 200 observed transitions: 58 inside-to-above, 67 inside-to-below, 33 above-to-inside and 42 below-to-inside. No direct opposite-side transitions occurred in the complete-range morning sequence. At 30 minutes, 32/58 upper entries and 23/67 lower entries had stayed in their new states at all subsequent observed closes.

| Primary comparison | Pairs / distinct source dates | 30-minute adverse change [95% block interval], bp | Holm p | Verdict |
| --- | ---: | ---: | ---: | --- |
| H01 Below vs inside, Call | 84 / 35 | +3.56 [+1.91, +5.07] | .000034 | Hypothesized reduction unsupported |
| H02 Above vs inside, Put | 56 / 30 | +5.25 [+3.70, +6.88] | <.000001 | Contradictory |
| H03 Established vs initial below, Call | 6 / 5 | +2.64 [−0.71, +6.08] | .251 | Insufficient support |
| H04 Established vs initial above, Put | 10 / 5 | +0.77 [−1.51, +2.31] | .413 | Insufficient support |

H01 and H02 were positive in every matched chronological period. H02 was +4.84 bp in the core and +4.89 bp with equal VIX band, weaker than the 5 bp practical gate. On the exact same matched references, the reverse directional outcomes showed less adverse movement for Puts below and Calls above. These are opposing exposures to shared SPX paths. Across dates, H01 found 249 matches and −0.82 bp, while H02 found 264 matches and +3.36 bp. More pairs did not consistently imply more source dates or agreement with the same-session estimates. Layer C remains descriptive because both source and reference dates are reused. Its sensitivity discards all links incident to each date in either role.

Raw tails outside were lower in the designated directions. For example, the 95th-percentile Call adverse move was 23.47 SPX points below versus 29.57 inside. The fixed partial-range diagnostics also showed lower raw risk outside on both date groups, with more attenuation on incomplete dates. Those diagnostics used the same five completed candles on each group and a different boundary from the complete range. They do not extend same-session full-OR findings to the 77 incomplete dates. All 30-minute paths were complete on the 1,704 classified marks, with support declining to 1,680 for the variable pre-15:00 path.

Consolidation marked 71 below and 101 above observations. Matched 30-minute adverse effects had intervals spanning zero, and the direction of the below effect changed across reference layers. Holding-outside retests had 2–3 bp lower same-date adverse comparisons under both predeclared references. They showed higher or near-zero risk across dates and the same-date comparisons covered only 13 lower and 15 upper dates. The original MR013 retest verdicts stand. No robust incremental value was established for age, consolidation, retests or the inherited market context features.

## Policy D candidate outcomes

The archived join verified 21,312 cells (10,224 complete-OR and 11,088 incomplete-OR). The table gives original-clock Baseline d10w10 candidate outcomes. Favorable uses classifications, profitable and mean P&L use valid exits, and robust and stable require paired pricing assessability.

| Side and state | Valid exits | Favorable | Profitable | Mean modeled P&L | Robust | Stable cells / supporting dates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Call below | 388 | 55.9% | 69.3% | +$55.01 | 14.9% | 38 / 13 |
| Call inside | 750 | 45.1% | 55.1% | −$40.88 | 12.1% | 54 / 22 |
| Call above | 437 | 53.5% | 65.0% | +$21.72 | 11.2% | 25 / 13 |
| Put below | 378 | 50.5% | 60.6% | −$19.04 | 13.5% | 29 / 14 |
| Put inside | 750 | 51.6% | 64.9% | +$10.18 | 15.5% | 83 / 27 |
| Put above | 437 | 54.5% | 60.0% | −$14.33 | 16.9% | 60 / 15 |

The option results are asymmetric. On the frozen H01 same-session matches, below-OR Calls earned **$23.36 less** per Baseline candidate than inside Calls [−$42.24, −$4.55], on 75 valid paired marks across 32 dates. The corresponding below-OR Put difference was +$54.52 [$5.55, $137.66]. The H02 above-OR Put difference was −$59.31 [−$126.41, −$11.83] on 48 valid pairs across 25 dates. These secondary option intervals are unadjusted. Among the below-OR Calls that had valid exits, median modeled MAE was $101.25, stop frequency 24.5%, target frequency 59.5%, mean adjusted entry credit 2.94 points, and median hold 110 minutes. The 38 stable cells were 32.5% of the complete-OR Call stable universe at this spread.

### Below-OR Call diagnosis

| Spread | Baseline candidate-weighted | Baseline equal date | Conservative candidate-weighted | Conservative equal date |
| --- | ---: | ---: | ---: | ---: |
| d10w10 | +$55.01 | −$29.77 | −$92.85 | −$149.24 |
| d10w5 | +$19.67 | −$22.02 | −$62.09 | −$91.35 |
| d20w10 | +$45.85 | −$19.29 | −$59.78 | −$103.75 |

At d10w10 there were 23 positive and 15 negative assessed session means. The five highest positive dates contributed 45.8% of the summed positive date contributions for concentration only. Removing one date at a time left the candidate-weighted estimate positive, from +$43.79 to +$73.49. June 9 had a modeled mean of +$273.00 over 19 overlapping candidates while July 7 had −$267.86 over 21. The result is broader than one exceptional date, but positive dates with more assessable marks received more weight. Only the middle chronological period had positive equal-date mean for d10w10. These summaries never treat overlapping snapshots as independent positions.

Some crude groupings increased the modeled candidate-weighted mean. Initial marks averaged +$47.48, 5–10m +$23.85, 15–25m +$37.73 and 30m+ +$76.97. Later episodes averaged +$105.04 versus +$29.22 for first episodes. The two bins after 11:00 contained 242 of 388 assessed marks. The earlier 10:00 and 10:15 clock bins were negative. All four distance bins had positive raw means ($42–$65). The extreme VIX band held only four marks from one date. There were 34 below marks with unknown VIX and no valid outcomes. None of the descriptive partitions identifies a timing or distance rule.

Below-OR consolidation averaged +$95.88 versus +$46.17 for other below marks. The former group had 69 valid outcomes on a scheduled set of 15 dates, a median 180-minute holding time versus 100 minutes otherwise and distinct stop and target frequencies. The matched Call difference fell to +$8.83 [−$4.42, +$20.09] across 11 dates, and observed SPX adverse risk did not separate. Outside-closing lower retests averaged +$25.75 versus +$64.11 without a retest. Their matched Call estimates were positive but imprecise under both predeclared references, with intervals spanning large losses and gains. This is contradictory evidence against a simple retest or consolidation interpretation of the broad state result.

Changing the boundary exposed another limitation. With the fixed 25-minute partial range, d10w10 Call below/inside Baseline means were +$25.82/−$37.59 on complete dates and **−$34.97/+$26.23** on incomplete dates. This reversal is descriptive. The separately analyzed date groups differ in first-candle availability and composition. Baseline estimates and the joint Conservative stress are models using the inherited 20% engineering tolerance without empirical quote validation.

## Validation and next step

The [preregistration](specification.md) was committed as `e060ce2cdc4d777c93131493a54db07ca924bb70` before outcomes. The market-only freeze was committed as `43089b6d9a67e98e81a666c3ecda1b8e05eb2919` before accessing Policy D. The two stages reproduced all 26 and six artifacts respectively, including ten XML-verified market charts. The 117-test Track B suite passed. The exact outcome audit reconciled the historical outcomes, strikes and spot with the prior archived join, and the new report retains adjusted entry credits separately from unresolved exits. Initial implementation checks found and corrected a Layer A metadata lookup and a synthetic fixture format without changing preregistered definitions. [Market receipt](market-freeze.json) · [Option receipt](option-receipt.json)

Receipt timing is unverified, the 71 fully observed opening sequences are selected from the 148 opened dates, state/history comparisons have limited overlap, and repeated candidate outcomes share prices and session context. C01/C02 and the holdout are preserved. No repricing, chronological simulation, new date access or validation was performed.

If separately authorized, the next market-only question is whether the raw-versus-same-session risk sign reversal replicates on dates with complete Opening Ranges and predeclared clock and context overlap. The current evidence does not justify a chronological signal experiment.

The external output root is `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR014-opening-range-market-states\runs`. The frozen market run is `20261205T171422Z-9f0e039896` and the archived option join is `20261205T171916Z-85d73db362`. The matching reproduction run IDs are `20261205T171447Z-3e068459fa` and `20261205T171955Z-62a7adae58`.
