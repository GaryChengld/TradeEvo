# Research data architecture

**PROPOSED — NOT IMPLEMENTED**

## Layers

| Layer | Contents | Reads | Rows per session | Needs the pricer |
|---|---|---|---|---|
| 0 Calendar spine | every authorized date and clock, eligibility | exchange calendar | 24 clocks, 48 side-clocks | no |
| 1 [Causal features](causal-feature-schema.md) | observations and R0/R1/R2 candidates | data up to T | 24 | no |
| 2 [Underlying risk labels](directional-risk-label-schema.md) | PCS and CCS excursions, five horizons | data after T | 48 | **no** |
| 3 [Spread construction](spread-construction-schema.md) | strikes, premiums, scenario credit | layer 1, pricer | 48 | yes |
| 4 [Normalized risk labels](normalized-risk-label-schema.md) | ADR | layers 2 and 3 | 48 | through layer 3 |
| 5 Economic lifecycle (optional, later) | marks, triggers, P&L | layer 3, data after T | not designed here | yes |

```text
raw day file ──► validator ──┬─► L1 features ──► L3 construction ──┐
                             │                         │           ├─► L4 ADR
                             └─► L2 risk labels ───────┼───────────┘
                                                       └─► L5 economics (later)
        decision-time side:  L0, L1, L3          future side:  L2, L4, L5
```

Underlying-risk research needs only layers 0, 1 and 2, so a pricing problem cannot shrink it.

Each layer writes **every** scheduled key, with a status when unsupported. A missing row is an error, not a case of
missing data.

## Populations

Each is a subset flag over the spine, never a new calendar. The authorized calendar stays at 148 sessions
(3,552 clocks, 7,104 side-clocks), and pricer support never changes it.

| Population | Unit | Rule |
|---|---|---|
| P0 Scheduled | clock, side-clock | in the authorized calendar |
| P1m Feature-supported, per model | clock | `r0Ready`, `r1Ready`, `r2Ready` separately |
| P1c Common comparison | clock | all three ready |
| P2h Label-supported, per horizon | side-clock | COMPLETE at horizon h |
| P2j Joint label-supported | side-clock | `jointPrimaryComplete` |
| P3 Valid construction | side-clock | VALID |
| P4h ADR-supported | side-clock | SUPPORTED at h |
| P5s Economics-supported, per scenario | side-clock | VALID, scenario FEASIBLE, lifecycle resolved (later) |
| E Common evaluation | side-clock | P1c and P2j, and additionally P3 when the question involves ADR |

Report model-specific coverage and common-population coverage side by side. No completeness or independence is
assumed: the 148 sessions were already opened by earlier research.

States that must stay distinct:

| State | Meaning |
|---|---|
| UNKNOWN | an input or outcome cannot be determined |
| PARTIAL | an outcome is only bounded from below |
| INFEASIBLE | known: no acceptable strike or credit |
| INVALID / PRICING_ERROR | the request or values are wrong, or the pricer failed |
| INELIGIBLE | a rule excludes the date |
| NOT_APPLICABLE | the quantity does not exist here |
| NO_TRADE | a strategy decision. No layer here produces it |

## Storage recommendation

**Canonical form: JSON Lines**, one file per layer per session, with a manifest.

| Concern | Rule |
|---|---|
| Deterministic bytes | UTF-8 without BOM, LF, keys in schema order, rows sorted by (date, time, direction), no insignificant spaces |
| Precision | prices, strikes and price differences: exact decimal strings, computed with decimal arithmetic. Model values and ratios: binary64 written as shortest round-trip strings. Counts: JSON integers. No NaN or infinity |
| Cross-language | Python and Java format the same double differently (exponent style, trailing `.0`). Parity compares **parsed values**; byte identity is required only for reruns by the same producer |
| Time | ISO 8601 with offset, zone America/New_York. The 148 sessions span the 2026-11-01 clock change, so offsets differ |
| Missing | explicit `null` plus a status; a key is never omitted |
| Schema evolution | `schemaVersion` per record; any meaning change gets a new definition version and a new dataset, never an edit |
| Identity | manifest lists each file's SHA-256, input digests, code commit, configuration hashes and row counts |
| Immutability | publish by temporary file and create-only link, as the TradeEvo store and MR036 writer do |
| Access | about 3,552 and 7,104 rows per layer, so plain JSON Lines is fast enough |

Parquet was considered. Its bytes vary between library versions and it adds a Java dependency, with no benefit at this
size. It may be used as a disposable cache, never as the record.

Proposed layout (outside the git repository; the root location is open):

```text
<dataset-root>/<datasetVersion>/
  manifest.json
  calendar/sessions.jsonl
  causal/features/<date>.jsonl
  causal/construction/<date>.jsonl
  future/underlying-risk/<date>.jsonl
  future/normalized-risk/<date>.jsonl
  future/economics/<date>.jsonl        (later)
```

## Version identifiers

| Item | Identifier |
|---|---|
| Data contract | IRACS-DATA-0.1 |
| Feature definitions | IRACS-FEATURES-0.3 |
| Risk labels | IRACS-RISK-LABEL-0.1 |
| Construction | IRACS-CONSTRUCTION-0.2 |
| Valuation and exit | IRACS-VALUATION-0.2 |
| ADR | IRACS-ADR-0.1 |
| Record layout | IRACS-SCHEMA-0.1 |

`IRACS-DATA-0.1` means: IR002 valid-bar rule; amendment 001 duplicate, disorder, invalid and missing rules; amendment
002 VIX reference reset.

## Python and Java

Research builds the layers in Python and prices through the Java classes. Production computes layers 1 and 3 in Java
for the current clock only; it never has layers 2, 4 or 5 for today. The shared contract is the field definitions plus
the [fixtures](proposed-parity-fixtures.md).
