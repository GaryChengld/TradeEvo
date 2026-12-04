# MR003 results

**Conclusion.** Recent SPX price action and VWAP displacement distinguish robust and unfavorable entries in a small same-session matched sample. The differences peak around the entry candle, survive stricter negative matching and point in the same direction across all three chronological periods. Unmatched differences across all directional timestamps are much smaller. Opening Range width, direction, and closing position showed little day-level separation. The evidence supports testing the timing-local price-action association in a separately authorized study. Independent predictive value and executable prices remain unverified.

## Scope and population

The opened generated archive covers April 1 through November 24, 2026. Of 148 sessions, 145 are analyzable. April 7, April 14, and May 5 have no assessable study entries under the parent definition. No raw or sealed session contents were opened. The fixed 13:00 ET exit deadline, pricing, strikes, policies, and quality gates were inherited from MR002-S01. The primary interval is 10:00 to before noon, the core is 10:00 to before 11:00, and noon to before 12:30 is a separate comparison.

| Primary label | Scheduled policy cells | Put directional timestamps | Call directional timestamps |
| --- | ---: | ---: | ---: |
| Stable robust | 2,649 | 323 | 244 |
| Isolated robust | 1,491 | 168 | 196 |
| Baseline-only favorable | 14,381 | 1,416 | 1,353 |
| Unfavorable assessable | 20,369 | 1,359 | 1,473 |
| Unassessable | 3,734 | 286 | 286 |
| Total | 42,624 | 3,552 | 3,552 |

Robust entries were present on 142 of 145 analyzable dates, 122 with a stable zone. The extension added 10,656 scheduled cells and 183 robust directional timestamps. A timestamp is counted once per direction using population precedence. No timestamp qualified as robust in both directions. Both directions had at least one baseline favorable cell on 482 primary timestamps and 13 comparison timestamps, possibly under different configurations.

## Timing and matching

The committed collector supports SPX start labels and a five-minute completion gate. Lagged snapshots use completed SPX candles and the SPY-volume VWAP proxy at entry and 5, 10, 15, and 30 minutes before entry. A first 09:35 source label represents the 09:35–09:40 candle. Incomplete opening histories and missing intermediate bars remain explicit. Per-symbol indicator receipt times and exact historical deployment were unavailable. The frozen pricing labels still inherit the older approximate VIX alignment. [Timing audit](design.md)

The candidate-level files retain every policy cell. Directional-time distributions remove configuration duplication. Session comparisons give each supported date equal weight. Matching keeps session, side, time segment, spread and exit policy fixed, limits the time gap to ten minutes, and ranks eligible controls by time and observed context. Of 1,114 robust directional timestamps across primary and extension, 137 matched, with 79 in the strict sensitivity. Primary matches included 50 put pairs from 37 sessions and 65 call pairs from 50 sessions. Core matches included 28 put pairs from 24 sessions and 32 call pairs from 28 sessions. Median time gap was ten minutes for each side in the primary interval. The strict control rule leaves 25 put and 31 call matched dates before noon. Neither matched sample represents the entire opportunity universe.

## Price action and VWAP

Effects are session-weighted robust-minus-unfavorable differences. The intervals use 2,000 circular resamples of five consecutive analyzable sessions. Standardized rankings and multiple correlated feature tests are exploratory.

| Entry feature | Put primary difference (95% block interval) | Call primary difference (95% block interval) |
| --- | ---: | ---: |
| Five-minute SPX return | −15.5 bp [−21.5, −10.9] | +12.5 bp [+10.0, +15.1] |
| Close versus VWAP | −17.6 bp [−21.0, −15.0] | +16.7 bp [+14.5, +19.3] |
| Close location in latest candle | −0.40 [−0.51, −0.30] | +0.38 [+0.31, +0.46] |
| Close position in completed Opening Range width units | −0.48 [−0.56, −0.40], 19 dates | +0.46 [+0.38, +0.53], 26 dates |

