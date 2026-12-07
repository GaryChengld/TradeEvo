# MR032 Dual-Direction Location Strategy

**D01 failed market-risk and economic progression with adequate support.** It captured 49 SLR entries on 148 dates versus 44 for dual Time-only. The gain was 3.38 pp, below the registered five-point hurdle. Its positive archived Baseline expectancy of $9.06 per resolved trade missed $10, and its Conservative losses were worse than all three references.

## Authorized population and admissions

The clean dedicated worktree, remote HEAD and study registry matched the authorized MR031 base. The original MR021 construction and Location tapes reconcile 148 sessions, 3,552 available-at morning clocks, 7,104 side observations, and 5,195 exact positions (2,827 Put, 2,368 Call). No feature, credit, strike selection, archive outcome or exit rule changed.

A and B are the unchanged original Put and Call Location schedules. C applies first-feasible dual Time-only and alternates Put priority on odd authorized date indices and Call on even indices. The 109 two-side ties before C's cap were resolved by that convention. D01 applies the original mutually exclusive Location predicates. It matched the earlier exact A/B admission or the sole qualifying admission on all 148 dates. Zero cap violations or same-clock predicate collisions occurred. Both source-and-identity audit runs were committed before future tapes were opened. The evaluation included every authorized date and book.

## Market-risk results

All admitted market outcomes were assessed. Scheduled-day capture excludes hindsight alternatives and assigns zero to known no entry. Capture bounds are point-identified for all paired comparisons. No independent validation was performed.

| Book | Put / Call admissions | Trading-day coverage | SLR captures | Scheduled capture | SLR precision | Delayed expansion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A frozen Put Location | 87 / 0 | 58.78% | 25 | 16.89% | 28.74% | 12.64% |
| B frozen Call Location | 0 / 109 | 73.65% | 39 | 26.35% | 35.78% | 12.84% |
| C dual Time-only | 83 / 61 | 97.30% | 44 | 29.73% | 30.56% | 8.33% |
| D01 dual Location | 59 / 84 | 96.62% | 49 | 33.11% | 34.27% | 9.79% |

| Book | Mean adverse excursion, 15 / 30 / 60 / 120 min | Mean incremental peak, 15–30 / 30–60 / 60–120 min | 60m / 120m p95 | 120m strict >30-point rate |
| --- | --- | --- | --- | ---: |
| A | 8.84 / 11.98 / 16.77 / 20.90 | 3.14 / 4.79 / 4.13 | 42.53 / 48.16 | 22.99% |
| B | 7.21 / 9.85 / 13.95 / 18.06 | 2.64 / 4.10 / 4.11 | 34.81 / 43.75 | 21.10% |
| C | 8.19 / 11.53 / 16.05 / 20.72 | 3.34 / 4.52 / 4.67 | 43.16 / 56.60 | 22.22% |
| D01 | 7.97 / 10.76 / 14.91 / 19.04 | 2.79 / 4.15 / 4.13 | 35.90 / 48.59 | 20.28% |

Risk distances are SPX points. Shifts in the 120-minute p95 versus A and B were +0.43 and +4.84 points. The comparison with B passed the strict +5 point gate by 0.16 points. The results JSON contains all horizon support and complete strata, shared-admission risk comparisons, periods, months, leave-one-month-out, opening history, core/extension, sides, segments, range and VIX.

| Reference | Capture improvement [nominal 95% interval], pp | Capture identification bound | Holm p | Precision effect [95% interval], pp | Precision bound |
| --- | --- | --- | ---: | --- | --- |
| A | +16.22 [10.14, 22.30] | +16.22 pp | 2.25e-7 | +5.53 [−2.60, 14.09] | +5.53 pp |
| B | +6.76 [0.68, 12.84] | +6.76 pp | .03223 | −1.51 [−7.81, 4.68] | −1.51 pp |
| C | +3.38 [−6.08, 12.84] | +3.38 pp | .24442 | +3.71 [−6.01, 13.50] | +3.71 pp |

