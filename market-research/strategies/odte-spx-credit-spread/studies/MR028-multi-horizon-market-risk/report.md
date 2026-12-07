# MR028 Multi-Horizon Market Risk Discovery

**Four of six registered conditions passed every market-risk progression reference.** Call Session Location was strongest. Compared with same-day, same-segment, range-matched middle-half references, the upper session quarter had a **34.94-percentage-point greater probability of sustained low risk** (nominal 95% interval **26.97 to 42.60 pp**, 237 pairs on 81 dates). This is a matched association on reused sessions. SLR uses future prices and cannot be known at the morning decision.

## Population and ordinary risk

The audit reproduced all 3,552 causal and 7,104 direction-specific MR020 paths across the authorized 148-session calendar. Opening history was complete on 71 dates and incomplete on 77. Every side had 3,552 supported paths through 60 minutes, 3,550 at 90 minutes, 3,544 at 120 minutes and 3,528 at the inherited deadline. One incomplete mark per side was already a known SLR failure. All primary comparisons use four-horizon support. The exact archived PCV2 subset comprised 2,827 Put and 2,368 Call positions. Stage A used the full observed market population, with no restriction based on option feasibility.

| Observed outcome | Put | Call |
| --- | ---: | ---: |
| SLR marks / fully supported, pooled | 1,458/3,544 (41.14%) | 1,363/3,544 (38.46%) |
| Dates with at least one SLR mark | 137 | 143 |
| Early-safe marks / fully supported | 1,838/3,544 | 1,743/3,544 |
| Delayed expansion conditional on early safety | 380/1,838 (20.67%) | 380/1,743 (21.80%) |
| Early-safe then delayed among fully supported | 380/3,544 (10.72%) | 380/3,544 (10.72%) |
| First failing horizon at 30 / 60 / 120 minutes | 128 / 126 / 126 | 136 / 124 / 120 |
| Median additional 120-minute peak excursion in delayed paths | 24.13 points | 23.71 points |
| Median time to peak in delayed paths | 90 min | 100 min |
| Single / multi-mark hindsight SLR windows | 143 / 278 | 177 / 293 |
| Stable windows (at least three marks) | 199 / 421 | 192 / 470 |
| Core / crossing 11:00 / extension windows | 177 / 53 / 191 | 220 / 34 / 216 |

Among shared supported marks, 318 qualified on both sides, 1,140 only for Put, 1,045 only for Call, and 1,041 for neither. Both sides had at least one qualifying mark somewhere in 132 mornings. Five mornings had only Put and 11 had only Call. The lower-adverse-excursion direction switched between adjacent supported marks on 128 dates at 120 minutes. Put has modestly higher pooled SLR prevalence and Call has more dates with an SLR mark. Similar conditional delayed frequencies and frequent changes in relative risk limit any fixed directional interpretation. Three marks in a stable window span ten minutes between observations.

## Registered conditions and progression

All differences compare the exposure with the preregistered reference. Effects use equal-date averaging and nominal five-session block intervals. In the gate table, “Tail” means both p95 gates and the 120-minute strict >30-point gate. All three individual tail diagnostics are printed below.

| Condition | Pairs / dates | SLR difference, pp (95% interval) | Holm p | Pairs | Dates | Gain | CI | Holm | Periods | Tail |
| --- | ---: | --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| C01 Put Session Location | 237 / 71 | +22.50 [13.95, 30.65] | 2.12e-7 | Pass | Pass | Pass | Pass | Pass | Pass | Pass |
| C02 Call Session Location | 237 / 81 | +34.94 [26.97, 42.60] | 3.97e-17 | Pass | Pass | Pass | Pass | Pass | Pass | Pass |
| C03 Put Directional Displacement | 224 / 98 | +18.63 [9.63, 27.62] | 9.89e-5 | Pass | Pass | Pass | Pass | Pass | Pass | Pass |
| C04 Call Directional Displacement | 260 / 101 | +17.96 [10.11, 26.06] | 2.10e-5 | Pass | Pass | Pass | Pass | Pass | Pass | Pass |
| C05 Call Consolidation | 355 / 111 | −0.40 [−8.81, 8.25] | .894 | Pass | Pass | Fail | Fail | Fail | Fail | Pass |
| C06 Call Consolidation + ADD Divergence | 29 / 21 | +1.19 [−16.31, 19.80] | .894 | Fail | Fail | Fail | Fail | Fail | Pass | Pass |

| Condition | Mean adverse points at 15 / 30 / 60 / 120 min | Incremental peak differences at 15–30 / 30–60 / 60–120 min | 60m p95 points | 120m p95 points | 120m >30 pp |
| --- | --- | --- | ---: | ---: | ---: |
| C01 | −3.58 / −5.02 / −4.90 / −5.27 | −1.44 / +0.13 / −0.37 | −7.36 | −5.20 | −8.40 |
| C02 | −3.99 / −4.67 / −4.88 / −5.18 | −0.67 / −0.21 / −0.30 | −9.32 | −5.95 | −4.80 |
| C03 | −3.63 / −4.02 / −3.90 / −4.28 | −0.39 / +0.12 / −0.39 | −5.58 | −4.47 | −3.04 |
| C04 | −2.59 / −2.69 / −2.61 / −3.00 | −0.10 / +0.08 / −0.39 | −3.13 | −1.77 | −3.05 |
| C05 | +0.33 / −0.44 / +0.02 / −0.13 | −0.77 / +0.46 / −0.16 | +0.36 | −1.33 | +0.33 |
| C06 | −0.25 / −0.11 / −1.07 / −0.42 | +0.13 / −0.96 / +0.72 | −9.62 | −4.88 | −2.38 |

