# MR019 Practical Credit Spread Construction and Historical Opportunity Revaluation

## Configuration and source reconciliation

PCV1 uses the existing Java calculator at revision `e3d817e652adf6fd55bff1ca8b357188e6ae7c1c`. The 30-point minimum is applied to the actual short strike on the five-point grid. Baseline selects the strike closest to 1.10 adjusted points within [1.00, 1.20]. Conservative stresses the same strike identity. Policy D uses each scenario's adjusted credit, a 70% gross target, a strictly greater than 100% gross stop and the inherited liquidation proxy at the earlier of session close and 15:00 ET. The 10-point width is provisional. Five-point positions remain an independent comparison. The frozen candidate and model fingerprints identify these conventions. [Specification](specification.md) · [Selection freeze](selection-freeze.json)

The schedule covers 148 opened dates and 3,552 decisions, with 71 complete and 77 incomplete Opening Ranges. The authenticated references reconcile 21,312 historical Policy D cells, 4,251 MR015 windows, 567 original robust zones, 2,664 MR017 book-days and the 124 E01 admission times. The new census holds 14,208 planned cells and 5,062 selected PCV1 positions.

## Construction feasibility

The same 3,280 marks per direction and width had pricing inputs. The other 272 marks per group had missing or invalid pricing support. The complete enumeration produced no unresolved search-bound cases. The distance-blocked column counts failed constructions with a valid in-band quote on a strictly OTM short strike inside 30 points. The remaining no-band cells had no such inner quote on the same grid. No inner-grid quote entered PCV1.

| Side and width | Feasible / scheduled | No in-band position | Distance-blocked subset | Feasible dates, full / core |
| --- | ---: | ---: | ---: | ---: |
| Put 10 | 2,459 / 3,552 (69.23%) | 821 | 368 | 144 / 144 |
| Call 10 | 1,972 / 3,552 (55.52%) | 1,308 | 396 | 144 / 144 |
| Put 5 | 242 / 3,552 (6.81%) | 3,038 | 2,870 | 29 / 28 |
| Call 5 | 389 / 3,552 (10.95%) | 2,891 | 2,471 | 47 / 46 |

| Side and width | Mean | Minimum | p10 | p25 | Median | p75 | p90 | p95 | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Put 10 | 41.21 | 30.00 | 31.79 | 34.22 | 37.93 | 44.07 | 52.13 | 61.26 | 119.51 |
| Call 10 | 41.21 | 30.00 | 31.55 | 33.68 | 37.22 | 44.17 | 52.91 | 65.97 | 115.49 |
| Put 5 | 37.80 | 30.00 | 30.67 | 31.57 | 34.32 | 42.85 | 50.03 | 53.91 | 59.51 |
| Call 5 | 38.31 | 30.00 | 30.55 | 31.46 | 33.89 | 41.89 | 54.41 | 60.80 | 72.51 |

Distances are SPX points. The 10-point adjusted credit medians were 1.0895 Put and 1.0919 Call, with interquartile ranges 1.0475–1.1349 and 1.0474–1.1415. The 5-point medians were 1.0763 and 1.0791, with interquartile ranges 1.0487–1.1085 and 1.0433–1.1158. Dollar stop references therefore cluster around $108–$109 before subsequent mark overshoot and fees.

| VIX | Put 10 feasible | Call 10 feasible | Put 5 feasible | Call 5 feasible | Median distance Put 10 / Call 10 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Below 15 | 99 / 262 | 58 / 262 | 0 / 262 | 0 / 262 | 32.77 / 31.84 |
| 15 to below 25 | 2,302 / 2,960 | 1,856 / 2,960 | 184 / 2,960 | 331 / 2,960 | 38.07 / 37.22 |
| 25 or higher | 58 / 58 | 58 / 58 | 58 / 58 | 58 / 58 | 94.73 / 92.70 |

In VIX >=25, the 10-point distance p95 was 112.73 Put and 111.10 Call. The respective 5-point medians were 48.95 and 57.82. A few high-volatility dates cannot establish automatic risk normalization. Volatility, clock, width and availability all change which candidate population is assessed.

## New historical opportunity population

The legacy quality gate remains a minimum 0.30-point adjusted credit, 3% net return on contractual risk, maximum MAE of half of adjusted credit, and at least five minutes holding. Positive modeled net alone can fail this gate. Lower credit narrows the absolute modeled MAE allowance and usually raises the maximum risk at a fixed width. The new stable robust labels require two or more adjacent marks for the same side and width favorable under both scenarios. Infeasible, unavailable and unassessable marks interrupt the windows.

