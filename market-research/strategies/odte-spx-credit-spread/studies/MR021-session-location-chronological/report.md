# MR021 Session Price Location Chronological Entry Experiment

**Put E01 is V02 Promising but Inconclusive. Call E02 is V03 Not Practically Supported.** Put passed every practical price-risk gate against Time-only and had +$11.38 Baseline expectancy. It trailed causal Control B in both pricing scenarios. Call lowered 15-minute risk against Time-only, with a reduction below the 2-point practical gate. Its Baseline expectancy was +$5.52 and the absolute lower contractual bound was negative. Neither passed every preregistered gate.

## Sources and admission

The archive reconciled 148 scheduled dates, 3,552 morning marks, 7,104 construction attempts, 5,195 exact positions (2,827 Put, 2,368 Call), 888 logical book-days, and 1,776 scenario days. Complete opening history remains 71 dates, incomplete 77. Formula parity held on all 3,552 decisions. A separate post-freeze audit reconstructed the running extrema from authorized completed bars and agreed at every mark. PCV2 width 10, exact archived strikes, one admission per independent book and Policy D were preserved.

| Admission measure | Put lower quarter ≤0.25 | Call upper quarter ≥0.75 |
| --- | ---: | ---: |
| True / location-known | 818 / 3,552 | 1,318 / 3,552 |
| True and PCV2-feasible | 652 | 861 |
| True and common-eligible | 617 | 796 |
| Episodes, fresh / location-left-censored | 222, 191 / 31 | 249, 188 / 61 |
| Inside quarter at first common history mark | 31 dates | 52 dates |
| Admitted after an earlier infeasible mark in the episode | 13 | 34 |
| First-feasible candidate admissions | 87 | 109 |
| Time-only A admissions | 144 | 144 |
| Causal medoid B admissions | 80 | 74 |

Common history excluded all 148 marks at 10:00:10 and 77 at 10:05:10 on each side. Location was known on all 225 excluded timestamps. Of these, 189 Put and 156 Call positions were feasible, including 35 qualifying Put and 65 qualifying Call cells. The identity-level exclusion audit is in the decision ledger. Location episode origins use the full morning location tape. The first-common-support inside-quarter flag records entry-support left censoring separately.

Both B books had exactly 20 warmup days, 128 donor-supported days and zero post-warmup insufficient-donor days. Templates yielded 48 neither-admission responses for Put B and 54 for Call B. Put B used seven segment/range combinations and Call B used four. The most frequent template was 10:15–10:30 and ≥20 points (47 Put, 43 Call). Baseline median entries were 10:10:10 in A and 10:15:10 in B and both candidate books. Mean trailing 30-minute ranges were 24.03 / 25.36 / 25.62 Put and 24.73 / 25.13 / 27.34 Call (E / A / B). The historical medoid improved some timing comparability, with remaining differences in range, location, and date selection.

## Book performance

Dollars per resolved trade for expectancy. B bounds and means use its 128-day supported calendar. The 20 unsupported B warmup days retain null payoffs and bounds in full-148 reporting.

| Book | Admissions | Baseline resolved | Baseline known net | Baseline expectancy | Baseline schedule bounds | Conservative resolved | Conservative known net | Conservative expectancy | Conservative schedule bounds |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- |
| P-E01 | 87 | 87 | $990.00 | $11.38 | [$990.00, $990.00] | 87 | -$4,551.62 | -$52.32 | [-$4,551.62, -$4,551.62] |
| P-A | 144 | 142 | -$1,003.04 | -$7.06 | [-$2,790.02, -$790.02] | 142 | -$7,121.25 | -$50.15 | [-$8,956.58, -$6,956.58] |
| P-B | 80 | 80 | $1,028.91 | $12.86 | [$1,028.91, $1,028.91] | 80 | -$3,331.95 | -$41.65 | [-$3,331.95, -$3,331.95] |
| C-E02 | 109 | 108 | $595.76 | $5.52 | [-$288.33, $711.67] | 107 | -$6,445.83 | -$60.24 | [-$8,273.37, -$6,273.37] |
| C-A | 144 | 143 | -$1,212.10 | -$8.48 | [-$2,104.84, -$1,104.84] | 143 | -$8,730.64 | -$61.05 | [-$9,645.51, -$8,645.51] |
| C-B | 74 | 74 | -$69.76 | -$0.94 | [-$69.76, -$69.76] | 74 | -$4,779.97 | -$64.59 | [-$4,779.97, -$4,779.97] |

