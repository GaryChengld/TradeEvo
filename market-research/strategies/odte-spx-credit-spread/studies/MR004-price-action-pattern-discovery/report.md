# MR004 research report

## Scope

The approved generated archive covers April 1 through November 24, 2026. The study uses 148 opened dates, 145 analyzable under the parent pricing alignment, 42,624 scheduled primary cells and 10,656 noon-comparison cells. Each cell is a spread configuration and fixed exit policy at an eligible directional entry. There are 4,440 distinct market timestamps across both intervals, with outcomes and causal features in separate datasets. Sources include the frozen parent study at `c3f1316df999f86dd5863c475b149fadbd97beb9`. No raw or sealed session content was opened.

SPX is observed in completed five-minute bars. Spread values, P&L and MAE are model estimates. Qualification and fixed-policy outcomes label historical candidates retrospectively. The observed horizon summaries use subsequent SPX only as outcomes and require each intervening bar. Fixed strategy exits remain capped before 13:00. Some extended-window observed SPX horizons continue past 13:00 as an explanatory comparison.

The reported unit, missing slots and denominator vary by analysis. Favorable rates use baseline-assessable cells, and robust and stable rates use paired-assessable cells. Baseline-favorable cells with an unassessable conservative result are separate from confirmed conservative failures. Directional-timestamp summaries apply the stable, isolated, baseline-only, unfavorable, unassessable precedence. Matched effects and conditioned comparisons weight supported dates equally. Signal development and independent validation require separate work. [Design and definitions](design.md)

## H04 — Pricing clock robustness

**Supported for further experimentation.** The exact 15-minute hypothetical VIX delay retained 89.7% of original robust primary cells, crossing the predeclared 10% loss cutoff. The 5- and 10-minute delays retained 91.9% and 90.2%. All delays had similar aggregate robust opportunity coverage (141–142 of 145 days), and the median first opportunity stayed at 10:10:10. Only 188 of the original 217 stable zones overlapped a new stable zone at 15 minutes. Among original robust cells that remained paired-assessable, the same delay retained 95.3%. Early missing VIX slots and changing model outcomes both contribute to label turnover. The full-block five-minute-return effects kept their directions across clocks. The retained result is exploratory under unresolved archived source receipt times. [H04 estimates and mark coverage](pricing-clock.md)

## H01 — Trend, pullback and reversal

**Supported for further experimentation in the narrower call-consolidation comparison.** The tested prior trend and latest move also identify populations with low robust prevalence. They supply weak evidence for a general entry-time reversal or continuation effect.

| Primary pattern | Put robust / paired | Call robust / paired | Put / call share of all robust cells |
| --- | ---: | ---: | ---: |
| Consolidation | 372 / 4,092 (9.1%) | 447 / 4,092 (10.9%) | 17.3% / 22.5% |
| Continuation | 204 / 2,217 (9.2%) | 211 / 2,219 (9.5%) | 9.5% / 10.6% |
| Pullback | 206 / 1,750 (11.8%) | 184 / 1,750 (10.5%) | 9.6% / 9.3% |
| Reversal | 24 / 189 (12.7%) | 9 / 189 (4.8%) | 1.1% / 0.5% |
| Stabilization | 567 / 4,695 (12.1%) | 413 / 4,697 (8.8%) | 26.3% / 20.8% |
| Sideways or other | 621 / 5,277 (11.8%) | 606 / 5,280 (11.5%) | 28.8% / 30.5% |

Each side had 1,212 assessable cells with incomplete pattern history. These were retained as a separate group. The call-consolidation excess was +5.6 percentage points in the same-session, time segment, spread, and policy comparison (95% block interval +2.4 to +9.1 points, 114 dates, Holm-adjusted p approximately 0.011). The excess stayed between +4.5 and +5.5 points under delayed clocks and was positive in all three chronological blocks. The crude rate is 10.9% against approximately 10.2% for all paired-assessable calls. The estimated contrast therefore depends on the time and configuration reference. The pattern reached robust outcomes on 51 of 148 opened dates.

Put continuation was below its same-context reference by 6.9 points (interval −10.7 to −3.3, 119 dates, Holm p approximately 0.004). It stayed negative across chronological blocks and delayed clocks. Put pullback lost most of its small positive difference with delayed clocks. Both reversal groups were rare, and the put reversal rate of 12.7% covered just 1.1% of put robust cells. These comparisons give no basis for a generic pullback or reversal entry rule.