| PCV1 cohort | Baseline resolved | Favorable dates | Favorable marks | Favorable windows / multi-mark | Median nominal window | Stable robust windows / marks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Put 10 | 2,428 / 2,459 | 124 | 1,401 | 371 / 232 | 5 min | 74 / 180 |
| Call 10 | 1,957 / 1,972 | 121 | 957 | 410 / 202 | 0 min | 38 / 87 |
| Put 5 | 222 / 242 | 18 | 121 | 34 / 18 | 5 min | 2 / 4 |
| Call 5 | 378 / 389 | 27 | 175 | 63 / 32 | 5 min | 5 / 11 |

The 10-point sides each had four dates with no feasible construction and one date with constructed entries but no resolved assessment. At width 5, those counts were 119 and one for Puts, and 101 and one for Calls. The first favorable mark fell in 10:00–10:15 on 85 of 124 PCV1 Put-10 dates and 78 of 121 Call-10 dates. Original d10w10 Puts had 119 favorable dates, 1,634 marks and 268 windows (15-minute median). Calls had 122 dates, 1,570 marks and 283 windows (10-minute median). PCV1 can have more windows while qualifying at fewer marks because gaps and failed construction break continuity.

| Old d10w10 → PCV1 width 10 | Both favorable | Old favorable / new unfavorable | Old unfavorable / new favorable | Both unfavorable | Infeasible | Other missing or unresolved | Equal-date disagreement on assessed overlap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Put | 1,186 | 28 | 197 | 991 | 821 | 329 | 8.94% |
| Call | 797 | 82 | 144 | 907 | 1,308 | 314 | 10.99% |

The Put joint-assessment transition fell below the preregistered 10% turnover threshold. The Call transition exceeded it. The assessment omits infeasible marks, which separately account for 23.1% and 36.8% of scheduled opportunities. The full overlap table also compares d20w10 and d10w5. The old five-point Put and Call catalogs had 116 and 121 favorable dates, so the much lower PCV1 five-point coverage is primarily a construction limit.

## Observed adverse movement and modeled payoff

At width 10 the 30-minute adverse move was a median 6.96 points for Puts and 7.92 for Calls. Their p95s were 32.43 and 27.66 points. Underlying moves strictly beyond 30 points occurred on 6.14% and 3.85% of the selected fixed paths, while the actual short strikes were penetrated on 2.20% and 0.66%. At 120 minutes, short-strike penetration rose to 10.25% and 8.67%. The variable deadline estimates were 19.49% (2,448 paths) and 18.45% (1,968 paths). At width 5 the 30-minute p95s were 58.93 and 36.82, with 14.88% and 4.63% short-strike penetration in the smaller, differently selected populations. Fixed-horizon moves can occur after the modeled trade has exited.

| Baseline position | Winning despite >2-point adverse terminal move | Equal-date win rate given that move | Stops with no observed short touch | Same-bar touch/stop, order unknown |
| --- | ---: | ---: | ---: | ---: |
| Put 10 | 239 / 965 (24.8%) | 30.3% | 706 / 717 (98.5%) | 11 |
| Call 10 | 187 / 884 (21.2%) | 21.4% | 659 / 679 (97.1%) | 20 |
| Put 5 | 14 / 90 (15.6%) | 14.3% | 3 / 70 (4.3%) | 33 |
| Call 5 | 38 / 175 (21.7%) | 16.6% | 67 / 137 (48.9%) | 54 |

At width 10, 31.5% of Put and 27.7% of Call supported holding paths had **both** positive payoff and a temporary adverse excursion of at least 10 points (equal-date 30.5% and 25.6%). The 124 neutral-terminal Put wins and 98 neutral-terminal Call wins use the frozen inclusive ±2 point definition. No resolved Baseline position with contiguous holding support lost when the terminal move favored its spread by more than two points. Conservative had one such Put loss at width 10. Strike non-touch and a price-based option stop often coexist. The artifact tables give strict 10–100-point exceedance, time to exceedance, adverse ranges, actual strike clearance and buffer consumption with separate support. At 30 minutes, median peak consumption was 17.4% of the initial short buffer for Put 10 and 20.2% for Call 10.

