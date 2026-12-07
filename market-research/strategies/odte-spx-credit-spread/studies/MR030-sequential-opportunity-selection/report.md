# MR030 Sequential Opportunity Selection

**Market-risk progression: FAIL. Economic progression: FAIL.** E03’s precision was 44.00%, compared with E02’s 36.56%. The +7.44 pp difference fell short of +10 pp and had a nominal 95% interval of −6.77 to +22.06 pp (directional p = .152). E03 captured 22 SLR entries versus E02’s 34 over the same 128 days. The baseline net was positive for E03, with lower expectancy and scheduled-day contribution than E02.

## Frozen inputs and common calendar

The study authenticated MR021, MR028 and MR029 and used 148 authorized sessions, 3,552 scheduled morning decisions, 796 original common-eligible Call Location marks (cap ignored), and 2,368 exact archived PCV2 Call positions. Initial 20 sessions were warmup. The common evaluation calendar is the remaining 128 authorized sessions, starting May 5, 2026. The last historical outcome released for training was November 23. The November 24 labels entered evaluation only. The admission phase consumed historical SLR labels in exact date order after sealing each corresponding decision day, so rates were available only for later dates. E03 uses existing exact positions and archived lifecycles, with at most one admission per day.

## Market outcomes

| Book | Admissions / 128 | Supported / admitted | SLR precision | SLR capture / 128 | Delayed / early-safe |
| --- | ---: | ---: | ---: | ---: | ---: |
| E03 sequential | 50 | 50/50 | 22/50 (44.00%) | 22/128 (17.19%) | 5/27 |
| E02 first feasible | 93 | 93/93 | 34/93 (36.56%) | 34/128 (26.56%) | 11/45 |
| A time-only | 126 | 126/126 | 36/126 (28.57%) | 36/128 (28.13%) | 17/53 |
| B causal clock/range | 74 | 74/74 | 18/74 (24.32%) | 18/128 (14.06%) | 7/25 |

All admitted market outcomes and all common-calendar capture observations were identified. The published full-history E02 result of 39/109 remains separate. Warmup days never enter E03's capture denominator.

| E03 minus reference | Precision, pp (nominal 95% interval) | Paired capture, pp (nominal 95% interval) |
| --- | --- | --- |
| E02, registered primary | +7.44 [−6.77, +22.06] | −9.38 [−17.97, −0.78] |
| A, descriptive | +15.43 [+1.07, +28.75] | −10.94 [−21.11, −0.78] |
| B, descriptive | +19.68 [+0.86, +37.60] | +3.13 [−7.81, +14.06] |

All 2,000 primary resamples had supported book-specific precision denominators. On the 20 dates where both E03 and E02 entered different positions, E03 captured nine SLR entries and E02 captured three. Their 30 identical entries each captured 13. E02 captured another 18 on 43 dates E03 skipped. The timing gain was six captures, the coverage loss was 18, and the net performance was 12 fewer SLR captures. No E03-only date existed against E02. There were 35 dates when neither entered.

E03’s admitted-population mean adverse excursion was 6.30/8.99/13.04/16.24 points at 15/30/60/120 minutes, versus 7.47/9.30/13.46/17.62 for E02. All E03-versus-E02 shared-admission mean differences were negative (−1.88/−1.45/−1.92/−3.05 points), across 50 pairs including identical entries. Longer-horizon tails were mixed. At 60 minutes, p95 rose from 33.42 to 41.01 points, breaching the +5-point limit. At 120 minutes, p95 fell from 42.87 to 41.01 points, while the strict >30-point rate increased by 0.49 pp. E03’s unconditional delayed expansion was 10.00% versus 11.83% for E02.

### Market gate audit

| Gate | Observation | Result |
| --- | --- | --- |
| G01 assessed n ≥50 and assessment ≥90% | 50, 100% | Pass / Pass |
| G02 precision ≥+10 pp and robust to unknowns | +7.44 pp, exact bounds +7.44 pp | Fail / Fail |
| G03 positive nominal lower limit and directional p<.05 | −6.77 pp, .152 | Fail / Fail |
| G04 E02 nonlower capture, lower interval >−5 pp, nonnegative identification bound | −9.38, −17.97, −9.38 pp | Fail / Fail / Fail |
| G04 A nonlower capture, lower interval >−5 pp, nonnegative identification bound | −10.94, −21.11, −10.94 pp | Fail / Fail / Fail |
| G04 B nonlower capture, lower interval >−5 pp, nonnegative identification bound | +3.13, −7.81, +3.13 pp | Pass / Fail / Pass |
| G05 positive in at least two periods | +4.76 / +15.83 / +10.74 pp | Pass |
| G06 delayed expansion increase <5 pp | −1.83 pp | Pass |
| G07 60m p95 increase <5 SPX points | +7.59 | Fail |
| G07 120m p95 increase <5 SPX points | −1.86 | Pass |
| G07 strict >30 points at 120m increase <5 pp | +0.49 pp | Pass |

## Rejection, timing and calibration

E03 rejected the original first-feasible mark on 63 of 93 E02 admission dates. It entered later on 20 and skipped the other 43. E03 replaced a non-SLR first mark with a later SLR on seven days and admitted a later SLR after some non-SLR filter rejection on nine. On four days it rejected an SLR mark and then admitted non-SLR. It closed the morning without an entry despite an eligible SLR mark on 37 dates. These are hindsight labels and do not determine whether a mark was premature at decision time.

