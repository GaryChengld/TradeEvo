# MR031 Market Condition Coverage and Complementarity

**Neither same-side union advanced.** On common support, adding Displacement to Location increased scheduled-day sustained low-risk (SLR) coverage by **28.38 percentage points for Put** and **10.14 points for Call**. Both sides passed six gates. Call exceeded the permitted precision loss. Put's point estimate stayed within tolerance, but its full-support lower identification bound fell below the required floor.

## Source reconciliation

The clean dedicated Track B worktree, registry and remote matched authorized base `6a6151e8eecc7092a4dba87ddbb71c6434a54af2`. The study authenticated MR028, MR029 and MR030, inherited MR020/MR021 causal definitions and the exact PCV2 archive. The authorized tapes contained 148 sessions, 3,552 morning slots, 7,104 side-clock records and 71 complete versus 77 incomplete opening histories. Stage B joined 5,195 archived PCV2 positions, 2,827 Put and 2,368 Call. The causal and matching tapes were committed before future-risk access. The market-only analysis was committed before lifecycle access.

MR028 matched gains remain +34.94 pp Call Location, +22.50 Put Location, +18.63 Put Displacement and +17.96 Call Displacement. MR029's +15-minute comparison remains insufficiently supported. MR030 E03 retains both failed progression decisions. MR021 Call and MR024 remain V03. MR028 C02 remains frozen for separate confirmation. Location + Momentum and Pricing and Stop Sensitivity remain closed.

## Overlap, quality and complementary opportunities

Full-tape observed counts retain determinable union membership on partially known marks. Shared window coverage permits separate qualifying clocks. The intersection requires simultaneous qualification.

| Unit | Put L / D / shared / U | Jaccard | Call L / D / shared / U | Jaccard |
| --- | --- | ---: | --- | ---: |
| All qualifying marks | 818 / 837 / 500 / 1,155 | 43.29% | 1,318 / 995 / 731 / 1,582 | 46.21% |
| SLR marks | 287 / 265 / 151 / 401 | 37.66% | 551 / 364 / 287 / 628 | 45.70% |
| Qualifying dates | 97 / 131 / 94 / 134 | 70.15% | 117 / 131 / 113 / 135 | 83.70% |
| SLR dates | 78 / 113 / 75 / 116 | 64.66% | 112 / 120 / 106 / 126 | 84.13% |
| SLR windows | 160 / 168 / 104 / 224 | 46.43% | 241 / 204 / 165 / 280 | 58.93% |
| Stable SLR windows | 73 / 82 / 52 / 103 | 50.49% | 111 / 99 / 80 / 130 | 61.54% |

Displacement added **114 Put SLR marks, 64 windows and 38 observed full-tape dates**, and **77 Call marks, 39 windows and 14 dates**. Stable window increments were 30 Put and 19 Call. The original catalogs contain 1,458 Put and 1,363 Call SLR marks, 421 and 470 windows, and 199 and 192 stable windows. The union covered 53.21% of Put and 59.57% of Call windows. It missed 161 Put windows and 164 Call windows with known status, with 36 and 26 windows unresolved. Same-mark intersections covered 102 Put and 162 Call windows, including 51 and 77 stable windows.

| Category on common support | Put marks / pooled SLR precision | Call marks / pooled SLR precision |
| --- | ---: | ---: |
| L_ONLY | 263 / 45.63% | 500 / 47.40% |
| D_ONLY | 337 / 33.83% | 264 / 29.17% |
| BOTH | 498 / 30.32% | 731 / 39.26% |
| NEITHER | 2,221 / 45.07% | 1,824 / 38.10% |
| L | 761 / 35.61% | 1,231 / 42.57% |
| U | 1,098 / 35.06% | 1,495 / 40.20% |

Unknown membership affected 225 marks per side. Common support contained 3,319 marks per side. Equal-date paired precision uses dates on which both qualifying denominators are supported. The precision effect was -4.14 pp for Put (95% interval -7.95 to -0.56) and -7.88 pp for Call (-11.27 to -4.98). Conservative full-support precision bounds were [-10.17, -3.37] pp Put and [-10.15, -6.59] pp Call. Unconditional delayed expansion changed from 11.43% to 10.29% Put and from 10.15% to 10.43% Call.

| Matched contrast | Put pairs / dates / SLR difference [95% interval], pp | Call pairs / dates / SLR difference [95% interval], pp |
| --- | --- | --- |
| D_ONLY minus L_ONLY | 10 / 9 / -38.89 [-70.00, 0.00] | 3 / 3 / 0.00 [0.00, 0.00] |
| D_ONLY minus BOTH | 42 / 30 / -26.67 [-47.69, -6.45] | 34 / 26 / -44.23 [-62.96, -26.08] |
| BOTH minus L_ONLY | 97 / 43 / +4.75 [-2.19, 14.29] | 156 / 62 / +15.34 [4.52, 25.79] |
| BOTH minus D_ONLY | 46 / 30 / +26.11 [7.40, 47.10] | 35 / 26 / +40.38 [22.22, 60.00] |

Direct D_ONLY versus L_ONLY matching had limited support. Matched Call BOTH had better SLR than L_ONLY, alongside lower pooled precision and narrower coverage. Put's matched BOTH versus L_ONLY interval included zero. The matching artifacts record adverse paths, tails, delayed expansion, reuse and covariate balance.

## Progression gates

