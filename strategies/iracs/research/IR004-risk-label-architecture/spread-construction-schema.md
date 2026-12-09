# Layer 3: causal spread construction

**PROPOSED — NOT IMPLEMENTED**

One record per `(tradingDate, decisionTime, direction, pricerRevision, pricingConfigHash, constructionContractVersion,
dataContractVersion, inputDigest)`: two per scheduled clock. Rules:
[IR003 contract](../IR003-pricing-construction/proposed-construction-contract.md) as amended by
[construction-amendment-001](../../specifications/construction-amendment-001.md). Nothing is priced in IR004.

Inputs are causal. The pricing **model** was calibrated on November 2026 quotes, later than many research dates, hence
class CAUSAL-XP. The record never reads later prices, labels, ADR or profit.

Classes: **ID** identity; **CAL** known from the calendar in advance; **CAUSAL** uses data up to T only;
**CAUSAL-XP** inputs up to T, but a model calibrated later; **FUTURE** uses data after T; **FUTURE-XP** both.
Types: `dec` exact decimal string; `f64` binary64 as shortest round-trip string; `int`, `bool`, `str`, `enum`, `ts`
(ISO 8601 with offset). Null is always explicit and always has a status or reason field beside it.

## Identity

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `tradingDate` | exchange session date | str; date | no | in the authorized calendar | calendar | before open | never missing | ID; IRACS-CONSTRUCTION-0.2 |
| `decisionTime` | decision instant T | ts; America/New_York | no | 10:00 to 11:55, 5-minute steps | schedule | before open | never missing; all 24 rows exist | ID; IRACS-CONSTRUCTION-0.2 |
| `direction` | spread side | enum; none | no | PCS, CCS | schedule | before open | both rows always exist | ID; IRACS-CONSTRUCTION-0.2 |
| `pricerRevision` | git commit of the pricing classes used | str; hex | no | 40 hex chars | bridge | before run | never missing | ID; IRACS-CONSTRUCTION-0.2 |
| `pricingConfigHash` | SHA-256 of the configuration bytes read | str; hex | no | 64 hex chars | bridge | before run | never missing | ID; IRACS-CONSTRUCTION-0.2 |
| `constructionContractVersion` | selection rules | str; none | no | IRACS-CONSTRUCTION-0.x | specification | before run | never missing | ID; IRACS-CONSTRUCTION-0.2 |
| `dataContractVersion` | observation validity rules | str; none | no | IRACS-DATA-0.x | specification | before run | never missing | ID; IRACS-CONSTRUCTION-0.2 |
| `sourceFileSha256` | raw day file digest; provenance only | str; hex | yes | 64 hex chars | research loader | after session | null in live production | ID; IRACS-CONSTRUCTION-0.2 |
| `inputDigest` | same digest as the layer 1 record used | str; hex | no | 64 hex chars | layer 1 | T | never missing | ID; IRACS-CONSTRUCTION-0.2 |
| `pricingTime` | model valuation instant | ts | no | equals T | schedule | T | never missing | CAL; IRACS-CONSTRUCTION-0.2 |
| `expiry` | option expiry used | ts | yes | 16:00 on a regular session | exchange calendar | before open | null on an ineligible date; never assumed | CAL; IRACS-CONSTRUCTION-0.2 |

## Inputs

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `spot` | layer 1 spot | dec; SPX points | yes | > 0 | layer 1 | T | null when unavailable | CAUSAL; IRACS-CONSTRUCTION-0.2 |
| `vix` | layer 1 vixValue | dec; vol points | yes | 5 to 100 | layer 1 | T | null when unavailable; never filled | CAUSAL; IRACS-CONSTRUCTION-0.2 |
| `vixTime` | layer 1 vixTime | ts | yes | equals T | layer 1 | T | null with vix | CAUSAL; IRACS-CONSTRUCTION-0.2 |
| `observationAvailability` | combined input state | enum; none | no | COMPLETE, NO_SPOT, NO_VIX, REJECTED_VIX, NO_SPOT_AND_VIX | builder | T | never missing | CAUSAL; IRACS-CONSTRUCTION-0.2 |

