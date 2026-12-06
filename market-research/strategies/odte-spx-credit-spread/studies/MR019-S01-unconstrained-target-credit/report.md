# MR019-S01 Unconstrained Target Credit Construction and Revaluation

PCV2 reflects the confirmed 10-point SPX 0DTE spread width, a 1.10 target adjusted credit, an inclusive 1.00–1.20 band, and dynamic strictly OTM short strikes. The 30-point distance was a working assumption in PCV1 and remains part of that historical diagnostic. This supplement removes it from the current proposed research configuration. The same unchanged Java calculator, original pricing clock and Policy D are used for both configurations. [Specification](specification.md) · [Selection freeze](selection-freeze.json)

## Construction and volatility

Both sides used 3,552 decision marks on 148 opened dates. Each side had 3,280 supported pricing marks and 272 unavailable. The 71 complete and 77 incomplete Opening Ranges were preserved. Every feasible PCV1 width-10 cell stayed feasible with identical short, long, and both adjusted scenario credits. The 764 additions exactly match the original inner-grid audit. There were zero changed strikes and no regressions or unresolved search discrepancies.

| Side | PCV1 feasible | PCV2 feasible | PCV2 of supported | Added | Both infeasible | Feasible dates, total/core |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Put | 2,459 (69.23%) | 2,827 (79.59%) | 86.19% | 368 (+10.36 pp) | 453 | 144 / 144 |
| Call | 1,972 (55.52%) | 2,368 (66.67%) | 72.20% | 396 (+11.15 pp) | 912 | 144 / 144 |

| PCV2 actual distance | Min | p10 | p25 | Median | Mean | p75 | p90 | p95 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Put | 23.66 | 29.17 | 32.41 | 36.59 | 39.50 | 42.92 | 50.74 | 59.10 | 119.51 |
| Call | 23.35 | 28.45 | 31.53 | 35.67 | 38.98 | 42.50 | 50.94 | 60.80 | 115.49 |

The 368 Put and 396 Call additions are exactly the positions below 30 points. They account for 13.02% and 16.72% of selected side-specific positions, with none below 20. The selected median credits were 1.0943 Put and 1.0964 Call. Credit proximity on all common cells was unchanged.

| VIX | Supported marks per side | Put feasible / median distance | Call feasible / median distance |
| --- | ---: | ---: | ---: |
| Below 15 | 262 | 192 / 30.20 | 142 / 29.10 |
| 15 to below 25 | 2,960 | 2,577 / 37.00 | 2,168 / 36.05 |
| At least 25 | 58 | 58 / 94.73 | 58 / 92.70 |

High-VIX support came from five dates. At VIX below 15, 93 of the Put selections and 84 of the Call selections were inside 30 points. At VIX at least 25, every selected short was beyond 50 points. Market context and remaining expiry time are descriptive. The outer limit remained exactly the PCV1 engineering endpoint for each mark.

| Available-at clock | Put PCV1 → PCV2 | Call PCV1 → PCV2 | Total added |
| --- | ---: | ---: | ---: |
| 10:00–10:15 | 387 → 387 | 313 → 313 | 0 |
| 10:15–10:30 | 372 → 372 | 317 → 318 | 1 |
| 10:30–10:45 | 364 → 365 | 299 → 301 | 3 |
| 10:45–11:00 | 354 → 360 | 285 → 297 | 18 |
| 11:00–11:30 | 594 → 692 | 474 → 596 | 220 |
| 11:30–12:00 | 388 → 651 | 284 → 543 | 522 |
| Core 10:00–11:00 | 1,477 → 1,484 | 1,214 → 1,229 | 22 |

After 11:00, 742 of the 764 additional positions became feasible. Median distances fell from 40.08 Put and 40.24 Call in the first segment to 31.41 and 30.40 in the last. The clock segments retain their original boundaries.

## Remaining directional risk, buffer and payoff

At the same dates, decision times and legs, all 4,431 historical positions reused both original modeled lifecycles exactly, with 4,385 jointly resolved Baseline pairs and zero payoff difference. The table contrasts newly available shorter positions with the common-geometry cohort. The primary payoff estimator weights each supported date equally. Context, time and feasibility differ between the cohorts.

| Group | Baseline resolved | Favorable | Equal-date Baseline / Conservative net | 30-min adverse median / p95 points | 30-min short penetration |
| --- | ---: | ---: | ---: | ---: | ---: |
| Put common | 2,428 / 2,459 | 1,401 | +$11.17 / −$38.49 | 6.96 / 32.43 | 2.20% |
| Put added | 365 / 368 | 216 | +$17.82 / −$43.01 | 4.61 / 17.90 | 1.09% |
| Call common | 1,957 / 1,972 | 957 | −$1.34 / −$55.13 | 7.92 / 27.66 | 0.66% |
| Call added | 391 / 396 | 227 | +$29.51 / −$44.57 | 4.83 / 16.78 | 1.52% |