Putting the recent moves together, robust puts tended to follow a down move and robust calls an up move relative to their matched controls. Strict matching preserved the five-minute differences at −13.4 bp and +14.4 bp. Across April–June, July–September and October–November, put differences were −22.2, −11.3 and −17.0 bp. Call differences were +14.4, +11.3 and +11.7 bp. In the core, the differences were −13.1 and +13.8 bp. In the noon comparison they were −11.6 and +11.1 bp, with seven put and 13 call supported dates. Within each prescribed segment the signs agreed, but support ranged from three to 19 dates per side. At offsets of 10 and 30 minutes, both sides' five-minute-return intervals crossed zero. The entry result chiefly describes the latest observed price movement.

The full primary timestamps provide a check on generalization. Unmatched five-minute return differences were +0.37 bp for puts and +0.48 bp for calls. Unmatched VWAP-distance differences were −0.18 and +0.10 bp. Time-only robust shares of assessable directional timestamps ranged from 12.3% to 18.0% for puts and 12.2% to 14.6% for calls. The separate configuration-only and joint time/configuration references preserve different denominators. Matching shows separation within time and configuration support. It supplies no estimate of incremental prediction on the full population. Sparse controls, the intraday path and the fixed same-spot-relative strike grid can all affect this contrast.

Within the matched population, the five-minute difference was larger for isolated robust entries (−21.9 bp puts and +16.3 bp calls, 21 and 32 dates) than stable robust entries (−9.2 bp puts and +8.3 bp calls, 20 and 24 dates). In the full timestamp sample, stable puts and calls had median five-minute returns of +3.23 and −2.47 bp, opposite the isolated medians of −3.11 and +3.28 bp. Baseline-only and unfavorable medians on both sides were around zero. The archived five-minute return existed even at unassessable primary outcome timestamps. Separate exposure tables preserve market-feature and outcome availability.

## Opening Range behavior

The archive had 71 complete six-bar Opening Ranges. Across the 145 analyzable dates, 69 complete ranges and 75 partial ranges supported the primary rank comparisons on both sides. Complete range width had a session correlation with robust share of +0.11 for puts and −0.05 for calls, with block intervals crossing zero. Range direction, closing position and the range-end close relative to VWAP also had intervals crossing zero, as did partial-range width and direction. Partial and complete ranges were analyzed separately.

At entry, relative location within the completed range separated the matched samples. Breakout direction and failed-breakout flags showed sparse changes, and retest or pullback differences were zero or near zero. Call positives had a 0.56-bar shorter outside run in 26 matched sessions, with a block interval of −1.05 to −0.12 bars. Put outside-run and inside-run differences were uncertain. Inside-range compression, the trailing high-minus-low as a fraction of OR width when all three bars stay inside, was observed on only three put and five call matched dates. The evidence is thin for path-specific claims and cannot establish intrabar sequencing.

## Indicator and Gamma context

VIX, ADD and TICK were analyzed at hypothetical 10- and 15-minute source-label delays, including Opening Range change and post-range change where exact slots exist. Primary entry VIX contrasts were small, with median matched session differences between −0.04 and +0.03 VIX points. Complete matched pairs covered 47–48 puts and 62–63 calls for VIX. ADD entry medians were +13 to +20 for puts and approximately +6 for calls. Put TICK changed from +54 to −74 across the two delay assumptions. Opening-period changes largely cancel in a same-day match. Missing pairs and results at both delays are preserved. The sample does not establish causal indicator value at an entry clock.

Same-day reported Gamma signs were comparable on 43 put and 59 call pairs, with zero median sign difference. Distance to the reported flip differed by approximately −18 bp and +15 bp in 41 put and 58 call pairs. Distances include the contemporaneous SPX movement. At 30 minutes before entry, flip-distance coverage dropped to 35 put and 53 call pairs. Source units, snapshot receipt timing, and standalone Gamma value are unresolved. Context fields never enter the causal feature data or match distance.

## Marked adverse excursion

