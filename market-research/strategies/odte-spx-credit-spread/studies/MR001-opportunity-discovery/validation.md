# MR001 validation

## Before the batch

Fourteen synthetic tests passed, including direct execution of the existing Java calculator on put and call legs, regular and shortened-session intrinsic value, causal snapshot alignment, 09:35 first-candle fallback, missing and duplicate records, invalid credit or strikes, fixed and oracle exits, conservative treatment of competing intrabar thresholds, sensitivity bounds, grouping, and non-overlapping daily selection. JDK 25 and the existing Jackson 2.21.4/2.21 jars were used. The first sample attempt surfaced the existing Jackson dependency of `ParamKind`; the bridge was corrected without modifying production source. The failed run remains in the external archive.

Sample run `20261204T165138Z-7742da3b24` examined six distinct categories selected by exploratory session context. April 2 was the upward sample, November 5 downward, May 18 sideways, November 24 high VIX, September 4 low VIX, and April 1 incomplete. It evaluated 759 puts and 753 calls across 6 days and found 241 compatible-config windows across 5 days. The April 1 profile is present with zero qualifying windows.

For every sample candidate with pricing, validation checked strike ordering, bounded debits, indicator availability at entry, and later exit timestamps. All selected holding intervals were disjoint and all six SVGs parsed. The sample matched 148 read-only input hashes before and after execution.

## Scope note

The initial schema probe parsed the archive before the committed Track A holdout cutoff was identified and displayed structural sample excerpts for November 27 and December 3. Subsequent inspections and valuations enforce the November 24 cutoff before file reads. Sample results and configurations use opened data only. The affected initial probe should be considered when assessing the independence of future holdout work.