## Construction

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `sessionEligibility` | date may trade | enum; none | no | ELIGIBLE, INELIGIBLE_EARLY_CLOSE | exchange calendar | before open | ineligible rows are kept, with state null | CAL; IRACS-CONSTRUCTION-0.2 |
| `constructionState` | geometry state | enum; none | yes | VALID, INFEASIBLE, UNKNOWN, INVALID, PRICING_ERROR | selector | T | null only on an ineligible date | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `constructionReason` | reason code | enum; none | yes | codes in the construction amendment | selector | T | null only with a null state | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `targetShortPremium` | selection target | dec; option points | no | 1.10 | specification | before run | never missing | ID; IRACS-CONSTRUCTION-0.2 |
| `shortStrike` | selected short strike | dec; SPX points | yes | multiple of 5, strictly OTM | selector | T | null unless a strike was selected | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `longStrike` | protective strike | dec; SPX points | yes | PCS short-10; CCS short+10 | selector | T | null with shortStrike | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `spreadWidth` | strike difference | dec; SPX points | no | 10 | specification | before run | never missing | ID; IRACS-CONSTRUCTION-0.2 |
| `shortPremium` | unadjusted model value of the short option | f64; option points | yes | finite, > 0 when VALID | Java pricer | T | null with shortStrike | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `longPremium` | unadjusted model value of the long option | f64; option points | yes | finite, >= 0 | Java pricer | T | null when not valued or the call failed | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `premiumDeviation` | shortPremium - 1.10 | f64; option points | yes | finite | derived | T | null with shortPremium | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `absPremiumDeviation` | absolute value of premiumDeviation | f64; option points | yes | >= 0 | derived | T | null with shortPremium; no tolerance applied | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `rawNetCredit` | unclamped shortPremium - longPremium | f64; option points | yes | 0 < r < 10 when VALID; kept as found otherwise | derived | T | null when either leg is missing | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `clampedSpreadValue` | what the existing spread pricer would return | f64; option points | yes | 0 to 10 | derived | T | null with rawNetCredit; never replaces it | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `clampActivated` | clamped differs from unclamped | bool; none | yes | true or false | derived | T | null with rawNetCredit | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `initialShortDistance` | PCS: spot - short; CCS: short - spot (ISD) | dec; SPX points | yes | > 0 | derived | T | null with shortStrike | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `candidateQuotes` | strike and value for the selected strike, its neighbours and the closest strike each side of 1.10 | list of (dec, f64) | no | possibly empty | selector | T | also filled for NOT_BRACKETED | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `spacingNearer` | value(nearer neighbour) - value(selected) | f64; option points | yes | finite; sign not assumed | derived | T | null without that neighbour | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `spacingFarther` | value(selected) - value(farther neighbour) | f64; option points | yes | finite; sign not assumed | derived | T | null without that neighbour | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `provisionalShortStrike` | best strike of an incomplete search | dec; SPX points | yes | multiple of 5 | selector | T | diagnostic only; never traded | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `universeFirst` | first strike enumerated | dec; SPX points | yes | see amendment | selector | T | null without spot | CAUSAL; IRACS-CONSTRUCTION-0.2 |
| `universeLast` | last strike enumerated | dec; SPX points | yes | see amendment | selector | T | null without spot | CAUSAL; IRACS-CONSTRUCTION-0.2 |
| `universeSize` | strikes valued | int; strikes | no | >= 0 | selector | T | 0 when not searched | CAUSAL; IRACS-CONSTRUCTION-0.2 |
| `failedStrikes` | strikes that threw or returned unusable values | list of dec | no | possibly empty | selector | T | empty when none | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |

## Scenarios (`scenarios[]`, Baseline then Conservative)

| Field | Meaning | Type; unit | Null | Valid range | Source | Known at | Support and missing value | Class; version |
|---|---|---|---|---|---|---|---|---|
| `scenarioId` | scenario | enum; none | no | BASELINE, CONSERVATIVE | specification | before run | both always present | ID; IRACS-CONSTRUCTION-0.2 |
| `unclampedEntryCredit` | rawNetCredit x entry factor - slippage | f64; option points | yes | finite | derived | T | null unless constructionState VALID | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `adjustedEntryCredit` | that value bounded to 0 to 10 | f64; option points | yes | 0 to 10 | derived | T | null with unclampedEntryCredit | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `scenarioState` | economic feasibility | enum; none | no | FEASIBLE, INFEASIBLE, NOT_APPLICABLE | derived | T | never missing; never changes geometry | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `scenarioReason` | why infeasible | enum; none | yes | NONPOSITIVE_CREDIT, CREDIT_AT_OR_ABOVE_WIDTH | derived | T | null when FEASIBLE or NOT_APPLICABLE | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `targetStructurallyImpossible` | debit cannot reach 30% of credit even at a zero mark | bool; none | yes | true or false | derived from credit | T | null unless FEASIBLE; algebra, not an outcome | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |
| `stopMetAtUnchangedValue` | debit at an unchanged raw value is already at least twice the credit | bool; none | yes | true or false | derived from credit | T | null unless FEASIBLE; not an observed stop | CAUSAL-XP; IRACS-CONSTRUCTION-0.2 |

Geometry state and scenario state are independent: a VALID spread may be INFEASIBLE under Conservative only.
