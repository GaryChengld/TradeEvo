# IRACS-SEQDECISION-0.1 statistical method (PROPOSED, normative once registered)

Method identifier: `IRACS-JDMB-1` (joint date-level moving-block bootstrap, version 1). This text is the normative specification; an implementation that differs in any clause is NONCONFORMANT (see [verification](verification-and-traceability.md)).

## 1. Inputs to the resampler

- SM-1. The ordered calendar `D = (d_1, ..., d_N)` of the population tier: for the exploratory tier the 148 registered dates in ascending order; for the confirmation tier the registered future sessions in ascending order. `N >= block length`.
- SM-2. For every policy variant in the comparison, a per-date record (action, clock, side, label SAFE/UNSAFE/UNKNOWN, taxonomy flags) computed **once** from fixed decisions. Policy decisions are never recomputed inside a draw.
- SM-3. All unsupported, missing-prediction and NO_TRADE dates remain at their calendar positions with their registered states.

## 2. Index generation (exact)

- SM-4. Block length `b` in {5 (primary), 10 (sensitivity)}. Number of blocks per draw `J = ceil(N / b)`. Draws `r = 0, ..., B - 1` with `B = 10,000`.
- SM-5. Start position of block `j` (0-based) in draw `r`: `u = first 8 bytes, big-endian unsigned, of SHA-256(stream_id_bytes (32 bytes) || r as 8-byte big-endian || j as 4-byte big-endian)`; `start = 1 + (u mod (N - b + 1))` (1-based calendar index). Blocks are overlapping, **non-circular**: block j covers positions `start, ..., start + b - 1`, always inside `1..N`.
- SM-6. The draw's index sequence is the concatenation of the J blocks in order, truncated to its first `N` entries. One sequence per draw is applied **jointly** to every policy, both sides and every comparator in the comparison (cross-policy and cross-side pairing preserved by construction, because the unit is the date).
- SM-7. No union-of-supported-dates stream, no side-specific independent stream and no re-ordering is used. A secondary analysis that wants independent side streams must be registered as a distinct method identifier.

## 3. Statistics per draw

- SM-8. For a draw with index sequence `I`: each date-level quantity of a policy is the mean over `I` of its per-date indicator. Full-calendar population: denominator `N` (fixed). Supported or common population: denominator `n_I` = number of positions of `I` inside the population; if `n_I = 0` the draw is **degenerate** for that statistic and is excluded and counted; the share of degenerate draws must be <= PRM-DEG.
- SM-9. Conditional risk-breach rate per draw: `sum U / sum E` over `I`; degenerate if `sum E = 0`.
- SM-10. Adverse and favourable treatments of UNKNOWN outcomes are computed per draw from the same index sequence.
- SM-11. Combination across sides is not an average of side estimates. Side-restricted secondary runs reuse the same index sequence restricted to the side-restricted records (SM-8).

## 4. Intervals, tails and multiplicity

- SM-12. Order statistics use 1-based rank `k` of the sorted draw values. Lower bound at tail `alpha`: rank `ceil(alpha x (B + 1))`; upper bound: rank `B + 1 - ceil(alpha x (B + 1))`.
- SM-13. Primary family: `m = 4` comparisons, family level 0.05 one-sided, Bonferroni per-comparison tail `alpha = 0.05 / 4 = 1/80`. With `B = 10,000`: `ceil(10,001 / 80) = 126`, so the lower bound is the 126th smallest value and the upper bound the 9,875th smallest.
- SM-14. Secondary and descriptive intervals: two-sided 95%, `alpha = 0.025` per side, lower rank `ceil(0.025 x 10,001) = 251` and upper rank `10,001 - 251 = 9,750` by the SM-12 rule. Reported without multiplicity control and labelled SECONDARY or EXPLORATORY.
- SM-15. Point estimates are computed on the original date order (identity index sequence), not as bootstrap means.
- SM-16. The block-10 sensitivity uses its own `stream_id` (block length differs) and may not change a verdict; a verdict that depends on the block length is reported as `BLOCK_SENSITIVE` beside the primary verdict.

## 5. Stream identity and hash hierarchy (no circularity)

- SM-17. `calendar_hash = SHA-256` of the UTF-8 text of the ordered ISO dates, one per line, LF-terminated.
- SM-18. `stream_id = SHA-256` of the canonical JSON (sorted keys, compact separators, UTF-8) of `{"family":"IRACS-SEQDECISION-0.1","protocol_core_hash":..., "tier":"EXPLORATORY"|"CONFIRMATORY","comparison_id":...,"population_id":...,"calendar_hash":...,"block_length":...,"n_draws":...,"method_id":"IRACS-JDMB-1"}`.
- SM-19. `protocol_core_hash` is defined in protocol SD-HASH-1 and excludes every `stream_id`. Stream identities are written only to the generated `stream-registry` artifact, whose hash is bound by the receipt. Exploratory and confirmatory identities differ by `tier` and `calendar_hash`; a confirmatory identity is never reused for exploration.
- SM-20. The receipt records `protocol_core_hash`, `stream-registry` hash, traceability-matrix hash, implementation commit and the structural preflight evidence hash. The evaluator recomputes every `stream_id` and stops on mismatch.

## 6. Missing-data and unknown-outcome handling

- SM-21. Unsupported, missing or ineligible dates are never dropped from the full-calendar population. They enter as NO_TRADE (risk-based policies) or per protocol SD-POL-1 (P1).
- SM-22. UNKNOWN outcomes are not imputed. They enter the adverse and favourable treatments (protocol SD-EST-5). A date with no available outcome artifact for an entered candidate is UNKNOWN.
- SM-23. Missing evolution history is not imputed: it makes P4 inadmissible for that clock only (protocol SD-EVO-6).

## 7. Reference resampler requirement

An independent reference resampler, written from this text by a separate process, must reproduce the index sequences of draws 0..B-1 for a registered synthetic calendar and every block length, bit-for-bit, before any historical run. Details in [verification](verification-and-traceability.md).
