# Layer 2: directional underlying risk labels

**PROPOSED — NOT IMPLEMENTED**

Independent of option pricing. One record per
`(tradingDate, decisionTime, direction, riskLabelDefinitionVersion, sourceDataIdentity)`: the **path identity**, where
`sourceDataIdentity` is `sourceFileSha256` with `dataContractVersion`. All
horizons of one path live in that one record, so their joint behaviour is kept. PCS and CCS records of one clock share
the anchor.

## Definitions

- `S_T` = close of the bar completing at T (the anchor). Its own high and low are earlier than T and are excluded.
- Future bars are those completing T+5, T+10, …, T+h, each exact. No substitute, no shorter horizon.
- `PCS mae_h = max(0, S_T − min future low)`; `CCS mae_h = max(0, max future high − S_T)`.
- Horizons: 15, 30, 60, 120 minutes, and the diagnostic UNTIL_1545 (bars T+5 … 15:45:
  `(15:45 − T)/5` bars, 69 at 10:00 down to 46 at 11:55).
- Intrabar order is unknown. Times are bar completion times.

## Status

| Case | labelStatus | mae | observedMae |
|---|---|---|---|
| anchor unusable | UNKNOWN | null | null |
| no usable future bar | UNKNOWN | null | null |
| some required bars unusable | PARTIAL | null | lower bound |
| every required bar usable | COMPLETE | value | same value |
| horizon ends after the session close (early close) | NOT_APPLICABLE | null | null |

A PARTIAL value is **never** used as an exact quantile outcome. It does answer one question: if
`observedMae > x`, then "mae exceeds x" is TRUE; otherwise UNKNOWN. How an estimator treats these censored rows is an
IR005 question, because dropping them can bias a risk estimate downward.

## Consistency checks (a violation is an error, never repaired)

For one path: `0 ≤ mae15 ≤ mae30 ≤ mae60 ≤ mae120 ≤ mae(UNTIL_1545)` over COMPLETE horizons; a COMPLETE horizon implies
every shorter one is COMPLETE; `observedMae` never decreases with the horizon.

## Four different quantities

| Quantity | Definition | Stored |
|---|---|---|
| Maximum adverse excursion | worst adverse point from S_T within the horizon | yes |
| Terminal signed displacement | where the close at the horizon end sits relative to S_T | optional |
| Incremental adverse excursion | increase of the S_T-anchored peak between two horizons | optional |
| Re-anchored interval excursion | excursion measured from the close at the start of a later interval | no; derivable, not a substitute for the above |

No five-minute label. Historical labels are realized outcomes; quantiles and probabilities are estimates and belong to
IR005 and IR006.

Classes: **ID** identity; **CAL** known from the calendar in advance; **CAUSAL** uses data up to T only;
**CAUSAL-XP** inputs up to T, but a model calibrated later; **FUTURE** uses data after T; **FUTURE-XP** both.
Types: `dec` exact decimal string; `f64` binary64 as shortest round-trip string; `int`, `bool`, `str`, `enum`, `ts`
(ISO 8601 with offset). Null is always explicit and always has a status or reason field beside it.

## Record fields

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `tradingDate` | exchange session date | str; date | no | in the authorized calendar | calendar | before open | never missing | ID; IRACS-RISK-LABEL-0.1 |
| `decisionTime` | decision instant T | ts; America/New_York | no | 10:00 to 11:55, 5-minute steps | schedule | before open | never missing; all 24 rows exist | ID; IRACS-RISK-LABEL-0.1 |
| `direction` | adverse side | enum; none | no | PCS, CCS | schedule | before open | both rows always exist | ID; IRACS-RISK-LABEL-0.1 |
| `riskLabelDefinitionVersion` | label definition | str; none | no | IRACS-RISK-LABEL-0.x | specification | before run | never missing | ID; IRACS-RISK-LABEL-0.1 |
| `dataContractVersion` | observation validity rules | str; none | no | IRACS-DATA-0.x | specification | before run | never missing | ID; IRACS-RISK-LABEL-0.1 |
| `sourceFileSha256` | raw day file digest | str; hex | no | 64 hex chars | label builder | after session | never missing in research | ID; IRACS-RISK-LABEL-0.1 |
| `anchorSpot` | S_T, close of the bar completing at T | dec; SPX points | yes | > 0 | candles_5m | T | null when anchor unusable; then every horizon is UNKNOWN | CAUSAL; IRACS-RISK-LABEL-0.1 |
| `anchorStatus` | state of the anchor bar | enum; none | no | as spotStatus | validator | T | never missing | CAUSAL; IRACS-RISK-LABEL-0.1 |

