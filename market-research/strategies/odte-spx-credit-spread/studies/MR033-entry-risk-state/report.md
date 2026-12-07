# MR033 Entry Risk State Experiment

**D02 failed market-risk and economic progression with adequate support.** The warning described higher-risk opportunities across eligible marks, but its chronological veto did not improve timing. Seven delayed entries all remained non-SLR. The sole omitted entry was SLR. D02 retained 142 of 143 entries but captured 48 SLR dates versus D01's 49.

## Source reconciliation and isolation

The clean dedicated Track B checkout and remote matched authorized base `b29b92771a84a5aa9695773b3a1cff88b7356928`. The registry contained no MR033. The [novelty audit](novelty-audit.md) distinguishes the exact previously descriptive entry ratio from the MR025 post-entry consumption warning. The signed construction and market sources preserve 148 dates, 3,552 morning clocks, 7,104 side-clocks and 5,195 original PCV2 positions (2,827 Put and 2,368 Call). Original MR020 and MR028 causal 30-minute ranges matched MR032 at every clock. The positive original PCV2 distance uses archived decimal subtraction before the unchanged ratio; the sole veto is ratio <1.00. A and B are preserved as historical context, and exact C and D01 outcomes come from the MR032 archive.

Two invalid pre-freeze invocations loaded a whole-day price profile while attempting to check completed ranges and stopped at a binary-float versus archive-decimal equality assertion before producing causal artifacts. The corrected causal runs consumed only authenticated causal market and construction tapes. These runs reproduced exactly and were committed before future, window, lifecycle and payoff tapes were opened. See [implementation correction](implementation-note.md).

## Warning quality

There were 1,413 original common-eligible Location marks after ignoring the cap. The warning occurred 105 times (7.43%) across 35 dates. No eligible ratio was unknown. Six non-warning marks lacked all four outcome horizons.

| Population and state | Marks / assessed / dates | SLR | Delayed expansion | Mean adverse points 15 / 30 / 60 / 120 min | p95 60 / 120 min | 120m strict >30 |
| --- | --- | ---: | ---: | --- | --- | ---: |
| All eligible warned | 105 / 105 / 35 | 14.29% | 18.10% | 12.27 / 18.79 / 28.38 / 41.28 | 99.11 / 143.89 | 47.62% |
| All eligible clear | 1,308 / 1,302 / 142 | 40.55% | 10.29% | 6.64 / 9.14 / 12.40 / 16.36 | 33.25 / 43.23 | 16.28% |
| Original D01 warned | 8 / 8 / 8 | 12.50% | 0.00% | 16.39 / 19.26 / 36.61 / 52.39 | 108.97 / 136.67 | 62.50% |
| Original D01 clear | 135 / 135 / 135 | 35.56% | 10.37% | 7.47 / 10.26 / 13.62 / 17.07 | 33.94 / 44.73 | 17.78% |

Warned versus clear pooled SLR was 12.70% versus 37.96% for Put (63/548 assessed) and 16.67% versus 42.44% for Call (42/754 assessed). Put warned versus clear 120-minute p95 was 151.68 versus 48.58, while Call was 41.96 versus 38.74. Only four original admissions warned on each side. The mark-level gap is descriptive and can reflect range, strike distance, date composition and repeated overlapping paths. The historical centered MR020 analysis had little incremental linear separation. Neither study established a calibrated risk probability.

## Three-book market results

| Book | Put / Call admissions | Coverage | Assessed | SLR / 148 | Precision | Delayed expansion | 60m / 120m p95 | 120m strict >30 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| D01 | 59 / 84 | 96.62% | 143 | 49 | 34.27% | 9.79% | 35.90 / 48.59 | 20.28% |
| C | 83 / 61 | 97.30% | 144 | 44 | 30.56% | 8.33% | 43.16 / 56.60 | 22.22% |
| D02 | 59 / 83 | 95.95% | 142 | 48 | 33.80% | 9.86% | 40.44 / 48.80 | 20.42% |

| Book | Mean adverse points at 15 / 30 / 60 / 120 min | Incremental peak points at 15–30 / 30–60 / 60–120 min |
| --- | --- | --- |
| D01 | 7.97 / 10.76 / 14.91 / 19.04 | 2.79 / 4.15 / 4.13 |
| C | 8.19 / 11.53 / 16.05 / 20.72 | 3.34 / 4.52 / 4.67 |
| D02 | 8.47 / 11.25 / 14.96 / 19.10 | 2.78 / 3.71 / 4.14 |

D02 versus D01 capture was −0.68 pp [nominal 95% interval −2.03 to 0.00], directional p=.844, and full-calendar bound exactly −0.68 pp. Precision changed −0.46 pp [−1.47, 0.00], with the same point identification. Against C, the descriptive capture gain was +2.70 pp [−6.76, +12.16] and precision gain was +3.25 pp [−6.61, +13.05]. Capture and precision bounds are point values since no admitted SLR was unknown. The C 60-minute and 120-minute p95 differences were −2.72 and −7.80 SPX points, while the strict >30-point rate was −1.80 pp.