The added cohorts' pooled Baseline expectancy was +$16.05 a resolved Put and +$30.94 a resolved Call. The greater observed Call short penetration accompanied lower absolute adverse excursion. Put penetration fell with the lower-risk selected market population. The largest added 30-minute adverse moves were 41.50 Put and 46.97 Call, and the atlas retains the maximum adverse case. Over all PCV2 positions the 30-minute adverse p95 was 31.09 Put and 26.89 Call. The full risk tape gives time of first strict exceedance at 5–100 points, touch/penetration, clearance and consumption. Comparisons of common legs have identical absolute underlying paths.

| Group | Profitable despite >2-point adverse terminal move | Profitable with neutral terminal move | Profitable despite ≥10-point temporary adverse excursion | Stops without observed short touch |
| --- | ---: | ---: | ---: | ---: |
| Put all | 288 / 1,119 | 149 | 853 / 2,777 | 799 / 812 |
| Put added / below 30 | 49 / 154 | 25 | 91 / 356 | 93 / 95 |
| Call all | 235 / 1,017 | 115 | 640 / 2,346 | 727 / 754 |
| Call added / below 30 | 48 / 133 | 17 | 98 / 389 | 68 / 75 |

The width-10 common positions are the at-least-30 group. There was no changed-strike group. The PCV2 all-position Baseline supported holding paths showed no losses when terminal movement was favorable by more than two points. These are joint observed-path and modeled-payoff outcomes. They use the assessment support at the archived exit. Intrabar sequencing and executable option prices remain unverified.

The distance divided by its causal trailing 30-minute range was known on 2,638 selected Puts and 2,212 selected Calls. Median relative buffer was 2.05 and 1.97 overall, 2.19 and 2.05 in the shorter recovered selections and 2.02 and 1.94 in the original selections. A shorter absolute strike distance can occur with a larger relative buffer. Pearson distance–VIX association was 0.920 Put and 0.928 Call among feasible marks. The buffered VIX and clock distributions condition on model feasibility. The MR016 opening Expected Move field did not support a secondary ratio for selected positions, so it stays missing.

| Relative buffer | Put 30-min penetration | Call 30-min penetration | Put equal-date Baseline stop | Call equal-date Baseline stop |
| --- | ---: | ---: | ---: | ---: |
| Below 1 | 9.49% | 1.32% | 36.63% | 43.82% |
| 1 to below 2 | 2.28% | 1.32% | 26.87% | 34.49% |
| At least 2 | 1.01% | 0.28% | 31.88% | 31.92% |

The lowest relative buffer was associated with greater observed risk and poorer equal-date Baseline payoff (−$2.56 Put, −$13.72 Call). Put stop frequency was nonmonotonic across the bands. The groups are exploratory and also reflect trailing range, clock and volatility. They do not establish a usable floor.

| Baseline stops | Count | Planned gross loss | Actual net loss | Gross overshoot | Gross overshoot / credit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Put common | 717 | $109.31 | $143.53 | $32.22 | 29.61% |
| Put added | 95 | $111.99 | $149.39 | $35.40 | 31.75% |
| Call common | 679 | $109.32 | $140.81 | $29.49 | 27.07% |
| Call added | 75 | $110.09 | $156.52 | $44.43 | 40.70% |

The added groups had lower equal-date stop frequency (25.00% Put and 20.10% Call against 29.90% and 35.99% for common positions). When newly feasible Calls stopped, losses and overshoot were larger. The all-position Baseline equal-date payoffs were +$12.29 and +$4.08, with Conservative at −$37.92 and −$51.84. On identical selected legs, the equal-date paired Conservative decrement was $48.75 Put (95% block interval for the difference −$55.68 to −$41.94) and $55.57 Call (−$61.49 to −$48.97). The added cohorts had larger paired decrements of $60.83 and $73.35. This is a combined price-and-cost stress, with an exploratory 20% engineering tolerance and no verified historical pricing-error distribution.

## Opportunity transitions

| Side | Favorable dates PCV1 → PCV2 | Favorable marks | Windows | Multi-mark windows | Stable robust windows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Put | 124 → 128 | 1,401 → 1,617 | 371 → 433 | 232 → 278 | 74 → 86 |
| Call | 121 → 129 | 957 → 1,184 | 410 → 515 | 202 → 265 | 38 → 48 |

All jointly assessed marks kept their original favorable/unfavorable status. Alongside the 443 favorable additions, 149 newly feasible Put and 164 Call candidates were assessed unfavorable. Fifteen new Put and seven new Call windows connected more than one old favorable window. No old window fragmented and no favorable dates were lost. Median window duration was five minutes for both, unchanged for Puts and up from zero nominal minutes for Calls. Four dates on each side remained without feasible construction. Each side had one date with feasible construction but no resolved assessment. First favorable mark timing and full distributions remain in the output tables.