| Cohort | Baseline pooled payoff per resolved candidate | Baseline equal-date payoff | Conservative equal-date payoff | Baseline mean planned / actual net stop loss | Baseline mean gross overshoot / credit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Put 10 | +$11.97 | +$11.17 | −$38.49 | $109.31 / $143.53 | $32.22 / 29.6% |
| Call 10 | +$1.96 | −$1.34 | −$55.13 | $109.32 / $140.81 | $29.49 / 27.1% |
| Put 5 | +$1.26 | −$3.82 | −$48.61 | $107.06 / $145.11 | $36.05 / 33.5% |
| Call 5 | +$1.85 | −$23.68 | −$67.51 | $107.30 / $131.85 | $22.56 / 20.9% |

The overlapping candidate positions are descriptive observations. All three positive pooled/negative equal-date reversals above weaken a general payoff claim. Baseline width-10 mean losses were $142.46 Put and $138.65 Call, against average wins of $77.84 and $79.75. Target, stop and deadline counts were 1,625/717/86 for Put 10 and 1,235/679/43 for Call 10. On the same 10-point selected strikes, Conservative changed equal-date paired net by −$48.17 for Puts (2,414 resolved pairs, 95% interval −$54.94 to −$41.52) and −$53.45 for Calls (1,953, −$59.26 to −$47.46). It reduced entry credit by about 0.248 points, raised paired stop rates by 25.37 and 28.38 pp, and shortened holding by 26.60 and 30.58 minutes. The full transition matrices and risk/credit normalized differences are in the external population report. Approximate valuation remains a joint mark-and-cost sensitivity. The accepted 20% tolerance is an engineering assumption, with historical execution error and quote availability unverified.

## Frozen entry replay and payoff mechanism

Every replay retains the original 148-day calendar and entry seconds. R1 is original d10w10 and R2 original d20w10. R3 uses the nearest compliant 30-point short at width 10 before applying any practical credit band. P1 and P2 are the practical width-10 and width-5 selections. The historical underlying comparison uses the same market paths. The full schedule reports known contributions while preserving unresolved admitted positions as unknown.

| Original book | Replay construction | Original times | Constructed | Baseline resolved | Baseline known net | Baseline per resolved | Conservative known net |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E01 | R3 | 124 | 124 | 121 | +$2,315.71 | +$19.14 | −$5,435.20 |
| E01 | P1 | 124 | 104 | 102 | +$930.39 | +$9.12 | −$4,272.76 |
| E01 | P2 | 124 | 9 | 8 | +$408.54 | +$51.07 | −$384.23 |
| Control A | R3 | 144 | 144 | 142 | −$392.73 | −$2.77 | −$8,317.98 |
| Control A | P1 | 144 | 140 | 138 | −$916.30 | −$6.64 | −$6,847.63 |
| Control A | P2 | 144 | 20 | 18 | −$193.20 | −$10.73 | −$1,122.43 |
| Control B | R3 | 63 | 63 | 63 | +$30.56 | +$0.49 | −$3,050.81 |
| Control B | P1 | 63 | 54 | 54 | −$131.06 | −$2.43 | −$2,174.67 |
| Control B | P2 | 63 | 9 | 9 | −$80.71 | −$8.97 | −$517.21 |

| P1 Baseline versus R1 | Exact resolved pairs | Paired net change (95% block interval) | 30-minute short penetration change |
| --- | ---: | ---: | ---: |
| E01 | 101 | +$14.97 [−$19.85, +$53.24] | −29.70 pp |
| Control A | 138 | +$30.82 [+$1.57, +$60.48] | −31.88 pp |
| Control B | 54 | +$14.73 [−$38.67, +$67.51] | −29.63 pp |

The E01 paired net gain over R1 contributed $1,512.05 on the 101 jointly resolved dates. The original results were −$210.74 in aggregate on the 20 infeasible P1 dates, excluding original unresolved amounts. This identifies a separate feasibility selection contribution. Two P1 outcomes remained unresolved. Known P1 contribution per scheduled E01 day was +$6.29. The corresponding A and B contributions were −$6.19 and −$0.89. Improvements against R1 were therefore shared by the reference books and their uncertainty differed. The P1/E01 difference versus R2 was −$8.11 per resolved pair [−$30.09, +$14.79]. Versus R3, it was −$12.22 [−$24.14, −$1.51] on 102 exact pairs. R3's result is useful contrary evidence about the added credit constraint. The five-point E01 result has only eight resolved trades, and comparison with R1 was negative on those same entries.

