# MR006 findings

MR006 diagnoses the MR005 failure to translate retrospective opportunity availability into profitable chronological books. It uses the same 148 opened generated dates from April 1 through November 24, 2026, and the same post-Opening Range entry and exit bounds. Primary entries are 10:00 to before 12:00 ET, with a 10:00 to before 11:00 core subset. The old opportunity labels, spread grid, policies and MR005 verdicts remain in force. [Design](design.md) · [Artifacts and reproduction](README.md)

## Pricing stress and payoff

The original-clock E01 designated one-trade book, d10w10 with half-credit-60m, remained the primary financial diagnosis. The two pricing estimands answer different questions.

| Change from baseline | Same entries and exits | Chronological replay | Chronological stops / targets |
| --- | ---: | ---: | ---: |
| Baseline total | −$1,651 | −$1,651 | 8 / 26 |
| Lower entry credit only, change | −$6,782 | −$6,448 | 28 / 16 |
| Higher exit debit only, change | −$6,951 | −$7,144 | 25 / 17 |
| Higher costs only, change | −$230 | −$230 | 8 / 26 |
| Higher slippage only, change | −$575 | −$438 | 9 / 25 |
| Combined total | −$16,189 | −$15,195 | 52 / 11 |

All 115 original-clock designated one-entry trades were assessed across these variants. At fixed marks the entry and exit factors account for about 94% of the combined worsening. Fixed changes were additive in that focal book. The chronological interaction residual was +$715 because the combined stresses change which observed triggers end the position. These counterfactual component changes are not independently observed transaction costs. Entry and exit factors stress model pricing and may represent adverse fills, while fees and slippage separately stress execution. Treating every factor as verified execution friction would overstate what the data support.

The two-entry book highlights the interaction with trade admission. The same-mark combined P&L on its 156 baseline entries was −$21,956. Chronological combined replay admitted 177 positions and lost $23,228. It replaced 11 baseline entry timestamps and admitted 32 others. At the 15-minute VIX clock, the one-entry combined fixed-mark total was −$15,357 and the chronological total was −$14,138. The two pricing factors also dominate fee/slippage effects there. The external results preserve per-component expectancy, profit factor, average wins and losses, exit mix, hold, unresolved counts and paired date intervals for every book. In the fixed-mark rows, stop and target frequencies refer to the archived baseline exits used as anchors. [Friction outputs](README.md)

## Why the signals failed

The original-clock E01 focal baseline book won 54.8% of assessed trades, below a 60.3% empirical break-even rate from its $104 average win and $157 average loss. In the conservative book the two figures were 27.8% and 72.5%. Baseline target exits contributed +$4,166 across 26 trades. Eight stops contributed -$2,616 and 81 maximum-hold exits contributed -$3,201. Under conservative prices the contributions were +$1,401 from 11 targets, -$14,314 from 52 stops, and -$2,282 from 52 maximum-hold exits. The median observed stop overshoot was $29 baseline and $31 conservative. The one-entry book had no unresolved or deadline exits. In the two-entry baseline book, three trades reached the deadline. The full table separates such exits and unresolved exposures, all wins and losses, and robust versus stable labels for every configuration.

None of the focal baseline entries fell below the existing 0.30-point modeled credit threshold. All lay within 15 SPX points of the short strike, including winners. Low credit and that broad proximity bin do not separate winners from losers in this configuration. Over the observed holding path, 49 of 52 baseline losses experienced at least 10 bp adverse movement, versus 17 of 63 wins. Thirty-one losses and seven wins saw less than 5 bp favorable movement. Forty-four losses and 37 wins held for at least 60 minutes. A favorable move of 10 bp in the preceding 15 minutes was rare in both groups. Absence of a favorable final five-minute move was more frequent among winners (38 of 63) than losers (23 of 52), which runs against a simple early-entry explanation. These hold-dependent figures describe what occurred and cannot isolate cause. Weak identification, losses at maximum hold, payoff asymmetry and the hypothesized pricing factors each contribute to the observed gap.

## Where robust opportunities were lost

Counts below use exact original-clock original-baseline cells and the one-trade cap. The pooled rows count each spread/policy opportunity once and admit it only if its own independent book placed the trade. They do not combine separate books into a portfolio.

