# MR007 final research report

MR007 preregistered the hypotheses in `0ffc263fbc8c9a71a39026c6f0b0e7e2e92b0936`, froze the SPX analysis in `99f39bffd254a876268534f76086493cf5772449`, and only then opened the unchanged MR006-S01 label and admission files. The study covered 148 previously opened sessions, 3,552 market timestamps, 21,312 spread cells, and 112,356 chronological entries across 792 distinct policy and signal books. The full book count treats each spread, VIX clock, price scenario and cap independently. [Frozen market findings](market-findings.md) · [Artifacts and reproduction](README.md)

## Primary observed-market results

| 30-minute contrast | Matched dates | Difference | 95% session-block interval | Holm p | Verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| H01 repeated boundary tests, put-side adverse excursion | 131 | −1.65 bp | −3.69 to −0.05 | 0.075 | Inconclusive |
| H02 consolidation break, direction-signed return | 99 | −3.11 bp | −4.49 to −1.78 | 0.0000115 | Contrary to predicted follow-through |

**H01.** The all-morning point estimate showed lower downside across all three periods. In the 10:00–11:00 core the estimate reversed to +0.81 bp on 75 dates, with an interval spanning zero. The call analogue was +1.09 bp of adverse upside at 30 minutes. On 115 dates with an eligible fixed market boundary, put-side boundary penetrations were 7.98 percentage points more frequent after repeated testing at 30 minutes [1.14, 14.68]. A nearby level may be crossed more often even with smaller absolute declines. The put MAE contrasts at 90, 120 minutes and the variable deadline were −1.12, −1.30 and −1.09 bp. Only the exploratory 120-minute percentile interval excluded zero.

**H02.** Relative follow-through was weaker for upward breaks (−2.00 bp) and downward breaks (−4.39 bp), in all three chronological periods and the core (−3.38 bp). The raw signed return median was +1.29 bp, so the adverse comparison does not imply that the typical raw price path reversed. Restricting to prior-consolidation controls strengthened the contrast to −7.31 bp on 65 dates. Differences remained negative at 90 minutes (−2.62 bp), 120 minutes (−2.59 bp) and the variable deadline (−3.39 bp). This is a conditional association on previously studied dates. Entry-time selection and prevailing path direction remain possible explanations.

## Longer-horizon risk on the complete SPX population

| Horizon | Complete SPX paths | Median downside / upside adverse excursion | Downside / upside market-level penetration |
| --- | ---: | ---: | --- |
| 30 minutes | 3,552 | 8.63 / 9.50 bp | 895/2,297 · 909/2,083 |
| 90 minutes | 3,550 | 14.57 / 15.56 bp | 1,226/2,296 · 1,219/2,081 |
| 120 minutes | 3,544 | 16.67 / 17.67 bp | 1,307/2,296 · 1,286/2,075 |
| Last observable mark before 15:00 | 3,528 | 21.32 / 22.28 bp | 1,453/2,293 · 1,411/2,062 |

Both sides use the same underlying market sequence, with separate adverse extrema and fixed pre-entry market levels. Boundary rates use only paths with an eligible boundary. The variable horizon had a 237.5-minute median and 147 dates with complete support. Its duration differs by entry time. One date had an intervening gap on every variable path. All 148 dates and 3,552 entries had complete SPX through 60 minutes regardless of option assessability. The full market tables include 5-, 10-, 15- and 60-minute observations, favorable excursions, close returns and core splits.

## Frozen labels and market associations

At the original VIX clock, 19,234 of 21,312 A/D cells were jointly assessable under baseline and conservative pricing for each policy. Counts below use that exact common support. When either policy could not be assessed, the separate group preserved both labels, including 26 cells that were robust under the other policy.

| Reference versus D | Both robust | Reference only | D only | Baseline-only in either | Unfavorable under both | Incomplete paired support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 1,800 | 235 | 490 | 8,275 | 8,434 | 2,078 |
| Legacy 75% | 1,975 | 93 | 299 | 7,723 | 8,924 | 2,298 |

For A versus D at the delayed VIX clock, 1,798 cells were jointly robust, 236 A-only and 516 D-only. At the directional-timestamp unit on original-clock supported configurations, 715 were robust under both, 65 A-only and 206 D-only. Both at timestamp level can reflect different spreads. The external table separately identifies common exact configurations. Core, side, and clock denominators remain separate.

Original-clock D-only robust calls and puts had median 30-minute signed moves of +10.13 and +10.30 bp, smaller than A-only's +20.23 and +17.03 bp. Yet D-only adverse excursions were also small, at 1.33 and 1.08 bp, compared with 16.56 and 17.50 bp for jointly unfavorable calls and puts. Common-session/time comparisons with the unfavorable cohort gave similar directions on sparse overlapping support, from 8 to 28 dates for the different robust cohorts. These contrasts describe market paths selected by future outcomes. They do not establish a pre-entry signal or isolate option time decay.

Conditioning on session, time segment and spread, the put repeated-tests robust-rate contrast shrank from +4.49 percentage points under A to +1.22 under D and +1.01 under legacy. D's interval included zero under both VIX clocks. Call Consolidation retained a positive robust-rate contrast under A (+5.57), D (+4.89) and legacy (+4.97), and was +4.00 under D's delayed clock. Put Continuation remained negative under all three policies despite its market-only 30-minute adverse estimate of −0.84 bp with an interval spanning zero. Consolidation-break label contrasts were inconclusive by side. The option associations are exploratory and carry no independent validation.

