# MR023 Price Movement Development and Remaining Directional Risk

**Decision — CLOSE the Location + Momentum research branch.** Put event ordering passed its sample-size gates and failed both its effect-size and uncertainty gates. Comparing the same future bars left the original risk difference in place. Completed movement and episode age did not supply a robust, entry-known mechanism that warrants another Location experiment. MR020 Location associations, MR021 Put V02 and Call V03, and MR022 Put H01 contradictory/adverse remain in force.

## 1. Source and population reconciliation

The MR022 market freeze binds MR016, MR017, MR019-S01, MR020 and the MR021 outcome-blind admission freeze. MR023 reproduced exact market locations, causal extrema, first-observed-open anchors and original MR020 observed entry risk. After the market-only freeze, the dated PCV2 selection ledger, valuation archive, opportunity identities and original MR021 book and later-opportunity identities were authenticated by committed receipts. PCV2 width 10 and Policy D were preserved.

| Census | Put | Call | Shared or total |
|---|---:|---:|---:|
| Opened sessions, April 1 to November 24 | | | 148 |
| Complete / incomplete opening history | | | 71 / 77 |
| Scheduled marks / construction attempts | | | 3,552 / 7,104 |
| Archived selected positions | 2,827 | 2,368 | 5,195 |
| Quarter marks / supported trailing ranges | 818 / 769 | 1,318 / 1,231 | |
| Feasible quarter / common-eligible quarter marks | 652 / 617 | 861 / 796 | |
| Original episodes | 222 | 249 | 471 |
| Original MR021 candidate admissions | 87 | 109 | 196 |
| Original later favorable observations | 28 | 32 | 60 |
| Original favorable windows | 433 | 515 | 948 |

The first observed bar anchored the observed range. Its open can differ from the 09:30 open on 77 dates. The study retained both opening-history cohorts and left unsupported paths and fields null.

## 2. Original matches and primary event ordering

All effects are no-new minus new within an order. O1 is new extreme first, O2 is no-new-extreme first. Equal-date means and intervals preserve trading-day dependence using 2,000 circular five-session block resamples on the original 148-date index. Put O1 minus O2 is the sole formal test, with a two-sided block-scale normal p-value.

| Population | Pairs / dates | O1 difference | O2 difference | Combined difference | O1 minus O2 |
|---|---:|---:|---:|---:|---:|
| Original MR022 Put | 88 / 40 | +1.37 | +1.29 | +1.26 | +0.08 |
| Original MR022 Put same episode | 84 / 39 | +1.33 | +1.40 | +1.36 | −0.07 |
| Original MR022 mirrored Call | 181 / 59 | +1.42 | +1.49 | +1.59 | −0.07 |
| New Put census, every compatible pair | 94 / 39 | +1.21 | +1.21 | +1.30 | +0.01 |
| New Put primary, one reference per exposure | 80 / 39 | +1.35 | +1.44 | +1.44 | −0.09 |
| New Call, one reference per exposure | 167 / 59 | +1.33 | +1.44 | +1.49 | −0.11 |

The reproduced original Put interval is [+0.12, +2.32] and the mirrored Call interval is [+0.91, +2.33]. Original identities, including separations beyond the new census limits, remain in the reconciliation ledger. For the new pairs, both members belonged to the same episode and clock segment. Matching applied both five-point range calipers and the 0.10 location-depth caliper, with complete intervening observations. The matching audit includes signed range, depth, displacement and episode-age balance plus unmatched exposures.

| Put primary group | Pairs / dates | 95% interval | Reused references | Mean gap | Strict >10-point risk difference | p95 difference | Strict >20-point risk difference |
|---|---:|---:|---:|---:|---:|---:|---:|
| O1 | 42 / 24 | [+0.08, +3.12] | 7 | 7.02 min | +1.74 pp | +7.70 bp | +4.17 pp |
| O2 | 38 / 29 | [−0.26, +3.04] | 3 | 7.11 min | +15.52 pp | +4.21 bp | 0.00 pp |

