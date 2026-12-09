# Layer 1: causal market features

**PROPOSED — NOT IMPLEMENTED**

One record per `(tradingDate, decisionTime, dataContractVersion, featureDefinitionVersion)`: 24 per regular session,
including rows where everything is UNKNOWN. Definitions: [IR002 dictionary](../IR002-feature-inventory/proposed-feature-dictionary.md)
as amended by [001](../../specifications/feature-definitions-amendment-001.md) and
[002](../../specifications/feature-definitions-amendment-002.md). The R0/R1/R2 lists are candidates, **not frozen**.

Classes: **ID** identity; **CAL** known from the calendar in advance; **CAUSAL** uses data up to T only;
**CAUSAL-XP** inputs up to T, but a model calibrated later; **FUTURE** uses data after T; **FUTURE-XP** both.
Types: `dec` exact decimal string; `f64` binary64 as shortest round-trip string; `int`, `bool`, `str`, `enum`, `ts`
(ISO 8601 with offset). Null is always explicit and always has a status or reason field beside it.

## A. Identity

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `tradingDate` | exchange session date | str; date | no | in the authorized calendar | calendar | before open | never missing | ID; IRACS-FEATURES-0.3 |
| `decisionTime` | decision instant T | ts; America/New_York | no | 10:00 to 11:55, 5-minute steps | schedule | before open | never missing; all 24 rows exist | ID; IRACS-FEATURES-0.3 |
| `dataContractVersion` | observation validity rules in force | str; none | no | IRACS-DATA-0.x | specification | before run | never missing | ID; IRACS-FEATURES-0.3 |
| `featureDefinitionVersion` | feature definitions in force | str; none | no | IRACS-FEATURES-0.x | specification | before run | never missing | ID; IRACS-FEATURES-0.3 |
| `schemaVersion` | record layout | str; none | no | IRACS-SCHEMA-0.x | specification | before run | never missing | ID; IRACS-FEATURES-0.3 |
| `exchangeTimezone` | zone of all clocks | str; none | no | America/New_York | constant | before run | never missing | ID; IRACS-FEATURES-0.3 |
| `sourceFileSha256` | digest of the raw day file; provenance only, never a model input | str; hex | yes | 64 hex chars | research loader | after session (file is whole-day) | null in live production | ID; IRACS-FEATURES-0.3 |
| `inputDigest` | digest of the canonical observations used up to T | str; hex | no | 64 hex chars | builder | T | never missing | ID; IRACS-FEATURES-0.3 |

## B. Market observations

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `spot` | close of the bar completing at T | dec; SPX points | yes | > 0 | candles_5m | T | null when bar T missing, invalid, conflicting or out of order; spotStatus says which | CAUSAL; IRACS-FEATURES-0.3 |
| `spotStatus` | state of bar T | enum; none | no | AVAILABLE, BAR_MISSING, BAR_INVALID, DUPLICATE_CONFLICT, OUT_OF_ORDER | validator | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `lastBarTime` | completion time of the latest valid bar at or before T | ts | yes | 09:35 to T | candles_5m | T | null when no valid bar | CAUSAL; IRACS-FEATURES-0.3 |
| `observationAgeMinutes` | T minus lastBarTime | int; minutes | yes | >= 0 | derived | T | null when lastBarTime null; diagnostic | CAUSAL; IRACS-FEATURES-0.3 |
| `vixValue` | accepted VIX of the row labelled exactly T | dec; vol points | yes | 5 to 100 | other_indexes_history | T | null unless vixStatus AVAILABLE; never filled or zeroed | CAUSAL; IRACS-FEATURES-0.3 |
| `vixStatus` | state of that row | enum; none | no | AVAILABLE, ROW_MISSING, VALUE_MISSING, OUT_OF_RANGE, STEP_REJECTED, DUPLICATE_CONFLICT, OUT_OF_ORDER | validator | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `vixRawValue` | value as exported, even if rejected | dec; vol points | yes | any finite | other_indexes_history | T | null when absent; diagnostic only | CAUSAL; IRACS-FEATURES-0.3 |
| `vixTime` | label of the row used | ts | yes | equals T | other_indexes_history | T | null when no row T | CAUSAL; IRACS-FEATURES-0.3 |
| `vixLastValid` | latest accepted regular-session VIX before or at T | dec; vol points | yes | 5 to 100 | validator | T | diagnostic; never substitutes vixValue | CAUSAL; IRACS-FEATURES-0.3 |
| `vixLastValidTime` | its label | ts | yes | 09:30 to T | validator | T | null with vixLastValid | CAUSAL; IRACS-FEATURES-0.3 |