The full timestamp population preserves the MR003 split. Stable put / call median pre-entry five-minute returns were +3.23 / −2.47 bp. Isolated put / call values were −3.11 / +3.28 bp. Unfavorable medians were near zero. Stable and isolated opportunities both tended to see subsequent movement in the spread's favor. At 30 minutes the trade-signed median was +17.1 and +15.6 bp for stable and isolated puts (323 and 168 timestamps) and +18.4 and +16.9 bp for calls (244 and 196). Unfavorable medians were −9.8 bp and −10.8 bp. In continuation cases, observed 30-minute SPX movement aligned with the prior trend for the stable robust groups at the median, while isolated robust groups moved against the prior trend. This helps explain why one short return pattern fits neither class uniformly.

A 30-minute terminal repricing held entry VIX fixed and compared unchanged spot with the observed terminal spot. In stable robust timestamps with a supported price path, the median spot contribution was about $76 for puts and $92 for calls, alongside about $11 and $15 of fixed-spot carry. In unfavorable timestamps the median spot contribution was negative despite positive carry. These are descriptive counterfactual mark changes before costs. The same data helped create the retrospective labels, so the forward price difference can partly reflect the definition of an opportunity. It cannot establish the cause of realized profits.

## H02 — Dynamic Opening Range and VWAP

**Inconclusive.** The strongest complete-range comparison after controlling for signed recent return, VWAP distance, time and spread/policy was for calls below the range versus the other states. It was −19.6 percentage points (block interval −35.3 to −8.0) on 17 dates, with 150 paired focal cells. Complete-range call-above and put-below contrasts had their lower interval endpoints at zero. The complete-range call-below contrast was -20.8 points at the 15-minute clock, based on 20 supported dates. Comparing inside versus outside yielded wider intervals. Partial ranges carry separately labeled observed extrema. Their above-range call contrast was positive with sparse support, and a missing opening bar could have changed state assignment.

The joint tables expose SPX position, VWAP sign and slope, recent SPX direction, range width, duration outside the range, observed return inside, and observed pullback and retest. More restrictive controls substantially reduce overlap. These coarse bins leave within-bin differences and do not identify an incremental effect beyond all continuous market context. OR position, breakout, and retest remain exploratory descriptors. [Methods and overlap rules](design.md)

## H03 — Range contraction and adverse excursion

**Not supported as a general risk relationship.** The pooled association of trailing 15-minute range with marked MAE was about +0.15 for puts and +0.14 for calls. The equal-session, within-configuration and time comparison gave -0.052 for puts (95% block interval -0.092 to -0.010, 19,441 cells) and +0.073 for calls (+0.026 to +0.116, 19,449 cells). The signs persisted across all three chronological periods and the 15-minute VIX delay, though the call association weakened in the latest period. Session, time, and configuration composition matter to the apparent pooled risk effect.

| 15-minute range association | Put mean within-stratum rho (95% interval) | Call mean within-stratum rho (95% interval) |
| --- | --- | --- |
| Observed 30-minute SPX adverse excursion | -0.063 [-0.111, -0.010] | +0.019 [-0.027, +0.063] |
| Modeled 30-minute fixed-horizon MAE | -0.069 [-0.123, -0.012] | -0.004 [-0.058, +0.050] |
| Baseline fixed-policy stop-loss | -0.162 [-0.232, -0.094] | -0.020 [-0.073, +0.029] |
| Robust outcomes on paired support | +0.010 [-0.043, +0.059] | -0.139 [-0.196, -0.084] |

The range-contraction ratio was close to zero in its association with observed 30-minute adverse SPX on both sides. For calls, the one-bar range had a small positive observed fixed-30-minute risk relationship (+0.059, interval +0.017 to +0.099). Longer call ranges were less consistent. Puts had negative observed 30-minute risk associations across all four lookbacks. The subgroup tables retain stable and isolated cases. Many robust cells had identical zero baseline marked MAE, so within-configuration rank comparisons needed variation that was absent. For underlying 30-minute adverse SPX, stable groups had only 51 put and 35 call dates with enough variation; isolated groups had eight and 14. These sparse comparisons do not reproduce MR003's robust-only conservative MAE result as a broad fixed-horizon relationship. The full risk files also show dollar P&L, normalized return on risk, candle overlap, directional efficiency and VWAP displacement.

## Why MR003 matching differs