The interaction was **−0.09 SPX points** [−2.27, +2.08], p = 0.934. Both groups passed the 30-pair and 20-date requirements. The interaction missed the two-point reference and its interval included zero. On the 14 dates with both groups it was +1.80 [−1.39, +5.31]. The all-pair Put interval was [−2.21, +2.23]. The mirrored Call interaction was −0.11 [−1.14, +0.92], with 35 common dates and a common-date difference of +0.23. O1's p95 rise exceeded the preregistered 5 bp tail reference.

| Separation | Put O1 pairs / mean | Put O2 pairs / mean |
|---|---:|---:|
| 5 minutes | 30 / +1.26 | 25 / +1.20 |
| 10 minutes | 7 / +2.15 | 10 / +1.89 |
| 15 minutes | 5 / +2.81 | 3 / +0.70 |

### Chronological and opening-history sensitivity

| Put primary stratum | O1 | O2 | O1 minus O2 |
|---|---:|---:|---:|
| April–June | +0.05 | +4.84 | −4.79 |
| July–September | +1.93 | +0.66 | +1.27 |
| October–November | +0.75 | −1.81 | +2.56 |
| Complete opening | +1.65 | +0.49 | +1.17 [−2.34, +4.76] |
| Incomplete opening | +0.75 | +2.47 | −1.73 [−3.93, +1.07] |

Leave-one-month-out primary interactions ranged from −0.69 to +0.56. Monthly, six clock segments, core versus extension, opening history and VIX strata with available support are in the machine-readable ordering table. Empty strata contribute no estimate. Sparse high-VIX support limits inference.

## 3. Risk decomposition and shared observed paths

EntryRisk measures adverse excursion from the entry spot. ExpansionRisk measures strict extension beyond the currently observed adverse-side session extreme. RetracementRiskComponent is their difference and is bounded by distance from entry to that extreme. When the future path touches or exceeds the observed extreme, the retracement component equals that distance. It can be smaller for a path that never revisits the extreme. Every supported observation and pair was reconciled.

| 15-minute estimator | Pairs / dates | EntryRisk | ExpansionRisk | Retracement component |
|---|---:|---:|---:|---:|
| Original Put, own windows | 88 / 40 | +1.26 | +0.91 | +0.35 |
| Original Put, exact intersection | 74 / 39 | +1.38 | +0.99 | +0.39 |
| Original Put, common later start | 88 / 40 | +1.78 | +1.36 | +0.42 |
| New Put selected, own windows | 80 / 39 | +1.44 | +1.04 | +0.40 |
| New Put selected, exact intersection | 72 / 39 | +1.40 | +1.04 | +0.36 |
| New Put selected, common later start | 80 / 39 | +1.57 | +1.25 | +0.31 |
| New Call selected, own windows | 167 / 59 | +1.49 | +0.37 | +1.12 |
| New Call selected, exact intersection | 152 / 58 | +1.65 | +0.66 | +0.98 |
| New Call selected, common later start | 167 / 59 | +1.80 | +0.69 | +1.11 |

Expansion accounted for about 72% of the initial original Put difference, with about 28% in retracement. The mirrored Call decomposition was primarily retracement. For selected Put pairs with an intersection, the own-window estimate was +1.33 and the identical-bars estimate was +1.40. Thus observation-window alignment changed individual pairs and the sample support, but it did not attenuate the aggregate difference. The earlier-only ledger identifies shocks before or by the later completed decision observation. The common-later analysis deliberately shifts the earlier anchor's 15-minute evaluation horizon. Shared extremes, signed anchor differences, unclipped prices and null empty intersections are available in the pair ledger. Shared-path differences are partly mechanical and do not establish an entry signal.

## 4. Completed movement, episode development and future expansion

Raw Put quarter Pearson correlation between completed session excursion and subsequent 15-minute ExpansionRisk was +0.213. The average within-date and compatible-clock correlation was −0.593 across 56 supported dates. The mirrored Call values were −0.018 and −0.694 across 87 dates. The all-scheduled non-location census had raw versus within-date and compatible-clock correlations of +0.215 versus −0.668 for Put and +0.106 versus −0.697 for Call. These different populations and comparison methods measure different relationships. Running extrema and elapsed time can produce mechanical separation even with within-day comparisons.

