# MR002 — Morning trading opportunity analysis

The fixed-policy results support prioritizing morning behavior for the next descriptive research phase. Before noon, 144 of 145 days (99.3%) had a baseline favorable entry and 143 (98.6%) had an entry favorable under both baseline and conservative pricing for the same configuration and policy. With a 13:00 exit deadline, 143 days still had a robust entry and 126 had two distinct, non-overlapping robust opportunities somewhere in the candidate universe. These are retrospective labels based on modeled valuations. Whether they can be recognized at entry or executed at comparable prices remains open.

## Scope and evidence

MR002 reused 148 audited MR001 profiles through 2026-11-24. The day denominator is 145 analyzable sessions. Three opened sessions with no usable VIX are retained with insufficient coverage. MR002 used generated artifacts only and never read raw or sealed session contents. The full-day MR001 data and prior outputs remain intact. The source clock uses candle completion time and an approximate ten-second indicator capture delay. [Timestamp audit](timestamp-audit.md)

Full-session results reproduced exactly 56,784 fixed and 7,717 oracle favorable cells, and 13,906 fixed and 1,974 oracle robust cells. Fixed results count candidate-policy cells. Oracle results use the best observable exit with hindsight. Capped cases inherit the calculator, costs, pricing stresses and quality criteria. Required liquidation marks are 12:55:10 and 13:55:10 ET. Exits requiring missing marks remain unassessable. [Methodology and execution assumptions](design.md)

## Coverage and first opportunity

One date had favorable fixed opportunities observed only in the afternoon. Its missing morning observations preclude a confident absence claim. Every analyzable date had some favorable fixed entry during the full session, including singletons. Before 12:30, 145 dates had a favorable fixed entry and 144 had a robust entry. The full-session oracle had three dates without an observed favorable candidate.

| Entry strictly before ET | Fixed baseline days | Fixed robust days | Oracle baseline days | Oracle robust days |
| --- | ---: | ---: | ---: | ---: |
| 10:00 | 142 (97.9%) | 93 (64.1%) | 51 (35.2%) | 13 (9.0%) |
| 10:30 | 144 (99.3%) | 137 (94.5%) | 80 (55.2%) | 23 (15.9%) |
| 11:00 | 144 (99.3%) | 143 (98.6%) | 88 (60.7%) | 32 (22.1%) |
| 11:30 | 144 (99.3%) | 143 (98.6%) | 94 (64.8%) | 39 (26.9%) |
| 12:00 | 144 (99.3%) | 143 (98.6%) | 100 (69.0%) | 43 (29.7%) |
| 12:30 | 145 (100.0%) | 144 (99.3%) | 102 (70.3%) | 47 (32.4%) |
| 13:00 | 145 (100.0%) | 144 (99.3%) | 106 (73.1%) | 49 (33.8%) |
| 14:00 | 145 (100.0%) | 144 (99.3%) | 116 (80.0%) | 55 (37.9%) |
| Full session | 145 (100.0%) | 144 (99.3%) | 142 (97.9%) | 141 (97.2%) |

A noon cutoff sacrifices one baseline fixed day and one robust fixed day versus the full session. The 12:30 and 14:00 cutoffs preserve all observed fixed day coverage. The noon, 12:30, and 14:00 cutoffs retain 689, 854, and 1,419 of 2,118 full-day robust fixed zones by zone start. Oracle robust coverage falls from 141 days full-session to 43 before noon.

The first-clock table reports median, interquartile range and number of dates with a qualifying entry. The any-side and direction columns include isolated entries. The stable column requires at least two adjoining eligible marks.

