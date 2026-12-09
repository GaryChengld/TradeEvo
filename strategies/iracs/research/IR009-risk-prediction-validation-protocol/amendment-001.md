# IR009 protocol amendment 001

IRACS-VALIDATION-0.2. Owner review of eeef8d7, before historical outcomes.
The original specification, acceptance criteria and checklist remain evidence.

| Decision | Disposition |
|---|---|
| D1 | Accept a 2% minimum point estimate. PASS requires a positive one-sided lower confidence bound. It does not require the lower bound to exceed 2%. |
| D2, D4 | Apply at least six common COMPLETE clocks per date and at least 60 eligible dates overall with at least 20 in each late period. Verify both on outcome-free support. Retain any-clock counts as a sensitivity. Insufficient support is comparison-level INCONCLUSIVE, never a global execution STOP. |
| D3 | Bonferroni family C1–C3, date moving blocks of five; block ten sensitivity. C4 and other diagnostics are descriptive with unadjusted intervals. |
| D5 | Accept the separate value-free DELAY5 census, IR009-S02-001. |
| D6 | B / 1.25, B / 0.75 and DELAY5 are essential. A / 1.25 remains deferred. B / 1.00 PRIMARY with SHARED is the primary configuration. OWN is diagnostic. Preserve all five models. |
| D7 | Preserve P90 aggregate guard. An UNDERSTATED challenger or coverage more than 0.03 below the reference blocks PASS. SUSPECTED is an unresolved warning. Report separate PCS/CCS × 15/30/60/120 P90 cells with exceedance counts and magnitude. Aggregate PASS cannot certify any individual horizon. |
| D8 | Package B authorized on invented data only, in parallel with support preflight. IR010, Package C and historical risk-value processing require separate approval. |

## Deterministic resampling

Order eligible dates by ascending exchange session identity. Date omissions
and calendar gaps create no weights, synthetic dates or padding. Adjacency
is by eligible-date index. Use all overlapping noncircular moving blocks of
length 5 (10 for the prespecified sensitivity). Draw blocks independently
with replacement until at least n indexes have been generated, and truncate
only the final block to retain exactly n. Use 10,000 draws per comparison.

For each analysis the ASCII prefix is
`IRACS-VALIDATION-0.2|IRACS-IR009-20261209|identity|n|block|`.
The main identity is `comparison/profile/limit/minimum`, where limit is the
canonical availability token (for example 1.0), and minimum is 6 or 1.
Calibration uses that identity with model, level and cell suffixes. Distinct
conditions can share indexes when the identities and eligible date counts
coincide. Append an unsigned eight-byte big-endian counter starting at zero
and interpret each SHA-256 as an unsigned big-endian integer. For m available
starts, reject values at or above `2^256 - (2^256 mod m)`; otherwise use
`value mod m`. Advance the counter on every attempt. Within each draw,
recompute each of the 16 reference scales using sampled date multiplicities,
preserving equal-date and equal-cell weighting. Binary64 summation groups
complete blocks and the final retained prefix in draw order. A zero reference
scale in the observed sample yields INCONCLUSIVE. Any degenerate draw is
counted and makes that resampled interval unavailable. No draw is replaced
or silently removed to construct an interval.

Sort estimates ascending. At probability p use the zero-based index
`floor(p*(N-1))` for a lower bound and `ceil(p*(N-1))` for an upper
bound. C1–C3 use one-sided p = 1/60 and 59/60. Descriptive intervals use
1/40 and 39/40. Missing required bounds cannot satisfy PASS.

## Coverage and interpretation

Authoritative inclusive or strict coverage compares exact cross-products
`observedMAE * rankedAnchor` and `rankedMAE * observedAnchor`. Record
disagreements with the binary64 comparison. Report strict equality
separately through inclusive and strict coverage. At a zero predicted
quantile the relative exceedance is unavailable. Absolute exceedance and
its count remain reportable. A PARTIAL path can establish failure only
when its observed lower bound already exceeds the estimate.

An essential sensitivity with an otherwise valid point estimate adds
CONFIGURATION-SENSITIVE when the sign or crossing of the 2% threshold
differs, including a zero effect. Agreement on these two checks gives
CONFIGURATION-ROBUST for the available condition only. Failed support
is INSUFFICIENT_SUPPORT. Unavailable or degenerate estimates without a
support failure are UNAVAILABLE. An unavailable condition cannot support
a general robustness claim. Sensitivities cannot reverse a primary verdict.

C2 and C3 compare complete models with changed group weights. Retain REF
as the operating baseline absent separate evidence supporting replacement.
A positive C3 relative to R1 alone cannot establish R2 over REF.

The [value-free review](support-review.md) records whether the conditional
support rules can be satisfied. Preserve all unsupported cells. Use
[proposed IR010 scope](package-b-review.md) for owner review. No execution
of IR010 is authorized by this amendment.