## C. R0 candidates

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `timeOfDay` | minutes from 09:30 to T | int; minutes | no | 30 to 145 | clock | before open | never missing | CAL; IRACS-FEATURES-0.3 |
| `vixLevel` | same value as vixValue | dec; vol points | yes | 5 to 100 | vixValue | T | UNKNOWN unless vixStatus AVAILABLE | CAUSAL; IRACS-FEATURES-0.3 |
| `vixLevelStatus` | availability of vixLevel | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `range15m` | max high minus min low, bars completing T-10, T-5, T | dec; SPX points | yes | >= 0 | 3 bars | T | UNKNOWN when any of the 3 bars unusable | CAUSAL; IRACS-FEATURES-0.3 |
| `range15mStatus` | availability of range15m | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `range30m` | same over bars completing T-25 to T | dec; SPX points | yes | >= 0 | 6 bars | T | UNKNOWN when any of the 6 bars unusable | CAUSAL; IRACS-FEATURES-0.3 |
| `range30mStatus` | availability of range30m | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |

## D. R1 additions

R1 = R0 plus these.

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `sessionLocationObserved` | (spot - Lo) / (Hi - Lo), Hi and Lo over valid bars completing up to T | f64; ratio | yes | 0 to 1 | bar T and observed extremes | T | UNKNOWN when bar T unusable, or Hi equals Lo (ZERO_SESSION_RANGE) | CAUSAL; IRACS-FEATURES-0.3 |
| `sessionLocationObservedStatus` | availability of sessionLocationObserved | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `displacement15m` | C(T) - C(T-15) | dec; SPX points | yes | finite | bars T and T-15 | T | UNKNOWN when either endpoint unusable | CAUSAL; IRACS-FEATURES-0.3 |
| `displacement15mStatus` | availability of displacement15m | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `displacement30m` | C(T) - C(T-30) | dec; SPX points | yes | finite | bars T and T-30 | T | UNKNOWN when either endpoint unusable | CAUSAL; IRACS-FEATURES-0.3 |
| `displacement30mStatus` | availability of displacement30m | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |

## E. R2 additions