No stressed entry was infeasible among the frozen admissions. The archive preserves contractual risk, costs, holding intervals, exit transitions, win/loss break-even, planned and actual stops, and incomplete drawdown states. Baseline candidate drawdowns were $897.73 Put and $629.45 Call, versus $2,066.81 / $682.39 for Put A/B and $1,551.29 / $1,239.83 for Call A/B. Call candidate and both A drawdowns have missing outcomes. These figures are modeled research observations.

## Paired schedule and risk results

| Candidate − control | S1/S2 dates | Identified paired days | S3 resolved shared entries by date | Baseline complete-case $/day [95% CI] | Baseline bounds $/day | P Holm | Conservative known $/day [bounds] |
| --- | ---: | ---: | ---: | --- | --- | ---: | --- |
| Put − A | 148 | 146 | 87 | +13.65 [−1.15, +28.99] | [+12.03, +25.54] | .125 | +17.36 [+16.25, +29.76] |
| Put − B | 128 | 128 | 48 | −2.87 [−19.85, +14.42] | [−2.87, −2.87] | .626 | −6.62 [−6.62, −6.62] |
| Call − A | 148 | 147 | 108 | +12.30 [+1.19, +24.36] | [+5.52, +19.03] | .074 | +15.44 [+9.27, +16.03] |
| Call − B | 128 | 128 | 55 | +6.09 [−7.94, +21.64] | [+6.09, +6.09] | .429 | −5.46 [−12.61, −4.80] |

All four Baseline payoff effects missed the +$15 practical point estimate and lower-bound gates and the adjusted statistical gate. Against A, known contributions across the 148 scheduled dates were +$13.47/day Put and +$12.22/day Call. The arithmetic contractual bounds and nominal block intervals answer different questions.

| Candidate − control | Paired risk dates | 15m adverse points [95% CI] | R Holm | Strict >10-point difference | P95 difference bp [95% CI] | Strict >20-point difference | 30 / 60 / 120m points |
| --- | ---: | --- | ---: | ---: | --- | ---: | --- |
| Put − A | 87 | −2.08 [−3.96, −0.27] | .037 | −8.05 pp | −15.04 [−29.35, +2.50] | −3.45 pp | −3.44 / −5.43 / −7.75 |
| Put − B | 48 | −0.21 [−3.16, +2.89] | .446 | −2.08 pp | +2.26 [−17.09, +24.49] | +6.25 pp | −0.89 / −2.79 / −4.34 |
| Call − A | 109 | −1.52 [−2.59, −0.54] | .008 | −3.67 pp | −12.58 [−20.64, −1.37] | −5.50 pp | −2.29 / −3.41 / −5.13 |
| Call − B | 55 | −0.99 [−3.25, +0.80] | .333 | −5.45 pp | −7.98 [−19.73, +10.58] | −1.82 pp | −2.21 / −4.29 / −4.94 |

Call versus B improved at longer horizons in exploratory comparisons. Put versus B also showed larger differences at longer horizons, with substantial uncertainty and worse 15-minute tail point estimates. None triggered the registered primary tail flag. Those passing flags do not remove uncertainty. Market risk horizons can extend beyond archived position exits.

## Frozen gate audit

P means pass, F means fail. Both candidates met the minimum admission dates, resolved trades, assessment fraction, strictly positive known Baseline P&L and positive contribution in two periods. Put passed both absolute expectancy and lower-bound gates. Call failed both.

| Per-reference gate | Put − A | Put − B | Call − A | Call − B |
| --- | --- | --- | --- | --- |
| S3 ≥25 and identified calendar ≥110 | P | P | P | P |
| Mean Baseline ≥$15 | F | F | F | F |
| Nominal Baseline CI lower >0 | F | F | P | F |
| Paired contractual lower bound ≥$15 | F | F | F | F |
| Adjusted Baseline p<.05 | F | F | F | F |
| Positive relative Conservative known net | P | F | P | F |
| ≥30 risk pairs and ≥20 dates | P | P | P | P |
| 15-minute reduction ≥2 points | P | F | F | F |
| Nominal risk CI upper <0 | P | F | P | F |
| Strict >10-point reduction ≥5 pp | P | F | F | P |
| 15-minute tail thresholds acceptable | P | P | P | P |
| Negative 15-minute mean in ≥2 periods | P | P | P | P |
| Adjusted risk p<.05 | P | F | P | F |

## Timing, dates, opportunity capture and failure modes

