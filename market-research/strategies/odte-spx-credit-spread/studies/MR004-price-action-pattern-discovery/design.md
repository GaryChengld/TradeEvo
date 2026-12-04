# MR004 design

Freeze MR002-S01 fixed policies, strikes, quality gates and 13:00 ET deadline. Read only the fingerprinted generated MR001 through MR003 inputs for the 148 opened dates. The primary interval is 10:00 inclusive to noon exclusive, with a 10:00–11:00 core and 12:00–12:30 comparison. Preserve pre-10:00 candles. This is exploratory work on the same archive.

## H04 before interpretation

Keep the parent SPX valuation clocks and strikes. At the mark for nominal time T, look up the parent-accepted VIX at source label T, T−5, T−10 or T−15 minutes. A hypothetical release is source label plus the chosen delay plus the original ten seconds. Use the exact scheduled source slot, with no carry, interpolation or stale fallback. Retain rejection and missing counts. Parent acceptance is based on past and current inputs. OHLC ambiguity proxies use the previous scheduled mark's allowed VIX as in the parent. The last eligible liquidation mark remains 12:55:10. Recompute the unchanged baseline and conservative pricing cases for qualification. Preserve original labels and verify the zero-delay replay. Rebuild primary and extended stable zones with the parent rules. Keep baseline-unassessable and conservative-unassessable distinct. Compare paired credit, P&L and MAE, transitions for all scheduled cells, candidate and zone retention, first opportunity times, and session coverage. For zone retention use same-side stable zones sharing at least one original constituent, and report constituent retention separately.

Treat more than 10% loss of original robust cells, a five percentage-point absolute shift in robust day coverage, or a direction reversal of the primary association with intervals on opposing sides of zero as a material label sensitivity for interpretation. These are reporting cutoffs, not opportunity gates.

## H01 patterns and follow-through

Fixed descriptive bands of 5 bp and 10 bp distinguish near-flat and directional moves without fitting outcomes. The prior trend is the 25-minute close-to-close movement ending five minutes before entry. The following signed move uses the most recent five minutes. Definitions are mutually exclusive, in this order.

| Pattern | Observable definition at entry |
| --- | --- |
| Consolidation | Absolute 30-minute return at most 10 bp, absolute five-minute return below 5 bp, and 15-minute high-low range at most 15 bp. |
| Continuation | Prior trend magnitude at least 10 bp and five-minute move at least 5 bp in that direction. |
| Pullback | Prior trend magnitude at least 10 bp and opposite five-minute move at least 5 bp but smaller than the prior trend. |
| Reversal | Prior trend magnitude at least 10 bp and opposite five-minute move at least 5 bp at least as large as the prior trend. |
| Stabilization | Prior trend magnitude at least 10 bp and most recent five minutes moved less than 5 bp. |
| Sideways or other | Other fully observed histories. |
| Missing history | One or more required exact, contiguous source slots absent. |

These are entry-time descriptions. A pullback or reversal label makes no assertion about later price. Compare both signed-market and trade-signed follow-through at 5, 10, 15, 30 and 60 minutes, requiring all intervening completed SPX bars. Compare adverse extremes over the same fixed horizons. For 15/30/60 minutes estimate spread-value changes holding entry VIX constant, first with unchanged spot and then with the observed horizon spot. The latter minus the former is a conditional spot contribution, including its interaction with shorter expiry. This model comparison describes terminal values before fees under a fixed path horizon. It does not identify a realized causal source of profit.

## H02 and H03

Use complete versus partial Opening Range cohorts. Analyze complete OR state above/inside/below jointly with VWAP sign, VWAP slope, the sign of the recent move and time. Report partial observed range position separately since the unobserved extremes could change that state. Adjust complete OR contrasts by comparison within session, side, time segment, absolute 5-minute return bands, signed VWAP distance bands, spread and policy. Compare inside to outside groups with real overlap. Report overlap and descriptive differences.

Compute trailing 5/10/15/30-minute OHLC ranges in bp, 15-minute return RMS, signed efficiency, mean adjacent candle range overlap, and recent 15-minute range versus preceding 15-minute range. Test normalized range continuously against modeled marked MAE, normalized return, P&L, stop and robust outcomes, and fixed common-horizon underlying and modeled adverse excursion. Compare stable and isolated as separate strata. Retain coverage and test whether the risk relationship remains when realized hold stops determining the horizon.

## Controls and matching audit

The full candidate-policy cell is the unit for cost and configuration comparisons. Deduplicate same-direction timestamps with MR003 precedence for opportunity-time comparisons and give trading dates equal weight for session summaries. Baseline-only splits into conservative failure and conservative uncertainty. Document full, deduplicated, matched, strictly matched and unmatched robust samples. Within the same session, side, time segment, spread and exit policy, compare near-time matches with the evaluated feature omitted from distance. Use both forward and reverse greedy ordering and a control with overlap on signed entry strike distance, entry credit, VIX and remaining expiry. Conditions and differences use only data observable at entry plus retrospective class labels. Neither P&L nor realized hold or MAE enters a match distance.

Pattern statistics use unconditional and same-date, same-side, same-segment, same-configuration internal references. Track marginal above/below OR contrasts under additional controls and label low common support. Use chronological April–June, July–September and October–November comparisons, plus circular five-session block resamples. Treat intervals and feature families as exploratory, with a Holm adjustment for the prespecified pattern opportunity comparisons. No subset constitutes independent validation.

Select charts by the largest number of available pre-10:00 and post-entry observations, then nearest to the pattern's median 15-minute range, then chronological order, with fixed supportive and unfavorable classes. Preserve source bars and mark all examples retrospectively.

## Supplemental control estimands

Split patterns by whether the preceding 25-minute trend and final five-minute move align with the spread direction. Positive SPX moves align with puts and negative moves align with calls. Use observed SPX follow-through at the same five fixed horizons.

For the full-population controls, compare robust and unfavorable cells inside the same session, side, entry segment, spread and policy. Add a five-point strike-rounding excess split at 2.5 points, credit bands split at 0.30, 0.60 and 1.00 points, 15-minute remaining-expiry buckets, and five-point entry VIX buckets. Report coverage among both outcome groups, equal-session contrasts, and the 30-minute trade-signed underlying difference. Recompute at the original and 15-minute clocks. The matching sensitivity checks additionally cap strike distance differences at 2.5 points, credit differences at 0.30 points, expiry differences at 10 minutes and VIX differences at 2.0 points. These operational bins and tolerances use entry quantities and do not change any opportunity quality gate.
