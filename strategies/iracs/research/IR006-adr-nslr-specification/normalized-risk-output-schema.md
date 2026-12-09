# Normalized risk output schema

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Version `IRACS-NORMRISK-0.1`. One record per underlying prediction record and construction record of the same
`(tradingDate, decisionTime, direction)`. It holds **no** future outcome, admission or trade. Every field is known at T
(class: causal inputs, later-calibrated pricer). JSON Lines; storage rules of IR004.

Types: `dec` exact decimal string; `f64` binary64, shortest round-trip string; `int`; `str`; `enum`.

## Identity and versions

| Field | Type | Null | Depends on |
|---|---|---|---|
| tradingDate, decisionTime, direction | date, ts, enum | no | schedule |
| modelId, poolPolicy | enum | no | underlying record |
| estimatorVersion, riskRepresentationVersion, adrDefinitionVersion, normalizedSchemaVersion | str | no | specifications |
| constructionContractVersion, pricerRevision, pricingConfigHash | str | no | construction record |
| dataContractVersion, inputDigest | str | no | both parents; must be equal |
| underlyingPredictionIdentity | str, hex | no | SHA-256 of the canonical line of the underlying record |
| historicalReleaseIdentity | str, hex | no | underlying record |

## Current candidate

| Field | Type; unit | Null | Notes |
|---|---|---|---|
| currentSpx | dec; points | yes | equal in both parents |
| shortStrike, longStrike | dec; points | yes | from construction |
| initialStrikeDistance | dec; points | yes | exact, > 0 when VALID |
| constructionState, constructionReason | enum | yes | null state only on an ineligible date |
| rawNetCredit | f64; option points | yes | from construction |
| scenarioFeasibility | list of (scenarioId, state, adjusted credit) | no | does not affect risk fields |

## Support

| Field | Type | Null | Notes |
|---|---|---|---|
| underlyingEstimateStatus, underlyingEstimateReason | enum | status no | copied |
| normalizedEstimateStatus | enum | no | ESTIMATED, UNKNOWN, INELIGIBLE, ERROR |
| reasonCode | enum | yes | null only when ESTIMATED |
| comparableDateCount, selectedNeighborCount | int | count yes, selected no | copied |
| selectedNeighborIdentity | list of (date, clock, inputDigest), rank order | no | identical for PCS and CCS |
| matchingDiagnostics, historicalRangeFlags | object, list | yes | copied; not a confidence |

Reason order: `EARLY_CLOSE` (INELIGIBLE); `PARENT_MISMATCH` (ERROR); `UNDERLYING_NOT_ESTIMATED` (UNKNOWN);
`CONSTRUCTION_NOT_VALID` (UNKNOWN). Both parent states are always kept, so a second cause is not lost.

## Risk estimates

| Field | Type | Null | Notes |
|---|---|---|---|
| ADR_P50_H15, ADR_P80_H15, ADR_P90_H15 | f64; ratio | yes | |
| ADR_P50_H30, ADR_P80_H30, ADR_P90_H30 | f64; ratio | yes | |
| ADR_P50_H60, ADR_P80_H60, ADR_P90_H60 | f64; ratio | yes | |
| ADR_P50_H120, ADR_P80_H120, ADR_P90_H120 | f64; ratio | yes | |
| unsupportedQuantiles | list of str | no | empty for n ≥ 9 |
| riskLimitVector | four dec | no | 0.40, 0.50, 0.80, 1.00 |
| riskLimitVectorVersion | str | no | IRACS-RLV-0.1 |
| nslrPassingPathCount, nslrFailingPathCount, nslrSupportedPathCount | int | yes | J, n − J, n; exact test |
| nslrEmpiricalProbability | f64 | yes | J / n |
| passCountH15, passCountH30, passCountH60, passCountH120 | int | yes | marginal counts; exact test |

All are null unless `normalizedEstimateStatus` is ESTIMATED. Counts must agree exactly in Python and Java; ADR floats
are diagnostic and may be compared with tolerance.