The four progression conditions have lower average adverse excursion at both early and late horizons. None shows a clear early-only improvement. C02 has smaller incremental peak increases in all three later intervals. For C01, C03 and C04, the 30–60-minute increment is slightly larger, despite lower total 60- and 120-minute risk. C05 has small point-estimate deterioration on two tail measures and neither reaches materiality. C06 has sparse support, so favorable tail point estimates are unstable.

| Condition | Unconditional early-safe then delayed, pp | Conditional delayed among both-early-safe pairs, pp | Conditional pairs |
| --- | ---: | ---: | ---: |
| C01 | +6.09 | −6.43 | 65 |
| C02 | +5.02 | −7.78 | 48 |
| C03 | +4.00 | +1.00 | 67 |
| C04 | +2.88 | −5.06 | 79 |
| C05 | −4.62 | +1.64 | 151 |
| C06 | +2.38 | 0.00 | 16 |

An exposure can move more observations into the early-safe population and still produce a larger unconditional share of early-safe delayed paths. These are comparisons with different denominators. The comparison conditional on both future early paths is descriptive, with substantially smaller support. The market tape keeps the first exact breach clock, recovery and signed terminal movement, and separate later-anchor excursion for each observation.

C02 remained positive across all leave-one-month-out runs (+32.9 to +35.8 pp), in both opening-history groups (+31.5 pp complete, +37.6 pp incomplete), and when each reference was counted once (+32.7 pp). C01, C03 and C04 remained positive across leave-one-month-out runs and both opening groups. C04 was effectively flat in October–November. C05’s raw overlap estimate of +6.38 pp fell to −0.40 pp after matching. Reference reuse was 76, 93, 60, 63, 98 and 7 across C01–C06 respectively on the primary support. The detailed ledgers retain matched/unmatched counts, both range balances, unique references, segment, range and VIX strata. For C05 the 15-minute range is part of the signal’s definition, so it is disclosed as balance and excluded from the matching cost. C05 and C06 retain the historical signed-return compatibility.

## Archived economics and chronological correspondence

The exact PCV2 join preserved selection, geometry, original Baseline and Conservative outcomes, Policy D and unresolved outcomes. Expectancy below averages supported dates. Stops and performance use resolved outcomes.

| Retrospective category | Baseline expectancy, Put / Call | Conservative expectancy, Put / Call | Baseline stop rate, Put / Call | Conservative stop rate, Put / Call |
| --- | --- | --- | --- | --- |
| P1 Sustained low risk | +$60.24 / +$68.28 | +$21.56 / +$19.17 | 4.85% / 2.67% | 17.11% / 19.81% |
| P2 Early safe then delayed | −$28.66 / −$51.17 | −$95.73 / −$113.40 | 59.24% / 65.30% | 90.51% / 97.39% |
| P4 Early risk then recovery | +$39.65 / +$43.66 | −$90.43 / −$97.02 | 24.59% / 22.35% | 88.48% / 90.06% |
| P5 Persistent adverse | −$135.17 / −$133.65 | −$123.55 / −$127.81 | 98.41% / 96.07% | 100% / 100% |

SLR-to-selection coverage was 1,145/1,458 Put and 867/1,363 Call. Both scenarios resolved for 1,126 Put and 858 Call SLR positions. Category geometry, relative buffer, MAE/MFE, holding duration, targets, wins, losses and stop overshoot are in the correspondence tables. Median initial relative buffer was 2.26 Put and 2.13 Call in P1 versus 1.98 and 1.94 in P2. The P4 scenario reversal and the no-touch stops within P1 show that geometry, holding/exit timing and original scenario sensitivity can decouple projected model economics from fixed-horizon underlying risk. These are observed correspondences. Their separate causal contributions were untested. Originally unresolved payoffs remain unknown.

Among the previously frozen candidate entries, SLR appeared in 37/109 MR019-S01 replay entries, 25/87 MR021 Put Location entries, 39/109 MR021 Call Location entries, and 38/123 MR024 Call Displacement entries. Of the respective non-SLR entries, 58, 48, 63 and 75 had a later SLR window start. These are hindsight counts. Earlier chronology verdicts, including MR024 V03, retain their original basis. No simulated waiting, admissions or new policy entered the analysis.

## Closure and next question

Close Pricing and Stop Sensitivity with MR027’s Stage A STOP and MR026 retained as the latest component sensitivity evidence. Keep Location + Momentum closed. These repeatedly studied sessions, overlapping candidate paths, and model-derived scenario outcomes limit interpretation. MR028 validates no executable strategy.

**Recommended next question:** Does Call Session Location by itself reproduce the registered increase in sustained low underlying risk in separately authorized confirmation data? This recommendation follows the frozen market ranking. No MR029 was started.