The all-robust median conservative marked MAE, after collapsing configurations to one median per directional timestamp, was $55 for puts (491 timestamps) and $51 for calls (440). The corresponding 25th–75th percentile ranges were $38–$75 and $33–$68. In within-session/segment analysis, the median rank association with trailing 15-minute range was +0.50 for puts (42 sessions) and +0.30 for calls (33). It was +0.40 and −0.50 with signed VWAP distance. These summaries use all robust timestamps with adequate within-group variation. Quartiles describe the distribution and do not set a trading threshold.

| Primary cell group | Put count / median conservative MAE | Call count / median conservative MAE |
| --- | ---: | ---: |
| Quality-first one trade | 70 / $23 | 72 / $6 |
| Quality-first up to two | 106 / $30 | 112 / $20 |
| Earliest-first up to two | 140 / $72 | 119 / $68 |
| Baseline-only | 7,454 / $106 | 6,927 / $121 |
| Baseline net losers | 7,925 / $201 | 8,724 / $218 |
| Baseline stop-loss | 2,271 / $233 | 1,795 / $252 |

Comparisons use each group's assessable conservative observations for the medians. Groups can overlap. For example, a baseline loser may also be a stop-loss cell. Quality-first groups are hindsight-selected and risk is part of selection. Marked MAE comes from five-minute modeled spread values and can miss adverse moves within a bar.

## Counterexamples and case studies

| Date | Observation |
| --- | --- |
| October 12 | The only originally robust date that lost all robust outcomes with the 10:00 restriction. Eight robust policy cells were earlier. All 288 scheduled primary cells were assessable, with 149 baseline-only and 139 unfavorable. The range was five of six bars. An 11:55:10 put failed the baseline favorable gate and lost an estimated $208 under conservative pricing, exiting on the modeled stop. |
| April 2 | Four isolated robust cells and 268 unassessable cells. The 10:30:10 quality-first put had zero marked MAE and estimated conservative P&L of $112. No stable primary zone was available. |
| May 4 | Twenty-two stable robust cells. The 11:15:10 quality-first call had zero marked conservative MAE and estimated conservative P&L of $89. Another call within the stable population had $108 conservative marked MAE. |
| April 8 | Two distinct parent robust opportunities fit without overlap. The same session also contains a failed 11:10:10 call with a modeled conservative stop. |
| September 21 and 24 | Closest supported pair with broadly similar completed opening and early price context but different stable-zone outcomes. Matching used complete OR width, direction and closing position, plus entry VWAP distance and recent return. Day-level stability can differ under similar openings. |
| April 7 | All 288 primary cells were unassessable despite five recorded opening bars. Opening coverage alone was insufficient to assess a trade. |

The external chart set contains the seven case charts, four matched-association charts, and separate MAE and indicator-timing charts. Prices in the cases are model estimates. Outcomes and selection flags are retrospective. SPX bars are market observations subject to the source-clock audit.

## Validation and open questions

All 38 Track B tests passed, including eight new tests for feature causality, timing gaps, matching and deterministic resampling. The full run reproduced the parent scheduled, assessable, favorable, robust and stable-date totals. Independent checks verified all 53,280 unique policy cells, the exit clock and comparison boundary, 4,440 causal stacks with five lags, no directional timestamp reuse by either matcher, and 13 well-formed SVGs. Three dates regenerated exactly from generated parent artifacts, including October 12. The report and manifests record the versions and assumptions. [Reproduction and artifact paths](README.md)

The highest-priority unresolved issues are indicator availability and outcome-label sensitivity to the inherited pricing clock, the limited fraction of robust timestamps with supported negative matches, and executable option quotes. The selected spread grid can couple spot displacement with strike distance or premium. Adjacent timestamps and overlapping holdings introduce shared outcomes. The opened sample provided both discovery and analysis. Corrections for multiple comparisons and independent validation are outside this study. Proposed follow-ups include supporting and contradictory observations. [Candidate hypotheses](hypotheses.md)