| Original-eligible marks on the 128-date calendar | Marks | Retrospective SLR |
| --- | ---: | ---: |
| Accepted | 50 | 22 |
| Insufficient support before E03 cap | 48 | 20 |
| Historical estimate below .50 before E03 cap | 331 | 136 |
| After E03 cap | 256 | 106 |

The frozen eligibility-first prerequisites yield 685 eligible evaluation marks. The rejection precedence also records cap-consumed on later ineligible marks. Those are excluded from this table. Across the 50 selected dates the mean wait from the original first-feasible mark was 17.4 minutes, with a zero median because 30 entries were identical. E03 still selected 22 fresh origins and 13 left-censored states. This is not a fixed waiting policy.

| State | Eligible marks | Admissions | Final historical estimate | Final marks / dates |
| --- | ---: | ---: | ---: | ---: |
| S0 fresh | 106 | 22 | 41.56% | 125 / 75 |
| S1 5 minutes | 73 | 0 | 33.33% | 85 / 55 |
| S2 10–15 minutes | 109 | 0 | 38.28% | 121 / 64 |
| S3 20–30 minutes | 108 | 6 | 50.51% | 121 / 59 |
| S4 >30 minutes | 127 | 9 | 57.14% | 152 / 41 |
| S5 left-censored | 162 | 13 | 51.37% | 189 / 32 |

Descriptive calibration across all 620 eligible scored observations was 44.76% predicted versus 40.65% observed, pooled Brier .250 and equal-date Brier .257. Core precision was 13/34. Extension precision was 9/16. Complete opening history gave 14/32 and incomplete history 8/18. Monthly outcomes, causal table evolution and per-state calibration are in the reproducible ledgers. Small calendar strata do not supply additional primary evidence.

## Archived economics

| Book | Baseline net / expectancy | Conservative net / expectancy | Unresolved Baseline / Conservative |
| --- | --- | --- | --- |
| E03 | +$106.83 / +$2.14 | −$1,791.74 / −$35.83 | 0 / 0 |
| E02 | +$709.36 / +$7.63 | −$5,479.08 / −$59.56 | 0 / 1 |
| A | −$806.11 / −$6.40 | −$7,390.94 / −$59.13 | 0 / 1 |
| B | −$69.76 / −$0.94 | −$4,779.97 / −$64.59 | 0 / 0 |

| E03 minus reference | Baseline per scheduled date (95% interval) | Conservative known contribution per scheduled date | Conservative contractual bounds per scheduled date |
| --- | --- | --- | --- |
| E02 | −$4.71 [−$16.38, +$7.41] | +$28.81 | [+$28.14, +$35.95] |
| A | +$7.13 [−$7.24, +$22.62] | +$43.74 | [+$43.08, +$50.89] |
| B | +$1.38 [−$12.17, +$15.58] | +$23.35 | [+$23.35, +$23.35] |

All Baseline dates were identified, so each Baseline contractual interval equals its reported point difference. The 20 shared different-position dates added $62.64 Baseline relative to E02. Skipping the 43 E02-only dates cost $665.17 in Baseline contribution. Conservative reduced net losses relative to each book, with both entry timing and reduced exposure contributing. E03 still lost $1,791.74 in Conservative. No causal economic attribution is warranted from these archived comparisons.

E03 Baseline won 64% of trades, had profit factor 1.043, maximum drawdown $589.97, stop frequency 36%, target frequency 64%, and median holding 55 minutes. Its average win/loss was +$81.41/−$138.80 and break-even win rate 63.03%. Conservative won 44%, had profit factor 0.427, maximum drawdown $2,038.18, stop frequency 56%, target frequency 44%, and median holding 47.5 minutes. Its average win/loss was +$60.70/−$111.68 and break-even win rate 64.79%. Median stop overshoot was $21.56 Baseline and $15.75 Conservative. The full artifact includes MAE/MFE, model exits, partial drawdown flags on unresolved reference series and all reference-specific break-even and payoff statistics.

### Economic gate audit

All absolute support, positive known net, positive lower schedule bound and two-positive-period gates passed. The $10 expectancy gate failed at $2.14.

| Reference | ≥25 jointly resolved | ≥110 identifiable | ≥$15/day mean | Positive interval | Lower contractual ≥$15/day | Holm p<.05 | Conservative relative positive |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E02 | Pass (50) | Pass (128) | Fail | Fail | Fail | Fail (.848) | Pass |
| A | Pass (50) | Pass (128) | Fail | Fail | Fail | Fail (.534) | Pass |
| B | Pass (32) | Pass (128) | Fail | Fail | Fail | Fail (.848) | Pass |

## Research decision

E03 does not advance. More selective admissions lowered coverage and improved selected-admission SLR precision as a point estimate. That increase did not meet the practical or statistical gate against E02, and the 60-minute tail worsened. Baseline contribution fell against E02. Conservative losses narrowed without becoming positive. Preserve the unchanged rules and prior findings. MR021 E02 remains V03, MR029’s +15-minute comparison remains insufficient, and MR028 C02 remains frozen. Location + Momentum and Pricing and Stop Sensitivity remain closed. Walk-forward evaluation on these reused exploratory sessions does not supply independent validation. Overlapping underlying paths and temporal dependence remain, and the archived economics are model-derived.

**One recommended next question** — Does the frozen MR028 C02 Call Location condition reproduce its candidate-level SLR advantage on separately authorized independent market observations before further admission research?

No MR031 work or confirmation access occurred.
