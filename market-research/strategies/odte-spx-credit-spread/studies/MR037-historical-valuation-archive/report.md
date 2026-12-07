# MR037 Historical Valuation Archive Transformation and Policy D Parity

## Decisions

- **D01 pilot: PASS**. 143 exact selected positions, 286/286 exact Policy D lifecycles and 0 differences. Adjusted overlap: 569 direct exact, 4,048 exact stored headroom, 0 different and 0 unsupported.
- **Full PCV2: PASS**. 5,195 exact selected positions, 10,390/10,390 exact Policy D lifecycles and 0 differences. Adjusted overlap: 20,681 direct exact, 151,620 exact stored headroom, 0 different and 0 unsupported.

The frozen D01 schedule still has 148 dates, 143 entries (59 Put and 84 Call), five known no-admission dates, and 49 entry-anchored SLR captures (34.27%). Exact position-level parity includes 142 resolved and one unresolved Baseline outcome and 141 resolved and two unresolved Conservative outcomes. The historical known net sums from the exact originals are $1,286.1490455478788 and −$7,441.556294762331.

## Raw support and recovered retention

| Scope | Recorded slots | Supported raw and adjusted closes | Supported raw and adjusted intervals | Missing raw closes | Complete close prefix to cutoff | Complete required-interval prefix to cutoff |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D01 pilot | 8,140/8,140 | 7,773 (95.49%) | 7,403 | 367 | 33/143 | 33/143 |
| Full PCV2 | 253,898/253,898 | 245,044 (96.51%) | 233,473 | 8,854 | 1,588/5,195 | 1,588/5,195 |

The full archive has 144 position-bearing partitions on the preserved 148-date calendar. The pilot has one partition on each of its 143 admission dates. The 4,431 PCV1-reused and 764 PCV2-new paths retain their original lineage. All D01 records and per-position source provenance were identical between Stage A and Stage B.

Physical recording was 100%. Both scenarios share raw support and preserve the same supported clock counts after adjustment. Archived intervals are numerical min/max pairs. Per-leg values, named high/low valuations and request-level historical provenance remain unavailable. All overlap headroom comparisons use the original forward subtraction. The stored headroom alone does not identify a unique unrounded debit.

| Scope | Recovered after original exit | Recovered during active deadline lifecycle | Other retention or unknown |
| --- | ---: | ---: | ---: |
| D01 pilot | 6,347 | 213 | 58 |
| Full PCV2 | 185,548 | 10,937 | 2,062 |

| Scope | All distinct recovered clocks | Recovered scenario values | Raw VIX absent / rejected | Raw SPX absent | Unknown raw causes |
| --- | ---: | ---: | ---: | ---: | ---: |
| D01 pilot | 6,435 | 11,212 | 163 / 12 | 1 | 191 |
| Full PCV2 | 191,743 | 328,078 | 2,886 / 279 | 32 | 5,657 |

Recovery figures are distinct position-clocks within a cause. A clock can appear in different categories under different scenarios, so these counts cannot be added. The external summary contains the two scenario-specific counts and availability at entry, 5, 10, 15, 20, 25, 30, 45, 60, 90 and 120 minutes, and the original proxy, separately for Put and Call. The recovered archive adds scenario valuations derived from retained spreads. The original verified input causes and unknowns remain visible through MR035 source lineage.

MR035 identified 6,655 absent predecessor intervals, 2,886 confirmed VIX absences, 279 rejected inputs, 32 confirmed SPX absences and 5,657 unknown raw-gap causes in the full archive. Restricting the interval census to required Policy D slots leaves 6,286 supported closes without a required predecessor-priced interval. The original 6,655 count includes 369 policy-exempt liquidation proxy slots. No missing price was regenerated.

## Acceptance gates

| Gate | Pilot | Full PCV2 |
| --- | --- | --- |
| G01 Source and identity | PASS | PASS |
| G02 Expected-slot recording | PASS | PASS |
| G03 Raw values and bounds | PASS | PASS |
| G04 Original adjustment and provenance | PASS | PASS |
| G05 Historical adjusted observable parity | PASS | PASS |
| G06 Historical Policy D parity | PASS | PASS |
| G07 Causal and archive integrity | PASS | PASS |
| G08 Independent reproduction and complete Track B suite | PASS | PASS |

All 354 Track B tests passed. Each accepted stage compares the compressed parity ledgers and all indexed archive checksums across independent processes. [Verification and discarded-run history](verification.md)

## Measured runtime and storage

| Scope | Archive MiB | Bytes/slot | Transform / validation / serialization s | Writer s | Sequential replay s | Retrospective verification s | Main process peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D01 pilot | 22.7 | 2920 | 0.72 / 24.48 / 0.88 | 42.03 | 14.33 | 5.39 | 265.3 |
| Full PCV2 | 712.6 | 2943 | 31.26 / 860.83 / 31.36 | 1022.91 | 285.02 | 50.87 | 491.9 |

- D01 pilot writer throughput 194 slots/s. Transform 11314 slots/s and JSON serialization 9221 slots/s.
- Full PCV2 writer throughput 248 slots/s. Transform 8123 slots/s and JSON serialization 8095 slots/s.

- D01 pilot end-to-end: 85.7 s primary and 84.7 s independent reproduction.
- Full PCV2 end-to-end: 1492.8 s primary and 1491.1 s independent reproduction.

Primary-run timings and peak main-process working set are measured separately from deterministic outputs. Writer time includes validation and serialization. Archives are uncompressed. Parity ledgers are deterministic gzip. No calculator runtime was incurred.

## MR034 capability

**Historical readiness: NOT READY.** Applicability inherits the original known-open and resolution clocks. Six adjusted observations form the original close-prefix requirement. Interval-prefix support is reported separately.

| Scenario | Identifiable status | Exact checkpoint | Usable close prefix | Supported mechanical crossing dates |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 142/143 (PASS) | 113 → 117/118 | 95 → 97/118 (82.20%, FAIL) | 6 → 6 (INSUFFICIENT SUPPORT) |
| Conservative | 141/143 (PASS) | 69 → 69/71 | 56 → 56/71 (78.87%, FAIL) | 12 → 12 (INSUFFICIENT SUPPORT) |

| Scenario | Newly supported prefixes | Recovered observations in those prefixes | Six interval marks supported |
| --- | ---: | ---: | ---: |
| Baseline | 2 | 12 | 97 |
| Conservative | 0 | 0 | 56 |

The crossing counts are capacity diagnostics only. The run executed no D03 decisions and produced no early-exit payoffs. The original MR034 Stage A stop remains valid.

## Artifacts

- D01 pilot archive and ledgers: `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR037-historical-valuation-archive\runs\20261207T182900Z-0370000005`.
- D01 pilot independent reproduction: `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR037-historical-valuation-archive\runs\20261207T182900Z-0370000006`.
- Full PCV2 archive and ledgers: `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR037-historical-valuation-archive\runs\20261207T183000Z-0370000007`.
- Full PCV2 independent reproduction: `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR037-historical-valuation-archive\runs\20261207T183000Z-0370000008`.
- MR034 capability receipt and ledger: `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR037-historical-valuation-archive\runs\20261207T190134Z-1228219c0a`.

## One recommended next question

Can a separately authorized observation-only capture improve the missing causal valuation prefixes that still block the frozen 30-minute checkpoint?

Original historical outcomes and earlier strategy verdicts are preserved. No historical calculator requests, new pricing, new policy evaluation, or new data access outside the authorized sessions occurred.