| Matched session excursion contrast, higher band minus lower | Put pairs / days / ExpansionRisk | Call pairs / days / ExpansionRisk |
|---|---:|---:|
| 10–<20 vs 0–<10 points | 2 / 1 / −1.36 | 12 / 8 / −1.73 |
| 20–<40 vs 10–<20 points | 8 / 6 / −2.37 | 21 / 15 / −2.45 |
| ≥40 vs 20–<40 points | 6 / 3 / −7.45 | 16 / 8 / −2.68 |

These within-date contrasts use compatible clock, location, both ranges and opening-history support. All completed-session band comparisons had sparse matched support. Put episode expansion of 10–<20 versus 0–<10 had 8 pairs on 6 days and a −4.08-point difference, while mirrored Call had 28 pairs on 18 days and −2.50 [−3.44, −1.57]. Put stage D2 versus D1 was **+1.45** [−0.21, +4.26] ExpansionRisk across 62 pairs and 39 dates. Call D2 versus D1 was −0.40 [−1.26, +0.49] across 68 pairs and 43 dates. Later stages had still sparser matches. These results leave incremental episode-development information inconclusive, with duration selection and left-censored origins.

| Composition comparison | Put marks / median age / median completed excursion | Call marks / median age / median completed excursion |
|---|---:|---:|
| Frozen MR021 admissions | 87 / 0 min / 11.59 | 109 / 5 min / 16.18 |
| All quarter marks | 818 / 10 min / 24.58 | 1,318 / 17.5 min / 26.15 |
| Feasible quarter marks | 652 / 10 min / 23.98 | 861 / 15 min / 26.14 |
| First feasible episode marks | 201 / 0 min / 15.75 | 214 / 0 min / 18.32 |
| Subsequent feasible marks | 451 / 15 min / 27.14 | 647 / 25 min / 29.06 |
| Unique original MR022 matched marks | 155 / 20 min / 25.87 | 303 / 35 min / 25.92 |

Observable age medians retain partial episodes with numerical age, while D5 flags the left-censored stage. In MR021, 71 Put and 74 Call admissions were D1 or D2, with 16 and 33 respectively in D5. Admission short-strike distance medians were 37.36 Put and 37.11 Call, versus 34.50 and 32.80 among feasible original H01 marks. First-feasible admission therefore samples an earlier and less-developed population. The comparison does not identify a benefit from changing admission time.

| Strictly breaks the observed extreme on supported quarter paths | 5 min | 15 min | 30 min | 60 min | 120 min | Deadline |
|---|---:|---:|---:|---:|---:|---:|
| Put | 41.6% | 58.1% | 66.3% | 72.2% | 76.5% | 81.0% |
| Call | 44.0% | 61.2% | 70.1% | 77.1% | 80.9% | 83.7% |

Put 15-minute break frequency was 57.9% on complete versus 58.3% on incomplete opening history. Call was 58.7% versus 63.0%. All horizons, including 10 and 90 minutes, carry support, percentiles, threshold counts and the first observable strict break. OHLC does not establish intrabar ordering.

## 5. Archived PCV2 correspondence and opportunity coverage

| Matched market population, same strikes by scenario | Jointly resolved pairs | Baseline payoff / stop difference | Conservative payoff / stop difference |
|---|---:|---:|---:|
| Original Put H01, no-new minus new | 58 | −$9.42 / +2.53 pp | −$6.30 / +4.55 pp |
| New Put primary, no-new minus new | 52 | −$7.71 / +1.56 pp | −$5.02 / +3.13 pp |
| New Call mirrored, no-new minus new | 56 | −$5.59 / +1.07 pp | −$5.71 / +3.21 pp |
| Put ≥2-point ex-post EntryRisk separation, lower minus higher | 27 | +$7.77 / −2.38 pp | +$18.55 / −9.52 pp |
| Put ≥2-point ex-post ExpansionRisk separation, lower minus higher | 21 | +$3.78 / 0.00 pp | +$14.35 / −6.25 pp |
| Call ≥2-point ex-post ExpansionRisk separation, lower minus higher | 16 | +$23.87 / −7.14 pp | +$20.19 / −21.43 pp |