Intervals use 2,000 deterministic circular five-session blocks on all 148 chronological slots. Precision is recomputed in each draw.

### Market gates

| Gate | A | B | C |
| --- | --- | --- | --- |
| G01 assessed admissions and coverage | Pass, 143 and 100% | Pass | Pass |
| G02 capture gain, positive CI, Holm, and bound | Pass all | Pass all | **Fail all four** |
| G03 precision point and worst-case bound | Pass | Pass | Pass |
| G04 delayed expansion increase <5 pp | Pass, −2.85 pp | Pass, −3.05 pp | Pass, +1.46 pp |
| G05 tails 60m p95 / 120m p95 / 120m strict >30 | Pass, −6.63 / +0.43 / −2.71 pp rate | Pass, +1.09 / +4.84 / −0.82 pp rate | Pass, −7.27 / −8.01 / −1.94 pp rate |
| G06 positive in two periods | Pass, 3/3 | Pass, 2/3 | **Fail, 1/3** |
| G07 cap, leakage, parity, calendar, exclusivity | Pass all | Pass | Pass |

In April–June, July–September and October–November, respectively, D01 minus C capture was −1.75, +14.75 and −10.00 pp. D01 minus A was positive in all three periods (+15.79, +14.75, +20.00 pp). D01 minus B was negative in the first period and positive in the other two (−1.75, +13.11, +10.00 pp).

## Opportunity selection

D01 captured 49 of the authenticated 127 dual-Location common-eligible SLR dates, or **38.58%**. No eligible SLR opportunity existed on its five no-entry dates. Across their 240 side-clocks, the retrospective audit counted 157 known non-SLR, 58 outside Location, 23 construction-infeasible and two causal-history failures. The mark ledger retains common support and exact position identity.

| Reference | Identical dates | Same-side timing dates and gain | Different-side dates and gain | D01-only dates and gain | Reference-only dates and gain | Neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 59 | 0 / 0 | 28 / +9 | 56 / +15 | 0 / 0 | 5 |
| B | 84 | 0 / 0 | 25 / +3 | 34 / +7 | 0 / 0 | 5 |
| C | 40 | 31 / +7 | 72 / −2 | 0 / 0 | 1 / 0 | 4 |

Relative to C, the 72 different-side dates include 29 with identical entry clocks (+4 captures) and 43 with changed clocks (−6). Same-side timing and direction/timing changes account for the five extra SLR captures. Against A and B, most of the gain came from calendar reach. Both-direction candidates were evaluated only under the frozen rule and original cap.

Of the 94 assessed non-SLR D01 admissions, 61 had later eligible SLR only on the same side, six only on the opposite side, 11 on both, and 16 on neither. The first later eligible mark occurred after a median 20 minutes when either side was available (78 dates), 17.5 minutes for same-side opportunities (72), and 60 minutes for opposite-side opportunities (17). At the first later eligible clock Baseline was open on 53 dates, at exit on six and after exit on 19. Conservative was open on 18, at exit on 17, after exit on 42 and had unknown exit ordering on one. These hindsight outcomes do not establish a way to choose a later entry.

## Archived economics

Dollar figures use exact PCV2 geometry and Policy D. Unknown admitted payoffs retain contractual bounds. Drawdown uses the known-only path and is incomplete for any row with unresolved payoff. Scenario payoff, direction, stops, targets, holding time, overshoot, MAE and MFE are in the ledger and results.