| Primary five-minute difference | Put | Call |
| --- | ---: | ---: |
| All directional timestamps, pooled robust minus unfavorable | +0.37 bp | +0.48 bp |
| All directional timestamps, equal-weight supported sessions | -2.44 bp | +3.07 bp |
| MR003 matched | -15.48 bp, 50 pairs | +12.46 bp, 65 pairs |
| Evaluated return omitted from matching distance | -15.48 bp, 50 pairs | +12.46 bp, 65 pairs |
| Reverse matching order with the return omitted | -14.30 bp, 50 pairs | +12.31 bp, 64 pairs |
| Strict timing and entry-pricing controls with the return omitted | -13.51 bp, 23 pairs | +17.21 bp, 28 pairs |
| Same pricing controls under 15-minute VIX delay | -11.33 bp, 24 pairs | +17.31 bp, 25 pairs |

Primary matching kept 50 of 491 robust put timestamps and 65 of 440 robust call timestamps. Of the unmatched robust timestamps, median recent returns were +0.69 bp for puts and +1.01 bp for calls, versus -3.81 and +1.87 bp in the robust matched subset. The matched unfavorable timestamps had +8.81 and -9.58 bp medians, away from the near-zero full unfavorable medians. Matched cells also had higher modeled entry credits. Matched robust medians were 2.62 and 2.72 points versus 2.02 and 2.02 at deduplicated robust timestamps. Matched coverage and configuration distributions differ from the overall scheduled sample. The full audit includes opening completeness, VIX, strike distance, time and configuration counts. Omitting the recent-return distance yielded the same five-minute comparison under the original matching order. This rules out the distance term by itself as an explanation. Matching selects timestamps with comparable unfavorable controls in a short time window, and the full-population and matched comparisons weight different outcomes and strata.

Using all available cells within same-date, time, side, spread and policy strata gave -9.62 and +10.15 bp. Further controlling by strike-rounding excess, credit, expiry and VIX bins gave -11.51 and +15.38 bp, across 17 and 28 dates. This overlap retained only 2.4% and 4.9% of robust cells. With 15-minute-delayed VIX, the price-controlled results retained the signs (-10.87 and +17.73 bp). Underlying 30-minute trade-signed differences in the original price-controlled overlap were +17.70 bp for puts and +24.09 bp for calls. Pricing and grid differences alone do not account for the direction of the supported contrast. Limited overlap and counterfactual model labels constrain how far it can be generalized.

## Representative cases

The deterministic case gallery contains robust and unfavorable net-losing examples for both sides in continuation, pullback, reversal and consolidation, with opening observations and separately marked modeled events.

- On October 13 at 10:45:10 ET, the selected call consolidation cell was stable robust with model net P&L +$159 and baseline marked MAE $0. The selected July 6 call consolidation at 11:20:10 lost an estimated $118 with $119 marked MAE, despite a similar 15-minute range (9.7 versus 10.0 bp).
- On June 17 at 10:35:10, the selected pullback produced a baseline net loss of $263 for the put and a modeled gain of $105 for the call under the respective frozen spreads. The call ceased to qualify as robust in the 15-minute clock scenario.
- Both long and short directional paths occur inside each pattern family. For example, aligned prior call trends followed by an opposing latest move had a pooled pullback robust rate of 13.2%, versus 7.7% when the prior trend opposed the call. This is an internal comparison among the frozen candidates and carries no independent validation.

## Experiments suitable for separate preregistration

1. **Call consolidation opportunity prevalence.** Freeze the current definition, the paired denominator, and the same-time and configuration reference. Test adverse SPX and pricing-clock risk alongside prevalence. Preserve failures like July 6 and track the fraction of the full robust population covered.
2. **Put continuation as a low-prevalence comparison.** Compare with call consolidation and a broad time/configuration reference. Retain prior trend direction and stable versus isolated strata. Include fixed-horizon observed SPX and both original and delayed model labels.

The data do not support using a simple range-contraction filter as a general MAE control. Dynamic OR position has suggestive evidence on restricted support, which is too sparse to treat as a primary experiment population on its own.

## Validation

All 45 Track B tests passed. The replay reproduced frozen statuses, credits and fixed policy outcomes and was identical on three smoke-to-full dates. Verified hashes for all 148 daily pricing artifacts and checked all 53,280 unique cells against the frozen timing boundaries. Reconstructed features and forward observations for three dates exactly from approved generated documents. Checked all 3,672 alternate match pairs for metadata, time, and duplicate directional timestamp use. Validated all 16 case SVGs. The report records original and sensitivity labels separately. Prior study runs and the Track A scope are preserved. [Run IDs, outputs and reproduction](README.md)
