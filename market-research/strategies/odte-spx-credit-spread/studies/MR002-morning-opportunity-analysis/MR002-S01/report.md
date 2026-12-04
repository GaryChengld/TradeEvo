# MR002-S01 — Post-Opening Range opportunity analysis

**Use post-Opening Range opportunities as the primary MR003 research population.** The user-defined 10:00 ET restriction retained robust opportunities on **142 of 145 analyzable days (97.9%)** before noon with the 13:00 exit deadline. Stable robust zones remained on **122 days (84.1%)**. One date lost all robust opportunities under the constraint. The opportunity labels depend on historical outcomes and modeled spread valuations. Their real-time identification remains untested.

## Scope and clock

Primary results filter archived MR002 Scenario B to actual available-at entry timestamps from 10:00 inclusive through noon exclusive. The 12:30 extension adds six previously unavailable Scenario B entry slots per session under the same 13:00 deadline. Only 5,328 extra candidate rows were replayed, of which 5,022 had archived baseline paths that were reproduced through the capped horizon. Both cases keep the original spreads, exit policies, five pricing scenarios, and qualification thresholds. The last scheduled liquidation mark is 12:55:10 ET. All 148 opened date records are preserved in the analysis, including three unassessable parent dates. The comparison denominator is 145 analyzable MR002 days through 2026-11-24. No raw or sealed sessions were read.

The timing audit inherits an approximately ten-second indicator capture convention and the completed-candle clock. The archive cannot establish independent capture seconds or order execution. 10:00:10 is eligible and earlier marks are excluded from entry analysis. The original 09:30–10:00 observations are preserved in the source and visible in example charts. [Methodology and reproduction](README.md)

## Historical coverage

| Entry interval ET | Favorable days | Robust days | Stable robust days | Days with two distinct robust trades feasible | Robust zones / isolated |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original 09:30–12:00 | 144 (99.3%) | 143 (98.6%) | 128 (88.3%) | 126 (86.9%) | 676 / 423 |
| Post-Opening Range 10:00–12:00 | 144 (99.3%) | 142 (97.9%) | 122 (84.1%) | 120 (82.8%) | 581 / 364 |
| Extended 10:00–12:30 | 145 (100.0%) | 144 (99.3%) | 129 (89.0%) | 132 (91.0%) | 689 / 427 |

All 145 dates are scheduled at each cutoff. The insufficiency column shows dates with no robust observation and incomplete paired slot coverage. A date with observed qualifying entries still counts even when other marks are missing. No baseline opportunity was observed on two dates before 10:15, on one date at each later cutoff through noon, and on zero at 12:30. Those missing-baseline cases had incomplete assessment.

| Before ET | Assessable | Favorable | Robust | Stable robust | Two robust | No robust observed | Insufficient to establish robust absence |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10:15 | 144 (99.3%) | 143 (98.6%) | 82 (56.6%) | 26 (17.9%) | 0 (0.0%) | 63 (43.4%) | 13 (9.0%) |
| 10:30 | 144 (99.3%) | 144 (99.3%) | 113 (77.9%) | 48 (33.1%) | 7 (4.8%) | 32 (22.1%) | 10 (6.9%) |
| 10:45 | 144 (99.3%) | 144 (99.3%) | 127 (87.6%) | 74 (51.0%) | 10 (6.9%) | 18 (12.4%) | 6 (4.1%) |
| 11:00 | 144 (99.3%) | 144 (99.3%) | 137 (94.5%) | 90 (62.1%) | 26 (17.9%) | 8 (5.5%) | 5 (3.4%) |
| 11:30 | 144 (99.3%) | 144 (99.3%) | 142 (97.9%) | 111 (76.6%) | 86 (59.3%) | 3 (2.1%) | 2 (1.4%) |
| 12:00 | 144 (99.3%) | 144 (99.3%) | 142 (97.9%) | 122 (84.1%) | 120 (82.8%) | 3 (2.1%) | 2 (1.4%) |
| 12:30 | 145 (100.0%) | 145 (100.0%) | 144 (99.3%) | 129 (89.0%) | 132 (91.0%) | 1 (0.7%) | 1 (0.7%) |

Conditional rates use the eligible days with a baseline assessment, both pricing assessments, adjacent paired assessment, or two feasible paired holding intervals, respectively.

| Before ET | Baseline conditional | Robust conditional | Stable robust conditional | Two robust conditional |
| --- | ---: | ---: | ---: | ---: |
| 10:15 | 143/144 (99.3%) | 82/144 (56.9%) | 26/137 (19.0%) | 0/4 (0.0%) |
| 10:30 | 144/144 (100.0%) | 113/144 (78.5%) | 48/142 (33.8%) | 7/24 (29.2%) |
| 10:45 | 144/144 (100.0%) | 127/144 (88.2%) | 74/143 (51.7%) | 10/41 (24.4%) |
| 11:00 | 144/144 (100.0%) | 137/144 (95.1%) | 90/143 (62.9%) | 26/63 (41.3%) |
| 11:30 | 144/144 (100.0%) | 142/144 (98.6%) | 111/143 (77.6%) | 86/142 (60.6%) |
| 12:00 | 144/144 (100.0%) | 142/144 (98.6%) | 122/143 (85.3%) | 120/142 (84.5%) |
| 12:30 | 145/145 (100.0%) | 144/145 (99.3%) | 129/144 (89.6%) | 132/142 (93.0%) |

