# MR027 archive capability report

**Decision: STOP at Stage A.** The existing raw archive provides complete entry-to-deadline close and interval valuation support for 1,588 of 5,195 selected positions (30.57%). Each of the four preregistered coverage gates failed.

| Required population | Complete / selected | Coverage | Gate |
| --- | ---: | ---: | --- |
| Put | 868 / 2,827 | 30.70% | Fail |
| Call | 720 / 2,368 | 30.41% | Fail |
| Put original deadline → Conservative stop | 35 / 104 | 33.65% | Fail |
| Call original deadline → Conservative stop | 16 / 68 | 23.53% | Fail |

## Archive capability

The audit reconciled the 148 authorized dates, 3,552 morning marks, 7,104 construction attempts and 5,195 selected PCV2 positions through the authenticated original archive and MR026 support freeze. Raw path identities matched the archived geometry and configuration. The selected population includes 4,431 reused MR019 paths and 764 MR019-S01 paths. Complete support spans 59 Put and 57 Call dates.

| Audit item | Put | Call |
| --- | ---: | ---: |
| Raw observations strictly after Baseline exit | 2,666 | 2,267 |
| Raw observations strictly after Conservative exit | 2,737 | 2,321 |
| Raw observations strictly after both known exits | 2,615 / 2,779 | 2,242 / 2,344 |
| Fully reconstructable paths, class A | 868 | 720 |
| Partial contiguous paths, class B | 3 | 3 |
| Discontinuous paths, class C | 1,956 | 1,645 |
| Positions missing intermediate close valuation | 1,959 | 1,648 |
| Missing intermediate close valuations | 4,648 | 4,026 |
| Positions missing required interval information on an observed mark | 1,943 | 1,632 |
| Observed marks missing required interval information | 3,415 | 2,871 |
| Positions missing deadline close valuation | 92 | 88 |
| Complete raw support for original target → stop | 206 / 613 | 228 / 633 |
| Complete raw support for all original Conservative-only stops | 241 / 735 | 244 / 710 |

Missingness flags may overlap. Classes D, E and F have zero exclusive assignments under the registered precedence. All 172 original deadline-to-stop transitions have an archived deadline close. The 121 that fail the complete gate have missing intermediate close and interval support. A post-exit observation verifies archive continuation at a specific timestamp. Full reconstruction requires every expected close and the applicable interval extrema used by the original ambiguity branch.

## MR026 comparison and downstream status

| Metric | MR026 Put / Call | MR027 status |
| --- | --- | --- |
| Exact original adjusted common support | 2,633 / 2,257 positions | Authenticated and unchanged |
| Original contiguous adjusted prefix | 2,517 / 2,162 positions | Authenticated and unchanged |
| All four lifecycles resolved | 52 / 87 | Replay unreached |
| Original target-to-stop identified | 532 / 550 | No newly attributed events |
| Original deadline-to-stop identified | 0 / 0 | No newly attributed events |
| 30-minute lifecycle identification bounds | [−47.07, +50.23] / [−53.25, +56.73] pp | No revised bounds |

MR026 alone identified 462 Put and 478 Call target-to-stop transitions requiring both components. The MR027 raw capability numerator measures available inputs. Original lifecycle parity, four-scenario resolution, component dominance, interaction, transition attribution, paired economics and all three completeness references are unevaluated under MR027. The previously published bounds remain the latest estimates. MR025’s same-mark credit shares and MR026’s small component contrasts retain their interpretations. No reconstructable subset was replayed after the gate failed.

## Exact frozen books

| Book | Complete raw support / original exact positions |
| --- | ---: |
| MR019-S01 E01, A, B | 30/109, 31/140, 14/57 |
| MR021 Put E01, A, B | 19/87, 33/144, 22/80 |
| MR021 Call E02, A, B | 26/109, 33/144, 19/74 |
| MR024 E01, A, B | 30/123, 33/144, 22/75 |

All preserved original books, admissions, modeled economics and verdicts remain unchanged, including MR024 V03. Book counts measure raw path capability.

## Conclusion

Recommend closing the pricing and stop sensitivity branch. Archive gaps block the planned expansion under the registered research contract. The diagnostic uses repeated exploratory sessions. Any reconstructed valuation would still be model-derived, the approximately 20% valuation tolerance remains empirically uncalibrated, and Conservative remains a joint model stress test.

One next research question, subject to separate authorization: Which entry-known morning market conditions are associated with limited adverse excursion over 15, 30, 60 and 120 minutes?
