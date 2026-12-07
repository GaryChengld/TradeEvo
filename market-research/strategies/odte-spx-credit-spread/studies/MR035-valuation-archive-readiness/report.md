# MR035 Position Valuation Archive Readiness

**Multiple limitations are verified.** The original raw PCV2 mark generator works independently of exit, while the adjusted export retains a narrower, lifecycle-dependent subset. Real inputs and intervals are also missing in the raw archive. The highest-priority improvement is prospective, exit-independent persistence of exact adjusted and interval marks with reason codes at every expected slot.

## Historical scope and reproduction

The clean dedicated Track B worktree, remote HEAD and registry matched the authorized MR034 base. The audit used 148 authorized sessions through 2026-11-24, including 3,552 scheduled morning decisions, 7,104 side observations, 5,195 exact PCV2 positions, and 143 frozen D01 entries (59 Put and 84 Call). Existing normalized whole-session profiles were read solely for retrospective input-capability accounting. The synthetic lifecycle reader has no such access. MR006-S01, MR018, MR025–MR027 and MR032–MR034 evidence was authenticated. No historical valuations were created and no historical lifecycle was replayed. [Sources and function-level trace](existing-architecture.md)

Raw archive coverage remains **1,588/5,195 (30.57%)** from entry through the required Policy D liquidation support. The D01 subset has 33/143 complete raw close prefixes through cutoff (23.08%). The old adjusted archive has zero complete entry-to-cutoff prefixes in either cohort and scenario. Existing raw tail observations were retained after original exits. The audit verified at least one such raw/adjusted retention mismatch on 5,134 PCV2 positions across 143 dates, including 141 D01 positions. The historical result is about archive availability under original clocks. It supplies no reconstruction or historical parity proof.

## Verified causes and unknowns

Counts below use distinct position-clocks across scenarios within each cause. Positions and dates are not additive across causes. PCV2 totals include D01.

| Layer and verified primary reason | PCV2 clocks / positions / dates | D01 clocks / positions / dates |
| --- | ---: | ---: |
| Adjusted retention after original exit | 185,548 / 5,134 / 143 | 6,347 / 141 / 141 |
| Adjusted omission on active deadline paths | 10,937 / 258 / 51 | 213 / 4 / 4 |
| Interval omitted because previous eligible price clock was absent | 6,655 / 3,601 / 112 | 239 / 110 / 110 |
| Raw close missing with confirmed timestamp-eligible VIX absence | 2,886 / 942 / 39 | 163 / 36 / 36 |
| Raw close missing with verified VIX rejection or invalid input | 279 / 273 / 14 | 12 / 11 / 11 |
| Raw close missing with confirmed SPX observation absence | 32 / 32 / 1 | 1 / 1 / 1 |
| Raw close missing, underlying cause UNKNOWN | 5,657 / 3,364 / 103 | 191 / 101 / 101 |
| Adjusted missing, primary cause UNKNOWN | 7,719 / 3,391 / 105 | 249 / 102 / 102 |

Existing raw close records agree with the eligible original price-clock grid. In the 5,657 unexplained raw gaps the normalized VIX tag was `missing_or_non_numeric`. That establishes unavailable original pricing input. The archive cannot distinguish a genuinely absent raw input from a nonnumeric candidate for those gaps. The retained observations do not establish separate primary timestamp alignment, identity mismatch, missing source OHLC or generator failure when original inputs were available. An absent interval debit can instead follow exactly from the predecessor selection rule. A missing adjusted mark can have a raw sibling, but its exact adjusted value is left missing. The machine-readable ledger preserves all applicable flags and canonical reason precedence.

## Capability landmarks

Each row here includes all positions in the cohort, including after original exit and unknown lifecycle scope. Entry adjusted support is the original entry credit. Subsequent support is archived exit-debit availability. Period-specific dates, all requested input and prefix measures, and active/after-exit/unknown splits are in `capability-matrix.json`.

| Cohort and horizon | Expected | SPX and OHLC | Eligible VIX | Raw spread | Raw interval | Raw close prefix | Adjusted B / C | Adjusted prefix B / C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D01 entry | 143 | 143 | 143 | 143 | — | 143 | 143 / 143 | 143 / 143 |
| D01 30 minutes | 143 | 143 | 138 | 138 | 134 | 110 | 118 / 73 | 98 / 60 |
| D01 deadline | 143 | 143 | 137 | 137 | 134 | 33 | 4 / 0 | 0 / 0 |
| PCV2 entry | 5,195 | 5,195 | 5,195 | 5,195 | — | 5,195 | 5,195 / 5,195 | 5,195 / 5,195 |
| PCV2 30 minutes | 5,195 | 5,195 | 5,025 | 5,025 | 4,843 | 4,221 | 4,280 / 2,915 | 3,611 / 2,425 |
| PCV2 deadline | 5,195 | 5,195 | 5,015 | 5,015 | 4,925 | 1,588 | 197 / 86 | 0 / 0 |

The 30-minute all-scope adjusted prefix includes supported original exits exactly at that clock. For original known-open opportunities only, the independent join reproduces MR034: exact adjusted +30 records were **113/118 Baseline** and **69/71 Conservative**, and usable full prefixes were **95/118** and **56/71**. Across the excluded Baseline prefix records, the primary cause count by affected observation was 22 omissions due to the deadline-path filter, eight VIX absences, four input rejections and 13 unknowns. Conservative had four, three and nine in the latter three categories, respectively. Counts are missing observation slots within prefixes, not the number of affected positions. MR034 remains stopped with six and twelve supported threshold-crossing dates. The existing MR034 atlas still applies.

## Design and synthetic verification

Versioned immutable position, valuation and completeness schemas define source and pricing identity, the expected slot grid, per-scenario adjusted close, per-extreme interval support and explicit missingness. The historical raw spread tape lacks per-leg values, precise named-extremum pricing inputs, complete exact adjusted scenario paths, and end-to-end rejection and write status. A separate lifecycle result record holds resolved or unresolved outcomes. The reader releases one exact current-clock record and filters scenario fields. A future production implementation would enforce the same boundary outside the lifecycle process. [Architecture, causal contract and schemas](architecture.md)

One synthetic valuation sequence supported two independent consumers. One stopped earlier, the other accessed later available observations, and both sequence and earlier outcome remained immutable. The supported close, ambiguous interval and scheduled deadline fixtures matched the inherited pure Policy D implementation across the verified scenario pairs. Separate fixtures kept missing marks explicit and unavailable required intervals unresolved. No pricing process was connected, and these checks provide no historical lifecycle or modeled accuracy claim. [Verification](verification.md)

## Research decision

Archive limitation is **multiple causes**, dominated by lifecycle-dependent adjusted retention at the export layer. **One next question:** can a separately authorized, observation-only writer retain scenario-adjusted and interval marks plus per-slot provenance through the existing cutoff, independently of any policy exit? Source and predecessor-clock coverage would remain monitored, and an approved historical or prospective replay would still require separately authorized parity checks. MR034's original 90% applicability and six-observation support gates and 20 intervention dates per scenario remain fixed. [Inactive prospective plan](readiness-plan.md)

D01 remains the exploratory reference. D02 stays failed, D03 stays insufficiently supported, MR028 C02 is frozen, and both research closures remain. MR036 remains unstarted.
