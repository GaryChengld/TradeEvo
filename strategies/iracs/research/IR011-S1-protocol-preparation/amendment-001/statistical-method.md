# IRACS-SEQDECISION-0.1 statistical method (REGISTERED revision 1)

Method identifier: `IRACS-JDMB-1` (joint date-level moving-block bootstrap, version 1). This text is the normative specification; an implementation that differs in any clause is NONCONFORMANT (see [verification](verification-and-traceability.md)). Revision 1 changes: exact rejection sampling (SM-5), all draws preserved with INCONCLUSIVE handling of undefined statistics (SM-8, SM-9), ranks for m = 5 (SM-13), PASS/FAIL multiplicity structure (SM-14), and the hash binding (SM-17 to SM-21).

## 1. Inputs to the resampler

- SM-1. The ordered calendar `D = (d_1, ..., d_N)` of the population tier: for the exploratory tier the 148 registered dates in ascending order; for the confirmation tier the registered future sessions in ascending order. `N >= block length`.
- SM-2. For every policy variant in the comparison, a per-date record (action, clock, side, label SAFE/UNSAFE/UNKNOWN, taxonomy flags) computed **once** from fixed decisions. Policy decisions are never recomputed inside a draw.
- SM-3. All unsupported, missing-prediction and NO_TRADE dates remain at their calendar positions with their registered states.

## 2. Index generation (exact)

- SM-4. Block length `b` in {5 (primary), 10 (sensitivity)}. Number of blocks per draw `J = ceil(N / b)`. Draws `r = 0, ..., B - 1` with `B = 10,000`.
- SM-5. **Block start by exact SHA-256 rejection sampling.** Let `M = N - b + 1` and `limit = floor(2^64 / M) x M`. For block `j` (0-based) of draw `r`, for attempt `a = 0, 1, 2, ...`: `u_a` = first 8 bytes, big-endian unsigned, of `SHA-256(stream_id_bytes (32 bytes) || r as 8-byte big-endian || j as 4-byte big-endian || a as 4-byte big-endian)`. Accept the first attempt with `u_a < limit` and set `start = 1 + (u_a mod M)` (1-based calendar index). Each accepted start is exactly uniform on `1..M`. Stop with an error after 64 attempts (probability below 2^-1000 for any N here; the error path exists only so that no loop is unbounded).
- SM-6. Blocks are overlapping and non-circular: block `j` covers `start, ..., start + b - 1`, always inside `1..N`. The draw's index sequence is the concatenation of the `J` blocks in order, truncated to its first `N` entries. One sequence per draw is applied **jointly** to every policy, both sides and every comparator in the comparison (the unit is the date).
- SM-7. No union-of-supported-dates stream, no side-specific independent stream and no re-ordering is used. A secondary analysis that wants independent side streams must be registered as a distinct method identifier.

## 3. Statistics per draw; undefined statistics

- SM-8. For a draw with index sequence `I`, each date-level quantity of a policy is the mean over `I` of its per-date indicator. Full-calendar population: denominator `N` (fixed), so SEY, UEY, unknown yield and TradeCoverage are always defined. Supported or common population: denominator `n_I` = number of positions of `I` inside the population.
- SM-9. **All B registered draws are always preserved and used. No draw is excluded.** A statistic is *undefined* in a draw if its denominator is zero (`n_I = 0` for a restricted population, or `sum E = 0` for the conditional risk-breach rate). If a statistic required by a comparison is undefined in **any** draw, that statistic's interval is reported UNDEFINED and the dependent verdict is INCONCLUSIVE with reason `DEGENERATE`. This applies to restricted-population (secondary) comparisons; the primary full-calendar yields are never undefined. The conditional risk-breach rate is a diagnostic: an UNDEFINED interval for it does not alter any verdict.
- SM-10. Adverse and favourable treatments of UNKNOWN outcomes are computed per draw from the same index sequence.
- SM-11. Combination across sides is not an average of side estimates. Side-restricted secondary runs reuse the same index sequence restricted to the side-restricted records (SM-8, SM-9).

## 4. Intervals, tails and multiplicity

- SM-12. Order statistics use the 1-based rank `k` of the sorted values of all B draws. Lower bound at tail `t`: rank `ceil(t x (B + 1))`. Upper bound: rank `B + 1 - ceil(t x (B + 1))`.
- SM-13. Primary family: `m = 5` comparisons, family level 0.05 one-sided. With `B = 10,000`:
  - PASS conditions, tail `1/100`: lower rank 101, upper rank 9,900.
  - FAIL conditions, tail `1/200`: lower rank 51, upper rank 9,950.
  - Secondary two-sided 95% (tail 0.025 each side): lower rank 251, upper rank 9,750.