| Gate | Put | Call |
| --- | --- | --- |
| G01 support | Pass, 337 marks on 103 dates | Pass, 264 marks on 91 dates |
| G02 SLR date gain | Pass, 72 to 114, +28.38 pp [20.27, 37.16], Holm p=5.36e-11 | Pass, 108 to 123, +10.14 pp [5.41, 15.54], Holm p=4.06e-5 |
| G03 SLR mark gain | Pass, 271 to 385, +42.07% | Pass, 524 to 601, +14.69% |
| G04 precision point and lower bound at least -5 pp | **Fail**, -4.14 pp point, -10.17 pp lower bound | **Fail**, -7.88 pp point, -10.15 pp lower bound |
| G05 60m p95, 120m p95, 120m strict >30 point rate | Pass, -1.34 pts / -4.62 pts / +3.26 pp | Pass, +1.23 pts / +2.41 pts / +2.77 pp |
| G06 three period gains | Pass, +31.58 / +24.59 / +30.00 pp | Pass, +7.02 / +13.11 / +10.00 pp |
| G07 common-eligible PCV2 date gain | Pass, 65 to 105, +40 dates and +27.03 pp identified | Pass, 94 to 109, +15 dates and +10.14 pp identified |

Full-schedule paired date-gain identification bounds were [25.68, 37.16] pp Put and [9.46, 17.57] pp Call. G02 inference uses 2,000 circular five-session block draws. Both sides increased the strict >30-point risk frequency. The upper Put 95% endpoint reached +5.78 pp. Gains were positive in every Put month and seven Call months, with Call flat in May. Precision fell in every Call month and seven Put months. The market artifact includes month, leave-one-month-out, core, extension, six segments, opening history, VIX and range with support.

## Cross-direction complementarity and PCV2

Across 3,552 shared clocks, 1,087 qualified only for Put, 1,476 only for Call, 19 for both, 745 for neither, and 225 were partially known. Among dual-qualified marks, Put alone was SLR at nine, Call alone at two, and neither at eight. On 296 Put-only and 516 Call-only qualifying clocks, the sole qualifying side failed SLR and the other side was SLR. The other side was unqualified at those clocks. Full market dual-union coverage was known on 143 dates, versus 116 Put and 126 Call, with three combined statuses unresolved.

| Observed SLR marks (dates) | Market | PCV2 feasible | Common-eligible |
| --- | ---: | ---: | ---: |
| Put L | 287 (78) | 229 (71) | 216 (65) |
| Put U | 401 (116) | 317 (108) | 304 (105) |
| Call L | 551 (112) | 344 (97) | 327 (94) |
| Call U | 628 (126) | 397 (111) | 380 (109) |

Common eligibility retained 88 of 114 Put and 53 of 77 Call D_ONLY SLR marks. The dual union covered **134 of 148 common-eligible dates**, including 80 with both directions covered, 25 Put-only, 29 Call-only and 14 neither. It added 25 dates over the Call union and 29 over the Put union. Both-side Location covered 127 dates, and Displacement covered 130. This is retrospective availability under original construction.

## Economic correspondence and frozen books

USD equal-date resolved expectancy uses exact archived outcomes. Candidates overlap across marks. Full economic artifacts include unresolved support, win and exit measures, MAE/MFE, overshoot and geometry.

| Set | Put resolved B/C | Put expectancy B/C | Call resolved B/C | Call expectancy B/C |
| --- | ---: | ---: | ---: | ---: |
| L | 651 / 648 | +36.21 / -18.79 | 845 / 850 | +31.73 / -28.03 |
| D | 663 / 663 | +29.44 / -22.92 | 664 / 665 | +19.55 / -40.51 |
| U | 912 / 908 | +29.14 / -25.01 | 1,032 / 1,038 | +23.07 / -34.33 |
| I or BOTH | 402 / 403 | +33.91 / -17.32 | 477 / 477 | +28.95 / -36.04 |
| L_ONLY | 214 / 210 | +20.02 / -31.48 | 303 / 308 | +32.33 / -22.63 |
| D_ONLY | 261 / 260 | +10.46 / -41.44 | 187 / 188 | -6.34 / -58.81 |
| NEITHER | 1,729 / 1,737 | -2.25 / -48.22 | 1,226 / 1,225 | -15.77 / -64.19 |

The union had lower modeled expectancy than Location in both scenarios and directions. Every reported Conservative category was negative.

| Frozen candidate | Admissions / SLR | Non-SLR admissions with later eligible same-side complement | No-entry dates with eligible same-side complement | Non-SLR admissions with later eligible opposite-side union |
| --- | ---: | ---: | ---: | ---: |
| MR019-S01 Put replay E01 | 109 / 37 | 23 | 6 | 34 |
| MR021 Put Location E01 | 87 / 25 | 12 | 33 | 28 |
| MR021 Call Location E02 | 109 / 39 | 6 | 13 | 30 |
| MR024 Call Displacement E01 | 123 / 38 | 37 | 4 | 38 |
| MR030 Call E03 | 50 / 22 | 3 | 20 | 13 |

The six later E02 same-side complementary dates here require D_ONLY. MR029's 55 cap-only dates use original Location eligibility. The frozen-book ledger preserves original book rows and applicable reference books, warmup status and missed-opportunity reason flags.

## Recommendation and limitations

One proposed next question is whether a separately authorized bounded dual-direction selection experiment with one combined daily cap can improve scheduled-day SLR capture over frozen single-direction references while preserving precision and long-horizon risk. Its motivation is complementary availability after construction. MR032 remains unstarted.

These exploratory sessions were reused. Future paths overlap, conditions are nested, and Put and Call share the same price observations. Unknown features affect full-support results, and modeled valuations are approximate. The study measures retrospective opportunity coverage and does not provide independent confirmation. [Verification and artifacts](verification.md)