| Registered gate | Result |
| --- | --- |
| G01 support | Pass, 142 assessed and 100% coverage |
| G02 recover at least 136 admissions | Pass, 142 and −0.68 pp coverage change |
| G03 capture gain, CI, p and identification lower bound | **Fail all four**. Loss of one capture. |
| G04 preserve precision point estimate and worst-case bound | **Fail both**. −0.46 pp. |
| G05 delayed expansion increase <5 pp | Pass, +0.07 pp |
| G06 tail thresholds | Pass, +4.54 and +0.21 SPX-point p95, +0.14 pp strict >30 rate |
| G07 positive capture in two periods | **Fail**, zero positive periods. April–June 0, July–September −1.64 pp, October–November 0. |
| G08 admission integrity | Pass, zero invalid entries, direction switches, shared-cap violations or parity differences in the committed causal run |

The full outputs report equal-date and paired effects with 2,000 five-session blocks, nominal intervals, months, leave-one-month-out, core/extension, opening history, sides, clock segments, VIX and range strata.

## Same-direction timing

Of 148 dates, 135 used identical entries, five had neither admission, seven moved to a later entry and one had only the original D01 entry. Category D (non-SLR to non-SLR) had all seven changes. E had the sole omitted SLR. F had 135 unchanged entries. A, B, C and G were empty. **No SLR captures were gained or lost on changed-entry dates, and one was lost through omission.** Zero dates gained an entry or switched side relative to D01.

Five changes remained in the original Location episode, two used a later episode. Median delay was 10 minutes (range 5–30). Median changes in initial buffer, trailing range and ratio were −0.16 points, −6.53 points and +0.227. The later cap blocked at least one eligible SLR on the admitted side on 106 dates and on the opposite side on 38 dates, allowing overlap and including dates where the admitted entry itself was SLR. There was no later eligible opposite-side SLR on a mark rejected specifically by the lock before the cap. These diagnosis counts use hindsight and cannot decide admission.

## Economic evaluation

USD amounts use unchanged PCV2 lifecycles and Policy D. Drawdown uses known payoffs only. Each row had unresolved payoffs, so its drawdown is incomplete.

| Book / scenario | Resolved / unresolved | Known net | Per scheduled date | Expectancy | Win / stop / target | PF | Known drawdown |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| D01 Baseline | 142 / 1 | 1,286.15 | 8.69 | 9.06 | 66.90% / 31.69% / 65.49% | 1.204 | 685.13 |
| C Baseline | 142 / 2 | −161.52 | −1.09 | −1.14 | 63.38% / 36.62% / 62.68% | .978 | 1,688.66 |
| D02 Baseline | 141 / 1 | 893.63 | 6.04 | 6.34 | 65.96% / 32.62% / 64.54% | 1.137 | 1,009.96 |
| D01 Conservative | 141 / 2 | −7,441.56 | −50.28 | −52.78 | 34.75% / 65.25% / 34.75% | .285 | 7,503.59 |
| C Conservative | 142 / 2 | −7,264.11 | −49.08 | −51.16 | 38.03% / 61.27% / 37.32% | .302 | 7,386.07 |
| D02 Conservative | 141 / 1 | −7,661.23 | −51.77 | −54.33 | 34.04% / 65.96% / 34.04% | .275 | 7,723.26 |

D02 Baseline average win/loss was $79.72/−$135.84, break-even 63.02%, mean hold 95.78 minutes, stop overshoot $1,375.49 and mean MAE/MFE $65.53/$61.05. The corresponding Conservative measures were $60.58/−$113.65, 65.23%, 58.37 minutes, $2,360.89 and $88.58/$23.65. Baseline Put/Call known nets were +$553.20/+$340.43. Both Conservative sides lost money, −$2,898.66 Put and −$4,762.57 Call. Machine-readable economics preserve each performance measure and original scenario by book and direction.

| Reference | Baseline known difference/day | Identified mean [95% interval] | Baseline contractual bound/day | Identified / jointly resolved | Holm p | Conservative known difference/day |
| --- | ---: | --- | --- | --- | ---: | ---: |
| D01 | −$2.65 | −$2.65 [−$6.96, +$0.03] | [−$2.65, −$2.65] | 148 / 141 | .91656 | −$1.48 |
| C | +$7.13 | +$6.67 [−$13.18, +$25.20] | [−$0.28, +$19.99] | 146 / 140 | .50265 | −$2.68 |

Versus D01, seven same-direction changes contributed −$310.69 Baseline and −$156.67 known Conservative, with one unidentified changed Conservative date. The D01-only date contributed −$81.83 Baseline and −$63.00 Conservative. Identical and neither dates contributed zero, including exact-identity unresolved payoff cancellation where applicable. The total differences were −$392.52 and −$219.68. Conservative contractual differences/day were [−$2.06, +$4.70] versus D01 and [−$9.98, +$10.29] versus C.

All absolute gates passed except $10 expectancy. The positive Baseline contractual lower bound was $0.064/day and at least two periods were positive. Both relative support gates passed against both references. Against each reference, the $15 mean, positive interval, $15 contractual lower bound, Holm significance and positive relative Conservative contribution gates failed. Absolute Conservative profitability was negative. **Economic progression FAIL.**

## Disposition

Retain the unchanged D01 exploratory baseline and its failed MR032 progression. Avoid further search over normalization windows or thresholds on this archive. **One proposed next question** is whether a separately preregistered position-risk management module can reduce modeled downside on unchanged D01 entries while retaining coverage. These reused sessions show a descriptive warning association without support for this admission veto. Earlier verdicts, frozen MR028 C02 and both research closures remain in force. MR034 remains unstarted. [Verification and reproduction](verification.md)
