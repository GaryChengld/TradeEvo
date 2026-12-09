# Spread construction, amendment 001

**PROPOSED — NOT IMPLEMENTED**

2026-12-08. Applies the owner's P1–P4 and P8–P10 (IRD039–IRD048, IRD052) to the
[IR003 construction contract](../research/IR003-pricing-construction/proposed-construction-contract.md). Where they
differ, this page is current. Contract version identifier proposed: `IRACS-CONSTRUCTION-0.2`.

Marks: **[O]** owner decision, **[P]** proposal to complete it.

## Inputs and time

- **[O]** Pricing time T; spot is the SPX close of the bar completing at T; observations follow the historical
  availability contract (D1). No T+10 s.
- **[O]** VIX of row T; missing or rejected stays missing.
- **[O]** The existing Java classes and committed configuration price both research and production. No Python port.
- **[O]** The pricer calibration is later than many research dates; disclose it.
- **[O]** Early-close session: no trade, date kept, reason recorded, never priced with a 16:00 expiry.

## Strike universe

**[O]** Multiples of 5, strictly out of the money, existing bounded universe, long leg 10 further out. The outer
bound is an engineering search limit, not a trading rule. Listed availability is an unverified assumption.

**[P]** Exact enumeration, as in the existing `StrikeSelector.universe`, with `S` taken as the exact decimal form of
the spot:

| | PCS (puts) | CCS (calls) |
|---|---|---|
| first strike | `(ceil(S/5) − 1) × 5` | `(floor(S/5) + 1) × 5` |
| anchor | `floor((S − 30)/5) × 5` | `ceil((S + 30)/5) × 5` |
| last strike, inclusive | anchor − 500 | anchor + 500 |
| order | descending from the first | ascending from the first |
| excluded, not a failure | `K ≤ 0` or `K − 10 ≤ 0` | `K ≤ 0` |

## Selection

- **[O]** Target 1.10 on the unadjusted short option value. Valid values must bracket it; choose the smallest
  absolute deviation; ties go farther out of the money; no monotonicity assumption; incomplete pricing never gives a
  valid result. No numeric tolerance. A maximum deviation is open before IR012.
- **[P]** Value every strike. "Bracketed" means at least one value ≥ 1.10 and at least one ≤ 1.10. Ties are within
  1e-12 of the smallest deviation.
- **[P]** "Relevant candidate prices": the selected strike, its two grid neighbours, and the closest strike on each
  side of the target. "Grid premium spacing": `value(nearer neighbour) − value(selected)` and
  `value(selected) − value(farther neighbour)`.

## State precedence

**[P]** The first matching row wins. `sessionEligibility` is a separate field: on an early-close date it is
`INELIGIBLE_EARLY_CLOSE` and no state is evaluated (state null).

| Order | State | Reason code | Condition |
|---|---|---|---|
| 1 | INVALID | `BAD_REQUEST` | pricing time outside [09:30, expiry), unknown direction, width not 10 |
| 2 | UNKNOWN | `NO_SPOT`, `NO_VIX`, `REJECTED_VIX`, `NO_SESSION_END` | a required input is unavailable |
| 3 | PRICING_ERROR | `ALL_STRIKES_FAILED` | every strike threw or returned a non-finite or negative value |
| 4 | UNKNOWN | `INCOMPLETE_SEARCH` | some strikes failed; a provisional strike may be recorded, never used |
| 5 | INFEASIBLE | `NOT_BRACKETED` | all values fine, target not bracketed |
| 6 | PRICING_ERROR | `LONG_LEG_FAILED` | the long leg of the selected strike failed |
| 7 | INVALID | `BAD_GEOMETRY`, `RAW_SPREAD_OUT_OF_RANGE` | order, width or ISD wrong; short value ≤ 0; unclamped difference ≤ 0 or ≥ 10 |
| 8 | VALID | `OK` | otherwise |

Changed from IR003: a non-positive **scenario** credit no longer affects the geometry state.

## Spread values

**[O]** Keep both leg values, the unclamped difference, the clamped value the existing spread pricer would give, a
clamp flag and the state. The pricer is not modified; an out-of-range raw difference is never turned into a trade.

**[P]** Boundary tolerance 1e-12: a difference within it of 0 or 10 is treated as equal to the bound.

## Scenario feasibility

**[O]** Recorded separately per scenario; a valid geometry stays valid.

**[P]** `scenarioState`: `FEASIBLE` when `0 < raw × entryFactor − slippage < 10`;
`INFEASIBLE` with `NONPOSITIVE_CREDIT` or `CREDIT_AT_OR_ABOVE_WIDTH`; `NOT_APPLICABLE` when geometry is not VALID.
Both the unclamped and the clamped scenario credit are kept.