| Book | Scenario | Resolved / unresolved | Net | Per scheduled day | Expectancy | PF | Known drawdown | Win / stop / target |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A | Baseline | 87 / 0 | $990.00 | $6.69 | $11.38 | 1.262 | $897.73 | 68.97% / 29.89% / 65.52% |
| B | Baseline | 108 / 1 | $595.76 | $4.03 | $5.52 | 1.119 | $629.45 | 64.81% / 34.26% / 62.96% |
| C | Baseline | 142 / 2 | −$161.52 | −$1.09 | −$1.14 | .978 | $1,688.66 | 63.38% / 36.62% / 62.68% |
| D01 | Baseline | 142 / 1 | $1,286.15 | $8.69 | $9.06 | 1.204 | $685.13 | 66.90% / 31.69% / 65.49% |
| A | Conservative | 87 / 0 | −$4,551.62 | −$30.75 | −$52.32 | .283 | $4,630.71 | 34.48% / 65.52% / 34.48% |
| B | Conservative | 107 / 2 | −$6,445.83 | −$43.55 | −$60.24 | .238 | $6,507.86 | 30.84% / 69.16% / 30.84% |
| C | Conservative | 142 / 2 | −$7,264.11 | −$49.08 | −$51.16 | .302 | $7,386.07 | 38.03% / 61.27% / 37.32% |
| D01 | Conservative | 141 / 2 | −$7,441.56 | −$50.28 | −$52.78 | .285 | $7,503.59 | 34.75% / 65.25% / 34.75% |

D01's Baseline average win and loss were $79.88 and −$134.10, with 62.67% break-even win rate, 96.23 minutes mean hold, $1,245.06 aggregate stop overshoot, and $64.02/$61.76 mean MAE/MFE. Conservative values were $60.63, −$113.18, 65.12%, 59.43 minutes, $2,257.17 and $87.68/$24.28. Put and Call contributed respectively +$579.01 and +$707.14 Baseline, and −$2,754.68 and −$4,686.87 Conservative. Original reference economics are preserved.

| Reference | Baseline known difference/day | Paired identified mean [95% interval] | Contractual Baseline interval/day | Identified dates / joint resolved | Holm p | Conservative known difference/day |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| A | +$2.00 | +$2.01 [−$11.98, $15.75] | [−$3.97, $2.78] | 147 / 87 | .51396 | −$19.53 |
| B | +$4.66 | +$4.66 [−$5.86, $14.41] | [$4.66, $4.66] | 148 / 108 | .51396 | −$6.73 |
| C | +$9.78 | +$9.36 [−$10.05, $28.29] | [$2.37, $22.64] | 146 / 141 | .51396 | −$1.20 |

Known Baseline contribution versus A was +$1,459.04 on different-side dates and −$1,162.89 on D01-only dates. Against B those components were +$1,809.70 and −$1,119.31. Against C, same-side timing produced +$1,271.59, different-direction dates +$51.96, and the reference-only date +$124.11. Identical and neither dates cancel. The ledger reconciles each two-scenario decomposition without double counting. Relative Conservative contractual ranges per day were [−$31.87, −$18.36] versus A, [−$6.73, −$6.73] versus B and [−$7.92, $5.59] versus C.

### Economic gates

The absolute resolved-trade count, admissions count, resolution coverage, known positive net, positive contractual lower bound ($2.72/day), and positive contribution in at least two periods passed. D01's Baseline expectancy of $9.06 failed the $10 gate. It had a positive Baseline contribution in all three periods.

Against **each** reference the jointly resolved and identifiable schedule-count gates passed. Against **each** reference the $15/day mean, positive 95% lower endpoint, $15/day contractual lower bound, Holm p<.05, and positive relative Conservative contribution gates failed. Absolute Conservative net was negative. Economic progression **FAIL**.

## Research decision

Keep the negative D01 result. The extra +5 captures relative to dual Time-only came from timing on same-direction entries, while timing and direction jointly lost captures on different-clock, different-side dates. Later same-side blockage was more frequent than opposite-side blockage. **One proposed next question** is whether decision-known cues within the existing Location condition can improve same-direction timing under the same one-trade cap while preserving scheduled-day SLR coverage. Separate authorization is required.

These exploratory sessions were reused. Future paths overlap, SLR alternatives are hindsight labels and archived economics are modeled. MR021 and MR024 verdicts, MR029 insufficient support, MR030 failed progression, MR031 failed unions and frozen MR028 C02 remain in force. Location + Momentum and Pricing and Stop Sensitivity stay closed. MR033 remains unstarted. [Verification](verification.md)