R2 = R1 plus these. `displacement30m` equals the sum of the three segments (a question for IR005).

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `segment1` | C(T-20) - C(T-30) | dec; SPX points | yes | finite | bars T-30, T-20, T-10, T | T | UNKNOWN when any of the 4 endpoints unusable (all three segments together) | CAUSAL; IRACS-FEATURES-0.3 |
| `segment1Status` | availability of segment1 | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `segment2` | C(T-10) - C(T-20) | dec; SPX points | yes | finite | bars T-30, T-20, T-10, T | T | UNKNOWN when any of the 4 endpoints unusable (all three segments together) | CAUSAL; IRACS-FEATURES-0.3 |
| `segment2Status` | availability of segment2 | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `segment3` | C(T) - C(T-10) | dec; SPX points | yes | finite | bars T-30, T-20, T-10, T | T | UNKNOWN when any of the 4 endpoints unusable (all three segments together) | CAUSAL; IRACS-FEATURES-0.3 |
| `segment3Status` | availability of segment3 | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `rangeEvolution` | range15m(T) / range15m(T-15) | f64; ratio | yes | >= 0 | 6 bars completing T-25 to T | T | UNKNOWN when a bar unusable, or denominator 0 (ZERO_DENOMINATOR) | CAUSAL; IRACS-FEATURES-0.3 |
| `rangeEvolutionStatus` | availability of rangeEvolution | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `minutesSinceHigh` | T minus completion of the latest valid bar equal to the observed high | int; minutes | yes | >= 0 | bar T and earlier valid bars | T | UNKNOWN when bar T unusable | CAUSAL; IRACS-FEATURES-0.3 |
| `minutesSinceHighStatus` | availability of minutesSinceHigh | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `minutesSinceLow` | mirror for the low | int; minutes | yes | >= 0 | bar T and earlier valid bars | T | UNKNOWN when bar T unusable | CAUSAL; IRACS-FEATURES-0.3 |
| `minutesSinceLowStatus` | availability of minutesSinceLow | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `highExtension15m` | observedHigh(T) - observedHigh(T-15) | dec; SPX points | yes | >= 0 | a valid bar at or before T-15, and bars T-10, T-5, T | T | UNKNOWN when no earlier bar or a window bar unusable | CAUSAL; IRACS-FEATURES-0.3 |
| `highExtension15mStatus` | availability of highExtension15m | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `lowExtension15m` | observedLow(T-15) - observedLow(T) | dec; SPX points | yes | >= 0 | as highExtension15m | T | UNKNOWN when no earlier bar or a window bar unusable | CAUSAL; IRACS-FEATURES-0.3 |
| `lowExtension15mStatus` | availability of lowExtension15m | enum; none | no | AVAILABLE or a reason code | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |

## F. Diagnostics

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `openingComplete` | the 09:30-labelled bar is usable | bool; none | no | true or false | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `missingSlots` | completion slots 09:35 to T without a usable bar | list of ts | no | possibly empty | builder | T | empty list when none | CAUSAL; IRACS-FEATURES-0.3 |
| `observedHigh` | max high of valid bars up to T | dec; SPX points | yes | > 0 | candles_5m | T | null when no valid bar | CAUSAL; IRACS-FEATURES-0.3 |
| `observedLow` | min low of valid bars up to T | dec; SPX points | yes | > 0 | candles_5m | T | null when no valid bar | CAUSAL; IRACS-FEATURES-0.3 |
| `intermediateMissing15m` | unusable bars strictly between the endpoints of displacement15m | int; bars | no | 0 to 2 | builder | T | recorded even when the feature is UNKNOWN | CAUSAL; IRACS-FEATURES-0.3 |
| `intermediateMissing30m` | same for displacement30m | int; bars | no | 0 to 5 | builder | T | as above | CAUSAL; IRACS-FEATURES-0.3 |
| `intermediateMissingSegments` | unusable bars at T-25, T-15, T-5 | int; bars | no | 0 to 3 | builder | T | as above | CAUSAL; IRACS-FEATURES-0.3 |
| `dataQualityFlags` | events affecting this row: duplicates, disorder, invalid rows, premarket anomalies | list of enum | no | possibly empty | validator | T | empty list when none | CAUSAL; IRACS-FEATURES-0.3 |

## G. Support

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `r0Ready` | all R0 candidates AVAILABLE | bool; none | no | true or false | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `r1Ready` | all R1 candidates AVAILABLE | bool; none | no | true or false | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `r2Ready` | all R2 candidates AVAILABLE | bool; none | no | true or false | builder | T | never missing | CAUSAL; IRACS-FEATURES-0.3 |
| `unsupportedReasons` | union of reason codes that blocked any model | list of str | no | possibly empty | builder | T | empty list when none | CAUSAL; IRACS-FEATURES-0.3 |
| `sessionEligibility` | whether the date may trade | enum; none | no | ELIGIBLE, INELIGIBLE_EARLY_CLOSE | exchange calendar | before open | never missing; does not remove the row | CAL; IRACS-FEATURES-0.3 |

Deferred features (range60m, VWAP distance, ADD, TICK, gamma and others) get no field until a later task adopts them.
`acceleration15m` is an optional diagnostic, derivable from the closes at T, T-15, T-30.

Each model is ready on its own flag. There is no common warm-up.