| Mode and quality | Any side ET | Put ET | Call ET | First stable zone ET |
| --- | --- | --- | --- | --- |
| fixed baseline | 09:40:10 (09:35:10–09:40:10) [145] | 09:40:10 (09:40:10–10:00:10) [145] | 09:45:10 (09:40:10–10:10:10) [143] | 09:40:10 (09:35:10–09:40:10) [144] |
| fixed robust | 09:50:10 (09:40:10–10:05:10) [144] | 10:17:40 (09:48:55–11:16:25) [144] | 10:25:10 (09:50:10–11:40:10) [141] | 10:20:10 (09:52:40–10:55:10) [143] |
| oracle baseline | 10:15:10 (09:40:10–12:58:55) [142] | 14:30:10 (10:15:10–14:30:10) [141] | 14:30:10 (10:13:55–14:30:10) [140] | 10:42:40 (10:00:10–14:10:10) [142] |
| oracle robust | 14:30:10 (11:05:10–14:35:10) [141] | 14:35:10 (14:11:25–14:45:10) [136] | 14:30:10 (14:30:10–14:45:10) [128] | 14:35:10 (14:11:25–14:50:10) [126] |

## Entry segments and deadline comparisons

Case E fixed rates use assessable cells for baseline and jointly assessable cells for robust. Zone counts are split at segment boundaries. The day column counts unique dates with a robust zone in the segment. The external tables include all segments, both modes, spread and policy splits, conditional rates, outcome tails, and coverage denominators.

| Entry ET | Scheduled | Assessable | Favorable rate | Robust rate | Robust zones | Days with robust zone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 09:30–10:00 | 8,880 | 6,999 | 44.9% | 10.4% | 114 | 93 |
| 10:00–11:00 | 21,312 | 19,467 | 47.0% | 10.8% | 315 | 137 |
| 11:00–12:00 | 21,312 | 19,647 | 49.6% | 10.6% | 300 | 135 |
| 12:00–12:30 | 10,656 | 9,909 | 51.6% | 11.8% | 182 | 124 |
| 12:30–14:00 | 31,968 | 29,543 | 55.3% | 12.7% | 587 | 143 |
| 14:00–15:00 | 21,312 | 19,444 | 50.9% | 15.5% | 525 | 141 |
| 15:00–16:00 | 14,208 | 11,736 | 29.0% | 10.0% | 235 | 124 |

| Case | Fixed baseline / robust days | Fixed baseline / robust zones | Stable robust fixed zones | Oracle baseline / robust days | Missing fixed liquidation cells |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 144 / 143 | 805 / 689 | 257 | 100 / 43 | 0 |
| B | 144 / 143 | 785 / 676 | 253 | 144 / 140 | 467 |
| C | 145 / 144 | 933 / 841 | 318 | 144 / 127 | 171 |
| D | 145 / 144 | 1,308 / 1,155 | 435 | 145 / 141 | 501 |
| E | 145 / 144 | 1,955 / 2,118 | 785 | 142 / 141 | 0 |

Case B contains 4,869 qualifying fixed cells across 676 robust zones, of which 253 are stable. Case C yields 841 robust fixed zones, of which 318 are stable. Case D also admits early-afternoon entries and yields 1,155 robust fixed zones. These totals describe the breadth of opportunities across compatible cohorts.

| Case B robust cells valued under | Median net P&L, p05–p95 | Median / p95 marked MAE | Median return on risk | Median hold |
| --- | ---: | ---: | ---: | ---: |
| Baseline | $132 ($75–$229) | $0 / $0 | 21.6% | 50 min |
| Conservative | $82 ($27–$170) | $53 / $103 | 12.5% | 60 min |

## Pricing stress and risk

Of the favorable baseline fixed cells, 22.4% before noon and 30.5% after 14:00 remained favorable under conservative pricing. Morning results were more sensitive to the combined price and cost stress. Each scenario's rate uses its own assessable denominator.

| Case E scenario | Before 12:00 favorable cells and rate | After 14:00 favorable cells and rate |
| --- | ---: | ---: |
| baseline | 22,030 (47.8%) | 13,304 (42.7%) |
| conservative | 4,927 (10.7%) | 4,069 (13.5%) |
| optimistic | 34,964 (75.8%) | 19,971 (62.1%) |
| iv-lower | 21,874 (47.4%) | 12,370 (40.0%) |
| iv-higher | 22,477 (48.8%) | 16,931 (53.1%) |

The pooled Case E risk comparison includes 46,113 morning and 31,180 late assessable fixed cells. Morning positions lasted longer and showed larger dollar MAE and worse loss tails. Late positions had steeper modeled responses to a fixed adverse SPX move and larger tail stop overshoots.