- SM-14. **PASS versus FAIL multiplicity.** PASS is an intersection of two one-sided conditions at tail 1/100; the false-PASS probability per comparison is at most 1/100 and, over five comparisons, at most 0.05 (Bonferroni). FAIL is a union of two one-sided conditions; each uses tail 1/200 so that ten FAIL tests total at most 0.05. Using tail 1/100 for FAIL instead would bound the false-FAIL probability at 0.10 and is an owner decision (F-03). Neither verdict is issued when floors, guards or required statistics fail.
- SM-15. Point estimates are computed on the original date order (identity index sequence), not as bootstrap means.
- SM-16. The block-10 sensitivity uses its own `stream_id` and cannot change a verdict; a verdict that depends on the block length is reported as `BLOCK_SENSITIVE` beside the primary verdict.

## 5. Stream identity and hash binding (acyclic)

- SM-17. `calendar_hash = SHA-256` of the UTF-8 text of the ordered ISO dates, one per line, LF-terminated.
- SM-18. `stream_id = SHA-256` of the canonical JSON (sorted keys, compact separators, UTF-8) of `{"family":"IRACS-SEQDECISION-0.1","protocol_core_hash":...,"tier":"EXPLORATORY"|"CONFIRMATORY","comparison_id":...,"population_id":...,"calendar_hash":...,"block_length":...,"n_draws":...,"method_id":"IRACS-JDMB-1"}`.
- SM-19. **Acyclic hash hierarchy:**
  1. `protocol_core_hash`: SHA-256 over the framed canonical bytes of the **core documents**, in the exact order, path set, canonicalization, and length-prefix framing specified in protocol clause SD-HASH-1. It excludes every derived identity (stream identities, traceability matrix, receipts), the owner approval record and non-normative files (README, owner-decisions, revision record).
  2. Two independent branches derive from layer 1: (a) `registration_record`, containing explicit owner approval, identity, UTC timestamp, scope and `protocol_core_hash`; and (b) a generated stream registry, whose `stream_id` values use the core hash and registered calendar identity. Registration-record bytes are UTF-8 JSON serialized with lexicographically sorted keys, compact separators `(',', ':')`, `ensure_ascii=false`, no BOM, and exactly one final LF; `registration_hash` is SHA-256 over those exact bytes. The registration is committed before implementation, so it contains no implementation-derived hashes.
  3. `traceability_matrix_hash` is generated from the core documents and the implementation/tests, referencing layer 1. It is a later branch and does not feed back into the registration record.
  4. Later receipts bind `registration_hash`, `protocol_core_hash`, `stream_registry_hash`, `traceability_matrix_hash`, implementation commit and preflight evidence hash. The registration record may list already available stream or matrix hashes but is not mutated to add later identities.
  No core document contains a value derived from layers 2 to 4, and no branch feeds an earlier layer, so the graph is acyclic and registration can precede implementation.
- SM-20. The evaluator recomputes every `stream_id` from the core hash and stops on any mismatch with the receipt.
- SM-21. Exploratory and confirmatory identities differ by `tier` and `calendar_hash`; a confirmatory identity is never reused for exploration. An amendment changes the core documents, so a new `protocol_core_hash`, new streams, a new registration record and new owner approval are required (see [verification](verification-and-traceability.md) section 5).

## 6. Missing-data and unknown-outcome handling

- SM-22. Unsupported, missing or ineligible dates are never dropped from the full-calendar population. They enter as NO_TRADE (risk-based policies) or per protocol SD-POL-1 (P1).
- SM-23. UNKNOWN outcomes are not imputed; they enter the adverse and favourable treatments. A date with no available outcome artifact for an entered candidate is UNKNOWN.
- SM-24. Missing evolution history is not imputed: it makes P4 inadmissible for that clock only (protocol SD-EVO-6).

## 7. Reference resampler requirement

An independent reference resampler, written from this text by a separate process, must reproduce the accepted block starts, including the rejection-sampling attempts on adversarial synthetic values, and the index sequences of all draws, bit-for-bit, for registered synthetic calendars and block lengths before any historical run. Details in [verification](verification-and-traceability.md).
