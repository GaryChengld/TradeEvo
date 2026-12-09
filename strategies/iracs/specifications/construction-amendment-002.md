# Spread construction, amendment 002

**PROPOSED — NOT IMPLEMENTED**

2026-12-08. Version **IRACS-CONSTRUCTION-0.3**. Applies K7 (IRD060) to
[amendment 001](construction-amendment-001.md). Marks: **[O]** owner, **[P]** proposal.

## Boundary normalization

**[O]** Keep the original raw difference; record any normalization; normalize only numerical boundary errors; reject
anything outside the tolerance; never turn a genuine anomaly into a trade. This is separate from scenario clamping.

**[P]** With `d = shortPremium − longPremium` (kept as `rawNetCredit`) and width 10:

| Case | `normalizedCredit` | `boundaryNormalization` |
|---|---|---|
| `abs(d) ≤ 1e-12` | 0 | `TO_ZERO` (or `NONE` if d is exactly 0) |
| `abs(d − 10) ≤ 1e-12` | 10 | `TO_WIDTH` (or `NONE` if exactly 10) |
| `d < −1e-12` or `d > 10 + 1e-12` | null | `NONE`; INVALID `RAW_SPREAD_OUT_OF_RANGE` |
| otherwise | d | `NONE` |

**[O]** Entry is VALID only if `0 < normalizedCredit < 10`; a normalized 0 or 10 is INVALID. Scenario credits are
computed from `normalizedCredit`.

## Empty or invalid universe

**[P]** After enumeration (amendment 001), if no strike remains with both legs positive: **INVALID**,
`EMPTY_UNIVERSE`. A non-positive step or width is INVALID `BAD_REQUEST`; an unavailable spot is UNKNOWN `NO_SPOT`.

## State precedence (replaces the table in amendment 001)

| Order | State | Reason | Condition |
|---|---|---|---|
| 1 | INVALID | `BAD_REQUEST` | time outside [09:30, expiry), unknown direction, width not 10, step not positive |
| 2 | UNKNOWN | `NO_SPOT`, `NO_VIX`, `REJECTED_VIX`, `NO_SESSION_END` | a required input is unavailable |
| 3 | INVALID | `EMPTY_UNIVERSE` | nothing to search |
| 4 | PRICING_ERROR | `ALL_STRIKES_FAILED` | every strike failed |
| 5 | UNKNOWN | `INCOMPLETE_SEARCH` | some strikes failed |
| 6 | INFEASIBLE | `NOT_BRACKETED` | target not bracketed |
| 7 | PRICING_ERROR | `LONG_LEG_FAILED` | long leg of the selected strike failed |
| 8 | INVALID | `BAD_GEOMETRY`, `RAW_SPREAD_OUT_OF_RANGE` | order, width or distance wrong; short value ≤ 0; normalized credit not strictly inside (0, 10) |
| 9 | VALID | `OK` | otherwise |

Ineligible dates are not evaluated. A scenario that is INFEASIBLE never changes the geometry state. Geometry validity,
scenario feasibility, valuation support and outcome support are four separate fields.

## Schema change

Adds `normalizedCredit` and `boundaryNormalization` to the layer 3 record (IRACS-SCHEMA-0.2).