Payoff differences are equal-date. The Put lower-ExpansionRisk Baseline interval crossed zero [−$4.32, +$11.34]. The Conservative interval was [+$1.96, +$37.97]. The mirrored Call lower-expansion interval crossed zero under both scenarios. Future risk is an observed outcome in these correspondence comparisons. The analysis preserves candidate-level matched identities, scenario assumptions, archived stop geometry and unresolved outcomes. It supplies neither chronological strategy performance nor evidence of executable fills.

| Frozen later observations, later minus original | Count | Adverse entry-anchor change | Adverse extreme change | EntryRisk | ExpansionRisk | Retracement |
|---|---:|---:|---:|---:|---:|---:|
| Put all | 28 | +19.72 | +19.45 | −9.44 | −7.43 | −2.01 |
| Put same original episode | 18 | +22.33 | +21.80 | −14.04 | −11.35 | −2.69 |
| Call all | 32 | +20.63 | +19.42 | −6.40 | −4.53 | −1.87 |
| Call same original episode | 16 | +19.98 | +19.46 | −8.07 | −7.08 | −0.99 |

The later marks had both more favorable anchor prices for subsequent directional risk and less remaining expansion in their own windows. Both anchors evaluated on the common later window produced equal-weight entry-risk differences of −19.71 Put and −20.63 Call. This is primarily a geometric comparison on a shifted horizon. The fixed later identities were conditioned on favorability. Their results cannot estimate what waiting would have earned.

| Opportunity coverage | Put | Call |
|---|---:|---:|
| Full favorable marks / favorable dates | 1,617 / 128 | 1,184 / 129 |
| In-quarter favorable marks / favorable dates | 361 / 77 | 429 / 95 |
| In-quarter favorable windows / stable windows | 159 / 16 | 217 / 21 |
| In-quarter favorable precision among resolved Baseline positions | 361/651 (55.5%) | 429/845 (50.8%) |
| In-quarter mark recall versus full catalog | 22.3% | 36.2% |
| Favorable marks by ascending completed-session band | 87 / 85 / 124 / 65 | 50 / 77 / 193 / 109 |
| In-quarter onset marks / observed immediately preceding unfavorability | 130 / 54 | 197 / 58 |
| Observed onsets with complete trajectory out to −15 minutes | 49 | 49 |

The onset ledger keeps missing, infeasible, unresolved and first-morning-cell predecessors distinct. The last row describes available trajectories. It does not remove the previously documented scarcity of compatible onset matches. All coverage denominators and overlapping window identities are retained in the external tables.

## 6. Evidence and continuation decision

| Evidence | Classification |
|---|---|
| Put primary O1–O2 | Not practically supported |
| Call mirrored O1–O2 | Not practically supported, exploratory |
| Exact EntryRisk decomposition | Mechanical relationship only |
| Shared-path persistence of no-new-extreme entry risk | Supported exploratory mechanism. Shared observations do not attenuate the aggregate difference. |
| Completed movement and remaining expansion after tight matching | Insufficient support for a robust incremental mechanism |
| Episode-development contrasts | Promising but inconclusive. Early population composition is clear, while incremental directional risk separation is weak. |
| Relative Put H01 modeled payoff and stops | Contradictory or adverse, under both pricing scenarios |
| Lower observed expansion and model correspondence | Promising but inconclusive, with hindsight conditioning and small resolved samples |
| Frozen later opportunities | Hindsight-conditioned mechanism evidence. No chronological entry inference. |

**Close the Location + Momentum research branch.** The single recommended next question is whether the exact MR020 mirrored Call condition, prior 30-minute adverse displacement of at least 10 bp, retains a practical advantage when tested with separately authorized chronological PCV2 admission. MR023 ran no new chronological strategy, Range Maturity study or Call-displacement backtest.

See [verification and schemas](verification.md) for generated artifact locations, source binding, hashes and correction history.