## First opportunity and normalized rates

First times below are conditional on observing the specified event in the primary interval. The 15- and 30-minute bins and dates with no observed event are included in the output. A robust mark can qualify on its own. A stable zone begins at the first eligible mark of a rebuilt zone with at least two adjacent times.

| First observed qualification | p25 ET | Median ET | p75 ET | p90 ET | Days absent |
| --- | ---: | ---: | ---: | ---: | ---: |
| Favorable put | 10:00:10 | 10:00:10 | 10:20:10 | 10:50:10 | 6 |
| Favorable call | 10:00:10 | 10:00:10 | 10:23:55 | 11:01:40 | 7 |
| Robust put | 10:05:10 | 10:20:10 | 11:00:10 | 11:25:10 | 32 |
| Robust call | 10:05:10 | 10:25:10 | 10:55:10 | 11:28:40 | 41 |
| Robust either side | 10:00:10 | 10:10:10 | 10:25:10 | 10:44:40 | 3 |
| Stable robust | 10:10:10 | 10:30:10 | 10:55:10 | 11:20:10 | 23 |

Between 10:00 and 10:30, 144 dates had a favorable candidate and **113 (77.9%)** had a robust candidate. The 10:00–10:30 robust rate was **10.77%** of jointly assessable fixed-policy cells. The largest half-hour rate was **10.92%** in 10:30–11:00, compared with 10.39% in 11:00–11:30, 10.53% in 11:30–12:00, and 9.36% in 12:00–12:30. The 0.15-point lead offers little evidence of a distinct peak. Segment candidate counts include all 148 opened schedules. Rates use the corresponding assessable denominators.

| Entry segment ET | Scheduled cells | Assessable cells | Favorable rate | Robust rate | Stable robust zones | Unique robust days | Target attainment | Stop rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10:00–10:15 | 5,328 | 4,860 | 46.2% | 11.6% | 26 | 82 | 26.3% | 11.3% |
| 10:15–10:30 | 5,328 | 4,798 | 47.1% | 10.0% | 15 | 80 | 23.9% | 11.6% |
| 10:30–10:45 | 5,328 | 4,919 | 47.2% | 10.9% | 29 | 86 | 24.9% | 12.5% |
| 10:45–11:00 | 5,328 | 4,878 | 47.3% | 10.9% | 21 | 86 | 25.0% | 12.1% |
| 11:00–11:30 | 10,656 | 9,847 | 47.9% | 10.4% | 53 | 108 | 22.5% | 9.5% |
| 11:30–12:00 | 10,656 | 9,588 | 48.7% | 10.5% | 53 | 107 | 19.8% | 8.6% |
| 12:00–12:30 | 10,656 | 9,797 | 46.1% | 9.4% | 39 | 93 | 13.1% | 4.7% |

Segment CSVs retain baseline and conservative P&L, return on risk, MAE and holding distributions, and favorable/unfavorable/unassessable counts for all five pricing sensitivities.

## Original Scenario B comparison

| Quantity | Original | Post-Opening Range | Absolute change | Relative change |
| --- | ---: | ---: | ---: | ---: |
| Robust days | 143 | 142 | −1 | -0.7% |
| Stable robust days | 128 | 122 | −6 | -4.7% |
| Robust zones | 676 | 581 | −95 | -14.1% |
| Stable robust zones | 253 | 217 | −36 | -14.2% |
| Days with two robust opportunities | 126 | 120 | −6 | -4.8% |

Robust coverage moved from 98.6% to 97.9%, a 0.7-point decline. Stable robust coverage fell from 88.3% to 84.1%, a 4.1-point decline. **2026-10-12** was the only date that lost all robust opportunities. All 24 post-10:00 entry slots on that date had jointly assessable policy cells. No date lost all baseline favorable entries because of the restriction. The conservative retention share among baseline favorable cells moved from 22.47% to 22.35%, a 0.12-point decline (0.54% relative).

| Robust candidate distribution | Original | Post-Opening Range | Absolute change | Relative change |
| --- | ---: | ---: | ---: | ---: |
| baseline Median net P&L | $132.03 | $129.72 | −2.31 USD | -1.8% |
| conservative Median net P&L | $81.53 | $79.80 | −1.74 USD | -2.1% |
| baseline p05 net P&L | $74.90 | $74.32 | −0.58 USD | -0.8% |
| conservative p05 net P&L | $27.10 | $27.10 | −0.00 USD | -0.0% |
| baseline Median marked MAE | $0.00 | $0.00 | 0.00 USD | — |
| conservative Median marked MAE | $52.96 | $52.42 | −0.54 USD | -1.0% |
| baseline p95 marked MAE | $0.00 | $0.00 | 0.00 USD | — |
| conservative p95 marked MAE | $103.10 | $102.24 | −0.86 USD | -0.8% |
| baseline Median return on risk | 21.6% | 21.2% | −0.37 pp | -1.7% |
| conservative Median return on risk | 12.5% | 12.1% | −0.38 pp | -3.1% |
| baseline Median hold | 50 min | 50 min | 0 min | 0.0% |
| conservative Median hold | 60 min | 60 min | 0 min | 0.0% |