| Metric | Before 12:00 | After 14:00 |
| --- | ---: | ---: |
| Median / p95 MAE | $63 / $356 | $9 / $212 |
| Median / p95 MAE as share of entry credit | 32.0% / 154.1% | 24.2% / 256.8% |
| Median / p05 net P&L | $29 / −$341 | $27 / −$208 |
| Median net return on risk | 5.1% | 3.5% |
| Median hold / time to expiry at entry | 60 / 315 min | 25 / 75 min |
| Observed short-strike breach during hold | 32.8% | 8.2% |
| Median minimum signed distance from short strike | 6.3 pt | 11.5 pt |
| p95 five-minute debit increase | $65 | $51 |
| Median / p95 stop overshoot | $24 / $118 | $21 / $190 |
| Median debit increase under adverse 5 / 10 / 20-point shocks | $39 / $82 / $187 | $43 / $104 / $284 |
| Median modeled short-position Gamma | −0.15 USD/pt² | −0.60 USD/pt² |
| Median effect of doubled fees and slippage at the same exit | −$7 | −$7 |

Across 48 matched side/spread/policy/hold-duration strata with at least 20 cells per time period, the median morning-minus-late dollar MAE difference was $6. Morning dollar MAE was lower in 18 strata, and MAE as a share of credit was lower in 36. The median adverse 10-point shock difference was −$44. Matching is descriptive and leaves market path and regime differences in the comparison.

## Representative selections

Under the 13:00 deadline, two non-overlapping robust opportunities existed on 126 dates. Earliest-first found a compliant pair on 122 dates and quality-first on 89. Both choose at most one entry per zone and disallow overlap through the later of baseline and conservative exits. Quality-first ranks the worse-scenario MAE against baseline credit. The daily P&L figures sum selected retrospective examples under the stated assumptions.

| Selection | 0 / 1 / 2 days | Median first entry | Median last exit | Median trade P&L baseline / conservative | Median conservative MAE | Median baseline hold | Median conservative daily P&L on selected days, p05–p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Earliest-first | 2 / 21 / 122 | 09:50:10 | 11:50:10 | $149 / $91 | $70 | 35 min | $172 ($59–$263) |
| Quality-first | 2 / 54 / 89 | 10:10:10 | 12:30:10 | $138 / $95 | $22 | 45 min | $151 ($61–$284) |

| Date | Side | Classification | Entry ET | Exit ET | Estimated net P&L | Marked MAE |
| --- | --- | --- | --- | --- | ---: | ---: |
| 2026-04-01 | CALL | unfavorable | 09:45:10 | 10:45:10 | −$87 | $85 |
| 2026-04-02 | PUT | robust | 09:45:10 | 10:20:10 | $88 | $0 |
| 2026-04-06 | PUT | unfavorable | 09:50:10 | 10:50:10 | −$13 | $23 |
| 2026-04-08 | CALL | robust | 09:50:10 | 10:45:10 | $87 | $0 |

## Reproduction and follow-up

Replay `20261204T174926Z-c13838f08a`, analysis `20261204T175743Z-d9af05a5a6`, source MR001 run `20261204T165424Z-0838c836e1`. The manifests preserve source, calculator and input hashes. The datasets, 11 SVGs and CSV tables are outside Git under the morning analysis output root. The 23 Track B tests passed. All 42,420 reconstructed baseline prefixes matched the archived paths. Full-output checks validated capped exit times, jointly observable robustness, disjoint representatives, and SVG structure. [Run and reproduction instructions](../../README.md) · [Output contract](../../schemas/morning-opportunities.md)

The model uses approximated capture seconds, proxy IV, and sampled underlying and spread estimates. Historical bid/ask, listed strikes, intrabar order, and exact fill costs are unresolved. Hindsight selection and discrete marks can produce zero marked MAE even when intrabar risk exists. Prioritize morning behavior in further descriptive research, with independently timestamped quotes, observations that distinguish robust morning zones from losses, and common holding horizons for comparing morning and late risk.