| Signal | Robust universe | Ready raw | Entered | Known pattern absent | Unknown history | Re-arm | Open position | Cap | Shifted by delay |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E01 call consolidation | 1,987 | 447 | 75 | 1,423 | 117 | 238 | 97 | 37 | 0 |
| E02 put consolidation | 2,153 | 372 | 86 | 1,622 | 159 | 180 | 81 | 25 | 0 |
| E03 put continuation | 2,153 | 204 | 73 | 1,790 | 159 | 36 | 75 | 20 | 0 |
| E04 unconditional +5 | 1,987 | 379 | 75 | 1,302 | 97 | 211 | 79 | 14 | 209 |
| E04 unconditional +10 | 1,987 | 389 | 68 | 1,277 | 74 | 242 | 71 | 8 | 247 |

The dominant loss was absence of the pattern. Of the 372 E01 raw hits blocked operationally, 238 were lost to re-arming, 97 to an open position, and 37 to the cap. None fell into missing entry marks on this paired robust denominator. For the focal fixed configuration, 82 of 354 robust cells had a ready signal, and 15 entered. Re-arming removed 44, an open position 12 and the cap 11. In the core across configurations, 170 of 937 cells had a ready signal and 42 entered. Some missed cells had an actual entry in another configuration. For E01, 74 exact robust cells had an overlapping robust entry in a different book. The overlap is diagnostic and does not add to exact hits.

At the directional-timestamp level, E01 had 102 ready hits out of 440 robust timestamps and 19 operational hits when taking the union of the six independent books. The same groups are reported separately by cap, clock, pricing and stability. This diagnostic union has no portfolio P&L interpretation. The delayed variants also distinguish a raw origin shifted away from the target mark, a failed persistence check and an unobserved prerequisite. All counts reconcile with MR005 on the same unit and support.

## What preceded missed opportunities

The primary mixed-configuration population contained 1,420 missed stable put cells and 1,124 missed stable call cells. They represented 313 put timestamps on 78 dates and 233 call timestamps on 67 dates. Repeated boundary tests appeared in 158 of 263 put and 122 of 201 call timestamps with enough evidence. Extension followed by stabilization appeared in 86 of 295 and 58 of 225, respectively. VWAP rejection occurred at 63 of 313 put and 45 of 233 call timestamps. Those tags can overlap. A frequent formation in missed opportunities is not necessarily more frequent than elsewhere. For example, repeated tests gave only +1.47 points on the put and +0.04 points on the call robust rate versus the comparable original-clock time/configuration reference. Both intervals crossed zero.

None of the eight families cleared the exploratory Holm correction. Put extension then stabilization still merits a cautious follow-up. It was associated with +3.40 points in robust prevalence (95% block interval +0.47 to +6.47, 140 dates) and +4.55 points with added entry credit and expiry controls. The original adjusted p was 0.408. The tighter estimate was +4.64 points under delayed VIX. Its observed 30-minute signed SPX return contrast was -0.89 bp for puts. This disagreement limits a directional interpretation.

Calls near a then-available boundary had a +3.52-point descriptive robust prevalence difference with time/configuration controls and +3.76 points with added credit and expiry controls. The tighter 15-minute clock estimate was +4.06 points. This boundary result is exploratory, and near-boundary consolidation at setup had approximately zero effect on the 24 dates supporting both arms under the tighter confirmation reference. Boundary type and source coverage may explain part of the difference. The case pair on September 28 and May 4 had the same 10:10:10 observation time and comparable prior structure, yet the modeled outcomes were +$202 and -$73.

Call consolidation winners and losers had nearly identical median prior 15-minute SPX ranges, about 12 bp each, across 79 and 61 distinct timestamps. Their median prior VWAP distances differed, +1.0 and +4.3 bp, with considerable overlap. Those outcome-defined groups are descriptive. The 30-minute underlying market paths separated more clearly after entry. The median call-signed return was +3.88 bp for winners and -9.89 bp for losers. Median observed adverse excursions were 7.46 bp and 16.46 bp. The analogous put signed returns were +7.02 and -5.49 bp. These future price differences confirm that the labels correspond to meaningfully different realized paths, while the before-entry context remains much harder to separate.

## Does waiting help?

