# Prediction output schema

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Version `IRACS-PREDICTION-0.1`. One record per
`(tradingDate, decisionTime, direction, modelId, poolPolicy, observation contract, version set)`. JSON Lines, rules of
the [IR004 storage design](../IR004-risk-label-architecture/research-data-architecture.md). No option price, spread or
admission field appears.

## Identity

| Field | Type | Null | Meaning |
|---|---|---|---|
| tradingDate, decisionTime | date, ts | no | evaluation clock |
| direction | enum | no | PCS (downside), CCS (upside) |
| modelId | enum | no | REF, R0, R1, R2 (REF-ALL if approved) |
| poolPolicy | enum | no | SHARED, OWN |
| modelDefinitionVersion, estimatorVersion, representationVersion | str | no | `IRACS-MODELS`, `-ESTIMATOR`, `-REPRESENTATION` |
| featureDefinitionVersion, riskLabelDefinitionVersion, dataContractVersion | str | no | the last also names a delayed contract |
| vixObservationTime | ts | no | T, or T−5 under the delay contract |
| inputDigest | hex | no | current causal inputs |
| historicalReleaseIdentity | hex | no | digest of the released session list with their layer 1 and layer 2 file hashes |
| predictionSchemaVersion | str | no | this layout |

## Status

| Field | Type | Null | Meaning |
|---|---|---|---|
| estimateStatus | enum | no | ESTIMATED, UNKNOWN, INELIGIBLE, ERROR |
| estimateReason | enum | yes | null only when ESTIMATED |

Reasons, first match wins:

| Order | Status | Reason |
|---|---|---|
| 1 | INELIGIBLE | `EARLY_CLOSE` |
| 2 | UNKNOWN | `SOURCE_MISSING` |
| 3 | UNKNOWN | `NO_ANCHOR` |
| 4 | UNKNOWN | `FEATURE_UNAVAILABLE` (list in `unavailableFeatures`) |
| 5 | UNKNOWN | `WARMUP` |
| 6 | UNKNOWN | `INSUFFICIENT_SUPPORTED_DATES` |
| 7 | UNKNOWN | `SCALE_DEGENERATE` |
| 8 | UNKNOWN | `INSUFFICIENT_COMPARABLE_DATES` |
| 9 | ERROR | `MONOTONICITY` or `INTEGRITY` |

## Support and similarity

| Field | Type | Null | Meaning |
|---|---|---|---|
| historySessionCount | int | no | sessions in H(D) |
| featureSupportedDateCount | int | yes | dates with a clock having the pool features |
| eligibleHistoricalDateCount | int | yes | of those, with complete labels |
| comparableDateCount | int | yes | of those, within τ |
| selectedNeighborCount | int | no | k when ESTIMATED, else 0 |
| datesExcludedForLabels | int | yes | feature-supported dates lost to label support |
| selectedHistoricalIdentities | list | no | date, clock, inputDigest, label version, total and market distance, rank |
| similarityDiagnostics | object | yes | nearest, median, farthest distance; mean per-feature gap; distinct weeks; same-clock count |
| supportDiagnostics | object | yes | out-of-range features; neighbours with incomplete opening or history |
| unavailableFeatures | list | no | empty when none |
| openingComplete, sessionHistoryComplete | bool | yes | of the current snapshot |
| dataQualityFlags | list | no | from layer 1 |

Counts are null when the algorithm stopped before computing them.

## Estimates

| Field | Type | Null | Meaning |
|---|---|---|---|
| currentAnchorSpot | decimal | yes | S_now |
| P50_H15_bp, P80_H15_bp, P90_H15_bp | f64 | yes | 15 minutes |
| P50_H30_bp, P80_H30_bp, P90_H30_bp | f64 | yes | 30 minutes |
| P50_H60_bp, P80_H60_bp, P90_H60_bp | f64 | yes | 60 minutes |
| P50_H120_bp, P80_H120_bp, P90_H120_bp | f64 | yes | 120 minutes |
| P50_H15_points, P80_H15_points, P90_H15_points | f64 | yes | current-anchor points |
| P50_H30_points, P80_H30_points, P90_H30_points | f64 | yes | |
| P50_H60_points, P80_H60_points, P90_H60_points | f64 | yes | |
| P50_H120_points, P80_H120_points, P90_H120_points | f64 | yes | |
| diagnosticUntil1545 | object | yes | P50/P80/P90 in bp and the number of complete neighbours |

All estimate fields are null unless `ESTIMATED`. A number is never published merely because it can be computed.

## Model artifact (for later Java use)

A versioned, immutable file set: model definition (features, groups, order), parameters, version identifiers, and the
history it may use: per released session and clock the representation values, `S`, the joint MAE decimals, support
flags and `inputDigest`; with a manifest whose hash is `historicalReleaseIdentity`. Scales are recomputed by the reader
and checked against stored expected values.