## Per-horizon fields (`horizons[]`, in the fixed order)

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `horizonId` | horizon | enum; none | no | H15, H30, H60, H120, UNTIL_1545 | specification | before run | all five always present | ID; IRACS-RISK-LABEL-0.1 |
| `horizonEnd` | last bar completion required | ts | yes | after T, at most 15:45 | schedule | before open | null when NOT_APPLICABLE | CAL; IRACS-RISK-LABEL-0.1 |
| `labelStatus` | support of this horizon | enum; none | no | COMPLETE, PARTIAL, UNKNOWN, NOT_APPLICABLE | label builder | horizonEnd | never missing | FUTURE; IRACS-RISK-LABEL-0.1 |
| `expectedBarCount` | future bars required | int; bars | no | 3, 6, 12, 24; 46 to 69 for UNTIL_1545 | schedule | before open | 0 when NOT_APPLICABLE | CAL; IRACS-RISK-LABEL-0.1 |
| `validBarCount` | usable future bars found | int; bars | no | 0 to expected | label builder | horizonEnd | never missing | FUTURE; IRACS-RISK-LABEL-0.1 |
| `missingSlots` | required completion slots without a usable bar | list of ts | no | possibly empty | label builder | horizonEnd | empty when COMPLETE | FUTURE; IRACS-RISK-LABEL-0.1 |
| `mae` | exact maximum adverse excursion | dec; SPX points | yes | >= 0 | future highs or lows | horizonEnd | non-null only when COMPLETE | FUTURE; IRACS-RISK-LABEL-0.1 |
| `observedMae` | maximum adverse excursion over the usable bars; a lower bound | dec; SPX points | yes | >= 0 | future highs or lows | horizonEnd | null when anchor unusable or validBarCount 0; equals mae when COMPLETE | FUTURE; IRACS-RISK-LABEL-0.1 |
| `timeToMaeMinutes` | minutes from T to completion of the first bar reaching mae | int; minutes | yes | 5 to horizon length | future bars | horizonEnd | optional diagnostic; null unless COMPLETE and mae > 0 | FUTURE; IRACS-RISK-LABEL-0.1 |
| `terminalAdverseDisplacement` | PCS: S_T - C(end); CCS: C(end) - S_T | dec; SPX points | yes | finite, may be negative | bar at horizonEnd | horizonEnd | optional diagnostic; null when anchor or end bar unusable | FUTURE; IRACS-RISK-LABEL-0.1 |

## Path-level diagnostics

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `incrementalPeak15to30` | mae(H30) - mae(H15) | dec; SPX points | yes | >= 0 | horizon rows | T+30 | optional; null unless both COMPLETE | FUTURE; IRACS-RISK-LABEL-0.1 |
| `incrementalPeak30to60` | mae(H60) - mae(H30) | dec; SPX points | yes | >= 0 | horizon rows | T+60 | optional; null unless both COMPLETE | FUTURE; IRACS-RISK-LABEL-0.1 |
| `incrementalPeak60to120` | mae(H120) - mae(H60) | dec; SPX points | yes | >= 0 | horizon rows | T+120 | optional; null unless both COMPLETE | FUTURE; IRACS-RISK-LABEL-0.1 |
| `jointPrimaryComplete` | H15, H30, H60 and H120 all COMPLETE | bool; none | no | true or false | label builder | T+120 | never missing | FUTURE; IRACS-RISK-LABEL-0.1 |