For original-clock call consolidation episode origins, 209 of 1,818 paired cells were robust at the setup mark. At the fixed waits of 5, 10 and 15 minutes, just 82, 69 and 37 of those 209 remained robust on their exact original configuration. Some different origins became robust later. Aggregate prevalence at the waits was 10.2%, 9.4% and 10.7%. At +10 minutes, the median paired baseline credit changed by -0.037 points, strike distance changed by approximately zero, net modeled P&L changed by +$3.54 and MAE by -$1.28. At +15 minutes, median credit was down 0.061 points and median modeled MAE fell $7.41, with only 17.7% origin retention. Median remaining time to the liquidation mark was 100 minutes for the 15-minute observed subset. Group medians use different admitted origin sets when the cutoff removes late origins.

At +5 minutes, downward movement after a call setup showed a 16.7% robust rate and 39 retained robust origins. Its median same-origin baseline P&L change was -$30 and MAE change +$31. At +10 minutes, upward movement had a +$57 median P&L change but retained none of the original robust origins in that subgroup. Apparent improvements can come from including different paths. After timing, spread, policy and credit controls, the comparisons commonly had only a handful of matched dates. None of the confirmation comparisons cleared Holm adjustment. Waiting yields descriptive distinctions with substantial opportunity turnover. The evidence does not support a general rule to wait for confirmation.

## Market-only evidence and MR007 hypotheses

The observed SPX outcomes use all eligible timestamps with exact intervening bar support, independently of quote availability. The largest candidate findings need replication. For example, the consolidation break had a +1.51 bp put-signed 30-minute contrast on 99 supported dates, with an unadjusted block interval +0.19 to +2.71 bp, and the sign remained positive across the three periods. Its Holm-adjusted p was 0.318. The tag is direction-agnostic and the corresponding call contrast simply reverses the sign of the same SPX move. Repeated boundary tests reduced measured 30-minute put adverse excursion by 1.67 bp on 131 supported dates (unadjusted interval -3.85 to -0.04). The call adverse point estimate rose by 0.99 bp and its interval included zero. Direction, tag definition, boundary type and clustered dates matter.

The following exploratory hypotheses are candidates for separate preregistration. Preserve the full support and contrary cases in any replication.

1. **Boundary repetition and downside excursion.** Hold the existing boundary and tolerance definitions fixed. Compare 30-minute observed put adverse excursion with same-session and time-segment controls as the primary end point. Report calls separately. Low-price-model dependence is a reason to test it. Weak robust-rate separation and the call result are contradictory evidence.
2. **Consolidation break and observed signed return.** Freeze the existing break and look-ahead horizons, compare 30-minute observed SPX return against the same-session/time reference, report both break directions and 5/15-minute sensitivity. The primary contrast should use a directional definition chosen before execution. The archived aggregate sign was stable, but adjusted significance was absent and the magnitude was concentrated in July-September.
3. **Call boundary position after consolidation.** Freeze a single proposed comparison at the setup mark and a separately timed +5-minute observation. Require adequate overlapping dates and joint assessment. Evaluate opportunity retention and fixed-horizon observed adverse movement before modeled P&L. The broader boundary association persisted across pricing clocks, while the tighter confirmation comparison at setup was approximately zero and waiting discarded most origin opportunities.

No hypothesis from this study changes MR005's verdicts. E03 remains a low-prevalence comparison. The opened sessions remain exploratory.

## Cases and validation

The eight charts include a first robust gain, a failure, a missed stable window, a first loss followed by a later robust candidate, an opposite-outcome pair, a timed confirmation, and a sufficiently observed date without an original-clock robust candidate. On April 23 the call at 10:30:10 lost $158, and a missed stable candidate appeared at 11:35:10. April 20 illustrates an observed confirmation at 10:25:10 after waiting five minutes. Model spread paths show hypothetical mark changes before costs even after the archived position exits. The hindsight windows and model exits are distinct from contemporaneous market features.

All 58 Track B tests passed. Verified all 148 friction-day hashes and exact price-to-policy endpoint reproduction, then reproduced pricing and diagnostic ledgers on three dates. Verified 672 exact book/scope rows and 224 raw recall rows against MR005, causal swing availability, all output fingerprints and eight chart structures. The diagnosis retains 42,624 original cells, 3,552 distinct timestamp sequences, 38,230 original experimental trade records, and 30,912 setup comparison cells. The final replay quoted 568,030 required valuations. Removing 124,609 inherited diagnostic probes reproduced all 148 decompressed pricing artifacts exactly. Results are generated from the opened research artifacts and do not establish independent validation or executable P&L. [Run paths and reproduction](README.md)