On E01 P1, mean Baseline stop reference was $110.16, mean actual net stop was a $146.42 loss and mean gross overshoot was $34.26. Original R1 measured $271.51, $339.25 and $65.75, and R2 measured $194.62, $252.99 and $56.37. Relative gross overshoot nevertheless rose from 24.5% of credit in R1 and 28.7% in R2 to 31.5% in P1. Mean net loss among all losing trades fell from $305.46/R1 and $245.16/R2 to $142.12/P1. Mean P1 contractual risk was $890.18 across constructed entries, since lower credit leaves a larger width-minus-credit downside. P1 had 31 Baseline stops. In the R1 transition matrix, 26 common stops improved by $4,555.73, seven old stops became targets and two old targets became stops. Fifty-two target-to-target pairs gave back $6,584.38. Both loss magnitude and winning payoff changed. Risk-normalized paired P1 improvement versus R1 was +1.64 pp of contractual risk, while P1 versus R3 was −1.58 pp. On 102 jointly resolved identical P1/E01 entries, Conservative reduced net by $48.88 per trade. It registered 60 stops on 104 resolved positions, compared with 31 on 102 Baseline positions.

## Time, historical findings and proposed configuration

| Clock ET | Put 10 feasible | Call 10 feasible | Put 5 feasible | Call 5 feasible |
| --- | ---: | ---: | ---: | ---: |
| 10:00–10:15 | 387 / 444 | 313 / 444 | 52 / 444 | 92 / 444 |
| 10:15–10:30 | 372 / 444 | 317 / 444 | 37 / 444 | 80 / 444 |
| 10:30–10:45 | 364 / 444 | 299 / 444 | 39 / 444 | 60 / 444 |
| 10:45–11:00 | 354 / 444 | 285 / 444 | 29 / 444 | 46 / 444 |
| 11:00–11:30 | 594 / 888 | 474 / 888 | 50 / 888 | 67 / 888 |
| 11:30–12:00 | 388 / 888 | 284 / 888 | 35 / 888 | 44 / 888 |
| Core 10:00–11:00 | 1,477 / 1,776 | 1,214 / 1,776 | 157 / 1,776 | 278 / 1,776 |

The external strata include all fixed context categories and unknowns. Width-10 equal-date Put payoff declined from +$20.90 in April–June to +$6.99 in July–September and +$2.82 in October–November. Calls moved from −$12.44 to +$1.81 and +$11.48. November's width-10 median strikes were about 64 points out on both sides, with mixed modeled outcomes. On frozen E01 P1 entries, Baseline known sums were +$479.43, +$552.20 and −$101.24 by period, while Conservative was negative in each. The study used the original periods, clock segments and session blocks without subgroup optimization.

| Frozen descriptor, width 10 | Payoff common dates | Change in favorable rate | Change in 30-minute adverse move | Change in modeled payoff |
| --- | ---: | ---: | ---: | ---: |
| Put displacement ≥10 bp | 100 | +13.78 pp | −5.94 points (101 dates) | +$28.64 [+$17.28, +$41.17] |
| Call Consolidation | 71 | −2.55 pp | +0.29 points (72 dates) | −$1.81 [−$16.35, +$12.53] |
| Call Consolidation with existing ADD divergence | 26 | −12.05 pp | +1.95 points | −$28.93 [−$59.44, −$6.82] |

These are within-date, same-clock-segment comparisons against the descriptor's known false state. The Put result supports retaining the prior market descriptor as a candidate-level association. It does not overturn MR017. Call Consolidation was inconclusive and the ADD combination was contrary on a small comparison population. The result gives no basis to change C01 or C02. Marker release timing and complete Opening Range support remain constrained by the original archive.

**Configuration verdict.** The 10-point width passes the frozen construction, historical date coverage and assessment gates for both sides. Recommend it as a proposed research foundation, subject to separate approval. Its upside depends on which dates get equal weight, how pricing evolves, and the distinction between market clearance and modeled stop behavior. Five-point width fails the feasibility and date gates and remains a narrow sensitivity. Neither width establishes a validated entry or exit strategy. Track A's delta-based position selection and execution rules require a separate design for any comparison.

**Single next question.** On the same frozen, feasible width-10 positions, how much of the Baseline-to-Conservative stop-frequency increase remains when timestamp-aligned evidence supports the debit at the unchanged Policy D trigger? A separately authorized quote-backed comparison would retain the fixed entries and both modeled scenarios, and judge the observed gaps and uncertainty alongside stop-before-touch frequency. Existing data cannot tell whether the observed stress difference reflects executable debit behavior or model sensitivity. The full 148-date atlas includes all 15 preregistered case categories and retains adverse and contradictory examples. [Schema](artifact-schema.md) · [Source authentication](source-authentication.md) · [Verification](verification.md)
