# MR036 Exit-Independent Valuation Archive Writer

**Implemented and verified on the registered synthetic fixtures. All ten acceptance gates passed.** All 420 expected observation slots were recorded across 11 partitions. The original paths supplied 311 supported closes and 299 supported intervals, all retained. A physically present unsupported slot remains unsupported. Both scenarios retained exact supported raw and adjusted close and interval values through the fixed proxy, independently of any consumer exit. 22 synthetic Policy D scenario comparisons matched the original evaluator.

The unchanged Java pricing simulator ran only on synthetic normal and early-close market observations. The original scenario adjustments preserved factors, clipping, slippage, and one round-trip explicit fee at the modeled exit. Separate subprocesses enforced a trusted sequential clock and scenario-specific access. A consumer exit left the publication hashes unchanged. The process boundary relies on separate storage permissions if a consumer has an otherwise independently privileged OS identity.

The parent evidence remains unchanged. MR035 verified 185,548 raw-present adjusted gaps after an original exit and 10,937 adjusted omissions in active deadline paths. Missing predecessors affected 6,655 interval records. MR035 verified 2,886 VIX absences, 279 input rejections and 32 SPX absences. It retained 5,657 unknown underlying raw-gap causes. MR027 and MR034 remain stopped at their capability gates. Historical lifecycle parity remains untested.

## Acceptance gates

| Gate | Result |
| --- | --- |
| G01 | PASS — all position, slot, completeness and lifecycle records validated. Duplicate and inconsistent identity tests passed. |
| G02 | PASS — every expected slot recorded at the original clock, including unsupported slots and early-close cutoff. |
| G03 | PASS — exact raw close and named extrema, raw legs and both adjusted scenarios retained wherever fixture support exists. |
| G04 | PASS — independent readers reached different exits and partition hashes stayed unchanged. |
| G05 | PASS — unchanged calculator and original adjustment helpers. Exact clipping, boundary and cost tests passed. |
| G06 | PASS — explicit unsupported slots, distinct interval/close status, upstream cause evidence and UNKNOWN cases. |
| G07 | PASS — rejected premature reads, consumer clock commands and leap attempts. Only the authorized scenario was released. |
| G08 | PASS — all original Policy D comparator results matched, including strict stop, inclusive target, priority, ambiguity and gaps. |
| G09 | PASS — duplicate/overwrite rejection, quarantine and deterministic publication and manifests verified. |
| G10 | PASS — complete 348-test Track B suite and independent matching fixture hashes. |

## Synthetic measurement

| Metric | Measured |
| --- | ---: |
| Writer throughput, including validation, flushed files and tracemalloc | 37.2 records/s |
| Causal reader throughput, excluding setup | 1282.7 slots/s |
| Canonical slot record | 2,573 bytes/slot |
| Additional scenario fields | 283 bytes/slot |
| Completeness manifests | 3,254 bytes/position |
| Total partition footprint including provenance | 3,652 bytes/slot |
| Traced peak Python allocation per writer | 0.74 MiB |
| Separate validation / JSON serialization measurements across fixtures | 1.790 s / 0.075 s |
| Original Java valuation-path batches | 0.794 s |
| Slot JSON to gzip size ratio | 8.99:1 |

Timings are local wall-clock measurements. Startup, original Java compilation and entry selection are outside the Java valuation-path batch figure. Peak allocation is Python-traced writer memory and excludes Java and the broker. Published artifacts are uncompressed. The gzip ratio is a benchmark. At 60 slots per position the observed per-slot footprint and rate extrapolate to approximately 29.9 MiB and 231 writer seconds for 143 D01 positions, and 1085.7 MiB and 8380 writer seconds for 5,195 PCV2 positions. These estimates assume synthetic record mix and throughput, without production or historical benchmarking.

## Reproduction and remaining limitations

The complete Track B suite passed 348 tests. Independent processes reproduced the same two top-level deterministic artifact SHA-256 values and the indexed position, slot, completeness and provenance files in every partition. Each run retains separate timing data. Technical corrections, source commits and exact hashes are in the verification instructions and receipt.

- Primary run: `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR036-valuation-archive-writer\runs\20261207-verified-b333bfd3`
- Independent run: `C:\Workspaces\sharedData\ODTE-SPX\market-research\MR036-valuation-archive-writer\runs\20261207-reproduction-8c3b9017`

The historical spread archive lacks some raw inputs and exact interval provenance. The synthetic writer cannot infer named high/low prices or per-leg prices from the historical spread-only tape. Historical transformation would require a legacy provenance representation and an original adjusted-mark and lifecycle parity check. No historical valuation generation, migration, strategy evaluation or new data collection occurred.

**One next study.** MR037 can be considered for separate authorization to test how many adjusted retention omissions can be recovered from existing authenticated raw records while preserving original Policy D parity. The migration plan excludes new calculator requests.