## Frozen variants and actual second positions

The table shows the designated d10w10 Policy D books on the original VIX clock. The P&L columns are separate baseline and conservative modeled assessed subtotals. The actual second-position column comes directly from the baseline two-trade ledger. Observed risk uses all applicable entry paths at a fixed 30 minutes whether a position closed earlier or later.

| Variant | Observed 30-min adverse effect vs time reference | One trade baseline / conservative | Two trades baseline / conservative | Actual second trades (baseline) |
| --- | ---: | ---: | ---: | ---: |
| E01 Call Consolidation | +0.72 bp | +$3,277 / −$13,803 | +$3,322 / −$16,928 | 14, +$45 |
| E02 Put Consolidation | +0.80 bp | −$1,676 / −$10,948 | −$1,800 / −$14,750 | 11, −$125 |
| E03 Put Continuation | −0.84 bp | −$5,115 / −$13,889 | −$5,699 / −$17,681 | 18, −$584 |
| E04-D1 Call +5 min | +1.00 bp | +$4,414 / −$13,865 | +$4,472 / −$16,180 | 8, +$58 |
| E04-D2 Call +10 min | +0.13 bp | +$3,390 / −$14,046 | +$3,446 / −$16,667 | 10, +$57 |
| E04-P1 Call +5 min, persistent | +1.04 bp | +$4,133 / −$8,331 | +$3,638 / −$9,492 | 3, −$495 |
| E04-P2 Call +10 min, persistent | +1.79 bp | +$1,964 / −$5,647 | +$2,274 / −$5,787 | 2, +$310 |

The raw adverse comparisons use the frozen due marks and appropriate time references. Some variants had lower adverse risk over one horizon and higher risk over another. E01 one-trade market paths had the same 9.16, 15.39, 17.39 and 21.70 bp adverse medians at 30, 90, 120 and deadline under A, D and legacy, while modeled P&L differed. E02's one-trade adverse medians were lower than E01's at every shown horizon, and its Policy D baseline lost money. E03's one-trade median adverse excursion rose to 27.54 bp by the deadline, compared with 21.70 for E01. These comparisons leave payoff, holding and pricing as material factors. The 39 actual E01 second positions in the conservative two-trade book lost $3,126. Small and stress-sensitive second-position samples provide weak evidence for incremental value. See the external book table for all clocks, caps, spreads, controls, unresolved exits and exact book and trade denominators.

## Selected afternoon positions

The original-clock E01 d10w10 D **one-trade** baseline book admitted 115 positions. Confirmed survivors at 12:00, 13:00, 14:00 and the liquidation proxy were 82, 56, 36 and 16. One unresolved position separately blocked admission through all checkpoints. The conservative book admitted 115 positions with 50, 24, 14 and six confirmed survivors and two unresolved at each checkpoint. For the two-trade books the confirmed counts were 96/64/38/17 baseline and 77/40/23/10 conservative, with one and two unresolved, respectively.

Among the baseline one-trade survivors with complete SPX paths, median adverse upside from the preceding checkpoint mark to the last pre-15:00 mark was 14.85 bp from noon, 11.46 from 13:00 and 6.53 from 14:00. Conservative medians were 14.71, 11.11 and 10.72 bp on their distinct survivors. These fixed market observations extend to the deadline even if an individual survivor exited earlier. From morning entry to deadline, the conservative 13:00 survivors' median adverse excursion was 9.26 bp versus 20.95 bp in the baseline survivors despite identical one-trade entry risk distributions overall. Survival is price- and policy-selected. For example, the median prior 15-minute range was close to 12 bp across all baseline E01 one-trade entries and the 13:00 and 14:00 subsets. These data give little support for using that entry-time range alone to identify afternoon survivors. Modeled median baseline Gamma among confirmed survivors was −0.39 at 13:00, −0.63 at 14:00 and −1.24 at the liquidation proxy, in dollars per SPX point squared. It comes from the archived option model. [Full afternoon risk tables](README.md#external-outputs)

## Recommendations and limits

Keep D as the user-defined primary option research policy and retain A and legacy as controls. Retain the one-trade view as the main chronological comparison and report actual second positions separately. H01 warrants further fixed-definition observation with attention to the core-window reversal and nearby boundary distance. The frozen comparisons argue against treating H02 as positive relative follow-through. Call Consolidation's label association and mixed market-risk evidence can remain descriptive research findings. These results leave production entry rules, executable performance, and independent validation unestablished.

MR007 reuses the same session archive that informed MR006. Fixed SPX paths use observed OHLC with generated completion and availability timestamps, and intrabar ordering and authoritative feed receipts are unknown. Option P&L and Gamma are model estimates, pricing-clock delays are hypothetical, unresolved outcomes remain explicit, and supported comparisons cannot recover conditions in sealed sessions. Preserve the holdout and all prior results. [Validation and reproduction](README.md)

## Verification

All 73 Track B tests passed, including nine MR007 tests for forward gaps, strict pre-deadline marks, future-data isolation, break-direction references, signal persistence, label assessability and actual second admissions. Three market rerun days reproduced byte for byte after decompression. An independent audit matched all 148 parent day fingerprints, exact policy labels and all 112,356 archived admissions and modeled outcomes. There were 144 dates with any admission among the selected books. Four zero-admission dates remained in coverage. Every external output has a stage manifest fingerprint.