## Frozen admissions and decomposition

| Frozen book | Original | Constructed | Baseline resolved | Baseline known net / expectancy | Conservative known net / expectancy |
| --- | ---: | ---: | ---: | ---: | ---: |
| E01 | 124 | 109 | 107 | +$883.37 / +$8.26 | −$4,571.77 / −$41.94 |
| A | 144 | 140 | 138 | −$916.30 / −$6.64 | −$6,847.63 / −$49.62 |
| B | 63 | 57 | 57 | −$105.81 / −$1.86 | −$2,315.73 / −$40.63 |

Of E01's 20 previously infeasible original entries, five were recovered and 15 stayed infeasible. Those five contributed −$47.03 in Baseline (three wins and two losses) and −$299.01 under Conservative (two wins and three losses). Control A had zero recovered entries and no payoff change. Control B recovered three entries, adding +$25.25 in Baseline and −$141.05 under Conservative. There were no changed-strike entries. All 102 E01, 138 A and 54 B exact resolved common Baseline pairs had zero difference to PCV1. The original unassessed PCV1 and PCV2 outcomes remain separate null values in the ledgers. When the archived outcome identity is shared, its contribution to the paired payoff difference is fixed at zero.

E01's Baseline modeled known contribution was +$5.97 per scheduled session, while schedule bounds were −$896.96 to +$1,103.04 including the two unresolved admissions. Known Baseline A and B contributions per scheduled day were −$6.19 and −$0.71. E01's stop count rose from 31 to 33 and mean gross overshoot moved from $34.26 to $33.87, or from 31.50% to 31.02% of credit. Mean planned gross loss was $110.67 and observed net loss was $146.54 on PCV2 stops. Neither the small change in mean overshoot nor the increased coverage materially changes the stop mechanism on shared trades.

Against original R1, E01 PCV2 gained $14.39 per exact resolved pair (106 pairs; 95% interval −$18.90 to +$51.63). It lagged R2 by $7.22 (same support; −$27.68 to +$14.62) and R3 by $11.67 (107 pairs; −$23.39 to −$1.27). R3 had +$2,315.71 known Baseline net. Different position feasibility matters for schedule comparisons. The user-confirmed credit band governs the PCV2 research configuration.

E01 PCV2 known Baseline net was +$548.23, +$345.60 and −$10.47 across the registered periods. E01's PCV2–PCV1 coverage differences were +$68.80, −$206.60 and +$90.77. Leave-one-month-out differences ranged from −$137.79 to +$107.74, and Conservative PCV2 was negative across all three periods. The archived tables include all books, original references, months and leave-one-date-out checks.

## Descriptors and conclusion

| Inherited descriptor | Common date support | Equal-date change in Baseline favorable prevalence | Change in 30-min adverse risk (points) | Change in modeled net (95% interval) |
| --- | ---: | ---: | ---: | ---: |
| Put displacement ≥10 bp | 113 | +14.09 pp | −5.39 | +$25.01 [+$16.09, +$34.29] |
| Call Consolidation | 101 | −2.53 pp | +0.30 | −$6.81 [−$15.87, +$2.08] |
| Call Consolidation and existing ADD divergence | 47 | −10.18 pp | +1.42 | −$13.71 [−$31.88, +$2.66] |

These are the inherited same-date, same-clock-segment contrasts. On the added selections the Put payoff comparison was +$15.61 over 27 common dates. The old Call labels give no robust favorable separation under PCV2. Conservative and construction-group analyses are in the output. C01/C02 and MR017 keep their historical status.

**Configuration suitability.** Both sides meet the unchanged construction, date and assessment gates. Baseline assessment rates were 98.80% Put and 99.16% Call. Recommend PCV2 as the proposed Track B research foundation, subject to final user review, and retain PCV1 as the historical width-10 diagnostic. The reasons are alignment with the confirmed width and credit preference, more usable late-morning marks and exact continuity on common positions. Historical payoff evidence remains exploratory. Conservative stress and the negative E01 recovery contribution contradict a broad improvement claim.

**One next question.** At fixed PCV2 decision times, which already observable conditions distinguish rapid adverse SPX movement that consumes the selected buffer, after accounting for direction and the causal trailing range? The relative-buffer results support studying that question on the observed underlying paths before considering any distance or admission rule. Quote-backed stop observation remains in the backlog. The three changed-strike representative cases are unavailable because no common position changed legs. Twelve other cases have deterministic links in the separate 148-date atlas. [Negative evidence](negative-findings.md) · [Artifact schema](artifact-schema.md) · [Verification](verification.md)