Among selected days, the conservative daily p05 for the two-slot earliest-first selector fell from $59 to $37, and the median fell from $172 to $152. Quality-first's p05 fell from $61 to $58, and its median fell from $151 to $133. Those comparisons are conditional on hindsight selection. The modeled per-cell profit and risk distributions changed only modestly, while a later start reduced the breadth of representative choices.

| Two-slot selector median clock ET | Original | Post-Opening Range | Absolute change | Relative elapsed-time change from 09:30 |
| --- | ---: | ---: | ---: | ---: |
| earliest first entry | 09:50:10 | 10:10:10 | +20 min | 99.2% |
| earliest last exit | 11:50:10 | 12:10:10 | +20 min | 14.3% |
| quality first entry | 10:10:10 | 10:25:10 | +15 min | 37.3% |
| quality last exit | 12:30:10 | 12:30:10 | 0 min | 0.0% |

## Representative selections

Each selector uses one candidate per zone, checks overlap through the later of the two modeled exits, and keeps the 13:00 deadline. The count of days where two distinct opportunities are feasible can exceed what either greedy retrospective selector picks.

| Entry end ET | Selector | Cap | 0 / 1 / 2 dates | Median first entry | Median second entry | Median last exit |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Noon | earliest | 1 | 3 / 142 / 0 | 10:10:10 | — | 11:05:10 |
| Noon | earliest | 2 | 3 / 25 / 117 | 10:10:10 | 11:10:10 | 12:10:10 |
| Noon | quality | 1 | 3 / 142 / 0 | 10:50:10 | — | 12:10:10 |
| Noon | quality | 2 | 3 / 66 / 76 | 10:25:10 | 11:35:10 | 12:30:10 |
| 12:30 | earliest | 1 | 1 / 144 / 0 | 10:10:10 | — | 11:05:10 |
| 12:30 | earliest | 2 | 1 / 14 / 130 | 10:10:10 | 11:12:40 | 12:15:10 |
| 12:30 | quality | 1 | 1 / 144 / 0 | 11:05:10 | — | 12:20:10 |
| 12:30 | quality | 2 | 1 / 38 / 106 | 10:30:10 | 11:55:10 | 12:50:10 |

Baseline and conservative medians are shown in that order. The conservative daily range is p05–p95 on dates with at least one selected opportunity. Per-trade and daily quantiles including zero-trade dates are in the overview. These outcomes are historical model estimates for retrospectively qualified candidates.

| Entry end ET | Selector | Cap | Trade net P&L | Trade marked MAE | Hold in minutes | Return on risk | Daily median P&L, conservative daily p05–p95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Noon | earliest | 1 | $147 / $87 | $0 / $70 | 30 / 55 | 20.5% / 10.7% | $147 / $87 ($28–$150) |
| Noon | earliest | 2 | $143 / $80 | $0 / $70 | 35 / 55 | 20.0% / 10.0% | $267 / $152 ($37–$261) |
| Noon | quality | 1 | $139 / $98 | $0 / $15 | 55 / 70 | 19.0% / 12.0% | $139 / $98 ($40–$179) |
| Noon | quality | 2 | $136 / $95 | $0 / $24 | 45 / 60 | 17.8% / 11.6% | $205 / $133 ($58–$276) |
| 12:30 | earliest | 1 | $147 / $87 | $0 / $69 | 30 / 55 | 20.5% / 10.7% | $147 / $87 ($29–$150) |
| 12:30 | earliest | 2 | $142 / $79 | $0 / $69 | 35 / 55 | 19.7% / 9.8% | $277 / $158 ($48–$261) |
| 12:30 | quality | 1 | $133 / $94 | $0 / $7 | 40 / 60 | 18.2% / 11.8% | $133 / $94 ($35–$178) |
| 12:30 | quality | 2 | $126 / $83 | $0 / $22 | 35 / 55 | 16.6% / 10.0% | $223 / $140 ($59–$269) |

## Validation and handoff

Targeted replay `20261204T183722Z-b183796209`, analysis `20261204T184143Z-2d048b5628`. All 30 Track B tests passed. The unchanged original Scenario B reproduced the parent day, zone and selector counts. Independent output checks verified the 148 parent replay fingerprints, the three zone totals, 1,776 selector records, and seven SVGs. The two-timestamp cutoff and combined hold constraints were exercised with synthetic data. The full opened-session report lives alongside the noon-only replay under the requested external output root. [Methodology and reproduction](README.md)

The post-Opening Range primary window preserves nearly all robust-day coverage while honoring the observation period. The 12:30 extension adds two robust days and seven stable-zone days under the same deadline. Preserve the pre-10:00 observations for future explanatory work. Further research should distinguish entry-time information from hindsight labels and address independently timestamped quote and execution evidence.