| Contrast | D01 identical dates | D02 different-entry dates and contribution | D03 candidate-only | D04 reference-only | D05 neither | D06 unresolved |
| --- | ---: | --- | --- | --- | ---: | ---: |
| Put − A | 29 | 58, +$4,963.23 | 0 | 55, −$2,970.20 | 4 | 2 |
| Put − B | 13 | 35, +$1,106.82 | 31, +$159.28 | 32, −$1,633.35 | 17 | 0 |
| Call − A | 54 | 54, +$3,770.23 | 0 | 35, −$1,962.37 | 4 | 1 |
| Call − B | 15 | 40, +$1,451.98 | 38, +$666.79 | 19, −$1,339.65 | 16 | 0 |

Comparable different-entry admissions occurred on average 28.9 minutes later for Put versus A and 31.9 minutes for Call. Timing contributed most of the positive difference. Fewer admissions excluded profitable reference dates in aggregate. Put's B timing gain did not offset its date-selection cost. 20,000 count-matched A subsamples placed Put and Call known net at the 99.45th and 99.69th percentiles (period-stratified 99.72nd and 99.88th). In B's calendar, Put was below all sampled 79-of-80 known contributions and its period-stratified draw had inadequate support. Call B had 74 available admissions for a target of 93, so its count-matched draws were unsupported. Frequency matching is retrospective.

| Capture | Put E01 | Call E02 |
| --- | ---: | ---: |
| Favorable marks / assessed admissions | 44/87 | 59/108 |
| Favorable mark recall, full / common | 2.72% / 2.90% | 4.98% / 5.31% |
| Favorable date recall, full / common | 44/128 / 44/126 | 59/129 / 59/125 |
| Favorable windows, full / common | 44/433 / 44/418 | 59/515 / 59/484 |
| Robust admitted marks | 6 | 21 |
| Stable robust window capture | 3/86 | 2/48 |
| Missed windows, no true mark / no eligible qualifying mark / cap | 274 / 8 / 107 | 298 / 20 / 138 |

Feature support alone excluded 15 Put and 31 Call favorable windows in the overall catalogs. The candidate M03 counts apply the candidate location predicate and the mutually exclusive reason precedence. Among cap-blocked windows, 83 Put and 102 Call occurred while the prior trade remained open, and 24 and 36 after it closed. First later favorable marks after nonfavorable admissions occurred on 28 Put and 32 Call dates. The selected later mark was blocked solely by the cap on 27 and 32 dates. It remained in the same location episode on 18 and 16 dates. Median wait to the first later favorable mark was 15 and 40 minutes. The later identities remain diagnostics.

New adverse-side extremes occurred on 35/87 Put and 51/109 Call admissions. Those Put admissions averaged 9.42 points of 15-minute risk and summed to −$199.78, versus 8.44 points and +$1,189.78 on other admissions. The Call split was 8.95 points and −$79.61 versus 5.69 and +$675.37. These descriptive splits suggest continuation risk around first-feasible admissions. They do not isolate its cause. Baseline stop frequency was 29.89% Put and 34.26% Call. Mean gross stop overshoot was $34.05 and $23.46. Twenty-five of 26 Put stops and 36 of 37 Call stops had no observable short-strike touch. One same-bar case on each side remains ambiguous.

## Stability, interpretation and follow-up

| Candidate | Apr–Jun Baseline net | Jul–Sep | Oct–Nov | Complete / incomplete opening Baseline net | Complete / incomplete opening 15m risk versus A |
| --- | ---: | ---: | ---: | --- | --- |
| Put E01 | +$716.30 | +$579.72 | −$306.02 | +$594.05 / +$395.95 | −2.99 / −0.96 pts |
| Call E02 | −$421.87 | +$751.70 | +$265.93 | +$445.65 / +$150.12 | +0.16 / −3.00 pts |

Both passed the two-positive-period gate. Call versus B was sensitive to August. Excluding it reduced the known relative daily contribution to −$0.91. Put versus B remained negative in all leave-one-month-out runs except when October was omitted. Put and Call against A remained positive in all such diagnostics. The unverified historical per-symbol receipt timing and approximate option valuation remain limitations. Full-history extrema were unavailable on 77 dates and were never imputed. Conservative losses for both candidates were absolute, with favorable relative differences confined to comparison against A.

Population counts, every separate gate, all book metrics, stop-buffer archives, timing and context splits, date and month omissions, representative cases and their 148-date atlas are in the authenticated external outputs listed in [verification](verification.md). See the [evidence register](evidence-register.md) for negative and contradictory findings.

**One follow-up question.** Within observable Put lower-quarter episodes, does the latest bar establishing a new session low distinguish greater subsequent 15-minute downside risk after matching clock and range? The 35 versus 52 split and the weak Control B separation warrant isolating that mechanism. Preserve MR020's candidate-level associations, and keep mirrored Call displacement separate. No revised entry rule or MR022 was run.
