# Layer 4: derived normalized risk labels

**PROPOSED — NOT IMPLEMENTED**

`ADR_h = realized mae_h / entryIsd`, for H15, H30, H60, H120 and UNTIL_1545, using **that candidate's own** distance at
entry: `PCS: spot − short put`, `CCS: short call − spot`. One record per `(tradingDate, decisionTime, direction)` per
version combination; all horizons together.

Requires a COMPLETE label, a VALID construction, a positive distance and matching identities
([join contract](data-join-and-leakage-contract.md)). When ADR is unsupported, the layer 2 label is **not** removed.
No profitable outcome is required.

ADR may exceed 1 (SPX moved past the short strike). It is not an option loss percentage, a stop probability, a delta or
a win probability. The remaining strike distance never replaces the initial one.

## Two normalizations that are not the same (record for IR006)

| | A. Own-candidate ratio (this layer) | B. Mapping onto the current candidate (not stored) |
|---|---|---|
| Quantity | `mae_i / ISD_i` for historical clock i | `mae_i / ISD_now`, or P(mae_i > x · ISD_now) |
| Uses historical pricing | yes, ISD_i comes from the model at i | no, only layer 2 history |
| Volatility regime | partly absorbed, through ISD_i | not absorbed; needs conditioning on VIX or range |
| Pricer hindsight | in every historical denominator | only in today's candidate |
| History lost when construction fails | yes | no |

Neither is chosen here. Layers 2 and 3 support both.

Classes: **ID** identity; **CAL** known from the calendar in advance; **CAUSAL** uses data up to T only;
**CAUSAL-XP** inputs up to T, but a model calibrated later; **FUTURE** uses data after T; **FUTURE-XP** both.
Types: `dec` exact decimal string; `f64` binary64 as shortest round-trip string; `int`, `bool`, `str`, `enum`, `ts`
(ISO 8601 with offset). Null is always explicit and always has a status or reason field beside it.

## Record fields

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `tradingDate` | exchange session date | str; date | no | in the authorized calendar | calendar | before open | never missing | ID; IRACS-ADR-0.1 |
| `decisionTime` | decision instant T | ts; America/New_York | no | 10:00 to 11:55, 5-minute steps | schedule | before open | never missing; all 24 rows exist | ID; IRACS-ADR-0.1 |
| `direction` | side | enum; none | no | PCS, CCS | schedule | before open | never missing | ID; IRACS-ADR-0.1 |
| `riskLabelDefinitionVersion` | layer 2 definition used | str; none | no | IRACS-RISK-LABEL-0.x | layer 2 | before run | never missing | ID; IRACS-ADR-0.1 |
| `constructionContractVersion` | layer 3 rules used | str; none | no | IRACS-CONSTRUCTION-0.x | layer 3 | before run | never missing | ID; IRACS-ADR-0.1 |
| `pricerRevision` | layer 3 pricer | str; hex | no | 40 hex chars | layer 3 | before run | never missing | ID; IRACS-ADR-0.1 |
| `pricingConfigHash` | layer 3 configuration | str; hex | no | 64 hex chars | layer 3 | before run | never missing | ID; IRACS-ADR-0.1 |
| `dataContractVersion` | shared by both parents | str; none | no | IRACS-DATA-0.x | layers 2 and 3 | before run | must be equal in both | ID; IRACS-ADR-0.1 |
| `sourceFileSha256` | shared by both parents | str; hex | no | 64 hex chars | layers 2 and 3 | after session | must be equal in both | ID; IRACS-ADR-0.1 |
| `adrDefinitionVersion` | this definition | str; none | no | IRACS-ADR-0.x | specification | before run | never missing | ID; IRACS-ADR-0.1 |
| `entryIsd` | initial short-strike distance of this candidate | dec; SPX points | yes | > 0 | layer 3 | T | null unless construction VALID | CAUSAL-XP; IRACS-ADR-0.1 |

## Per-horizon fields (`horizons[]`)

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `horizonId` | horizon | enum; none | no | H15, H30, H60, H120, UNTIL_1545 | specification | before run | all five present | ID; IRACS-ADR-0.1 |
| `adrStatus` | support | enum; none | no | SUPPORTED, LABEL_PARTIAL, LABEL_UNKNOWN, LABEL_NOT_APPLICABLE, NO_VALID_CONSTRUCTION | derived | horizonEnd | never missing; NO_VALID_CONSTRUCTION takes precedence | FUTURE-XP; IRACS-ADR-0.1 |
| `adr` | mae / entryIsd | f64; ratio | yes | >= 0, not capped | derived | horizonEnd | non-null only when SUPPORTED | FUTURE-XP; IRACS-ADR-0.1 |
| `adrLowerBound` | observedMae / entryIsd | f64; ratio | yes | >= 0, not capped | derived | horizonEnd | filled for SUPPORTED and LABEL_PARTIAL; never an exact outcome when partial | FUTURE-XP; IRACS-ADR-0.1 |

NSLR thresholds and probabilities are outside IR004.
