# Risk estimator amendment 002 — IR006 owner review

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.** Issued 2026-12-08 following owner review of commit `0ac066512df6eddf02344dd4a9b0478bb676e82c`. IR006 is ACCEPTED / CLOSED. The [submitted evidence](../research/IR006-adr-nslr-specification/README.md) and [previous estimator amendment](risk-estimator-amendment-001.md) retain their original text. The synthetic mathematical checks were within scope. Acceptance settles the design only. Threshold calibration, historical support, prediction utility, executable admissions and profitability remain unestablished.

| Item | Disposition and controlling rule |
|---|---|
| T1 | Accepted. For each mapped path compare `mae_i,h * S_now <= a_h * ISD_now * S_i`. For realization compare `mae_j,h <= a_h * ISD_j`. Both inclusive. Use the exact contract below. |
| T2 | Accepted. Use integer counts for fixed n. For an inclusive fraction u/v use `J*v >= n*u`, or integer `ceil(n*u/v)`, with n>0 and 0≤u≤v, v>0. Preserve J and n. No count or fraction approved for admission. |
| T3 | Accepted. Preserve m15, m30, m60, m120, J, n, the exact risk-limit vector and its version, and the ordered joint path identities. Enforce `0 <= J <= min(m15,m30,m60,m120) <= max(m15,m30,m60,m120) <= n`. J counts simultaneous passes on each single selected path. |
| T4 | Accepted with clarification. Calibrate on complete outcomes only, on common complete rows for paired comparisons. Report complete, partial proven failures, unknown, outcome-support coverage, and success and Brier bounds on the applicable population as specified below. |
| T5 | Accepted. Compare REF and REF-ALL with the same evaluation candidate and ISD, risk-limit vector, observation contract and common evaluation population. Pair probability scores within dates before averaging dates equally. Preserve each reference's actual historical n. |
| T6 | Accepted. Estimate as J/n, with no smoothing, pseudocounts, confidence-bound gate or artificial precision. A later adjustment requires separate approval. |
| T7 | Deferred to IR011. Keep A quantile, B joint NSLR (preferred candidate), C genuinely non-redundant hybrid. At n=30 A implies J≥19, and J≥28 implies all four proposed marginal requirements. J*=19 is also redundant given A. No final gate, threshold or admission rates. |
| T8 | Deferred to IR011. Independent PCS and CCS estimates. Absolute acceptability and relative preference are separate. No direction tie-break approved. |
| T9 | Deferred to IR011. Primary horizons 15/30/60/120 minutes. Through 15:45 is diagnostic. NSLR does not cover the full possible hold. No longer horizon gate. |
| T10 | Deferred to IR011/IR012. Preserve credit feasibility by scenario and structural pricing flags. No new minimum credit. |
| T11 | Deferred until before IR012. Keep provisional bracketed-nearest construction and the 1.10 short-leg target. |
| T12 | Accepted in principle. End-to-end sensitivity uses the same delayed VIX observation contract for estimation and construction, with unchanged SPX anchor and underlying future labels. Underlying-only runs need no construction. An unchanged-geometry variant asks a separate question. IR009 finalizes the protocol. No delay run authorized. |
| T13 | Provisional pending IR009-S01. Preferred pool 60, selected neighbours 30, comparable dates 30, distance limit 1.0. No parameter change or optimization. |

## Exact arithmetic

Take finite canonical exact-decimal operands under the IR004/IR006 field contracts, preserving every source digit. Interpret a decimal as the signed arbitrary-precision integer coefficient and base-10 scale, with value coefficient × 10^(-scale). Use the original sign and domain rules (positive SPX and ISD, nonnegative excursions and limits). No fixed significant-digit working precision, quantization or binary64 conversion is permitted. Python parses Decimal exactly and extracts its coefficient/scale without context-dependent arithmetic, or parses that representation directly. Multiply integer coefficients, add scales and align to the larger scale by integer powers of ten before comparison. Java uses exact BigDecimal parsing and multiplication without MathContext, then compareTo, or the equivalent integer algorithm. Numeric equality includes trailing-zero variants. Invalid operands, invalid scales or resource-limit failures are explicit errors. A shared input envelope for length and scale must be versioned before implementation and reject consistently, never truncate or round. Displayed ADR and probability are diagnostics.

## Incomplete evaluation

For each date report counts and denominator for complete successes/failures, partial proven failures and remaining unknowns. With S complete successes and U unknown outcomes over N applicable evaluation rows, the within-date success bounds are S/N and (S+U)/N. Known partial failures contribute zero in both. For each row with a supported prediction p, use the exact Brier contribution (p−y)² for complete and proven failure outcomes. Unknowns contribute the minimum and maximum of p² and (1−p)² to the bound endpoints. Average rows within each date then weight dates equally, separately for complete-only scores and applicable-population bounds. For reference comparisons use common keyed predictions and the same outcome state. Bound paired score differences by evaluating both scorers against the same possible y on each unknown row. Preserve the missing-prediction mask, distinct date support, per-date coverage, and denominator for every estimand. Unsupported averages stay unknown. Do not treat overlapping decision clocks as independent or admit partial failures into complete-only scoring.

## IR005 dispositions and errata

Retire the redundant 40-session warm-up reason under the current pool requirement. Census configurations A and C require at least 40 comparable dates. REF-ALL applies the applicable minimum pool, currently 60, and retains all eligible paths. Support parameters remain provisional. The n=30 P90 uses the 28th order statistic, leaving two higher ranks. Read “P30” in the gate discussion as the H30 P80 condition where applicable. The task list records the actual deliverables. The original tables remain as submitted.

Underlying prediction, ADR scaling of that prediction, joint-probability calibration and trading economics answer different questions. Underlying and ADR coverage do not supply independent confirmations.
