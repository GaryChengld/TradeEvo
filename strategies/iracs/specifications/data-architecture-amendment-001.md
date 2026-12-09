# Data architecture, amendment 001

**PROPOSED — NOT IMPLEMENTED**

2026-12-08. Applies the IR004 review (IRD056–IRD064) to the
[IR004 documents](../research/IR004-risk-label-architecture/README.md), which are not edited. Marks: **[O]** owner
decision, **[P]** proposal to complete it.

## Versions

| Item | Was | Now | Why |
|---|---|---|---|
| Data contract | IRACS-DATA-0.1 | **IRACS-DATA-0.2** | input digest, missing source |
| Delayed observation contract | — | **IRACS-DATA-0.2-DELAY5** | five-minute sensitivity |
| Record layout | IRACS-SCHEMA-0.1 | **IRACS-SCHEMA-0.2** | source status, new fields, nullability |
| Feature definitions | IRACS-FEATURES-0.3 | **IRACS-FEATURES-0.4** | [amendment 003](feature-definitions-amendment-003.md) |
| Construction | IRACS-CONSTRUCTION-0.2 | **IRACS-CONSTRUCTION-0.3** | [amendment 002](construction-amendment-002.md) |
| Valuation | IRACS-VALUATION-0.2 | **IRACS-VALUATION-0.3** | [amendment 002](valuation-amendment-002.md) |
| Risk labels, ADR | 0.1 | unchanged | K3–K6 accepted as written |

## K1: scope of the calendar spine

**[O]** Within a generated layer every expected record exists, with a status when unsupported; a missing expected
record is an integrity error. A layer that a study is not authorized to generate is not missing data. Underlying-risk
research uses L0, L1 and L2 only.

**[P]** The dataset manifest lists `layersInScope`; integrity checks apply to those layers.

## Missing source file

**[O]** Keep the scheduled population; record the status; invent no hash.

**[P]** Every layer record has `sourceStatus`: `AVAILABLE`, `SOURCE_FILE_MISSING` or `NOT_APPLICABLE_LIVE`.
`sourceFileSha256` is nullable and is null unless `AVAILABLE`. This replaces the non-null rule in the layer 2 and ADR
schemas. `sourceDataIdentity` is `(sourceStatus, sourceFileSha256, dataContractVersion)`.

## K2: input digest

**[O]** The file hash is historical provenance only: never a feature, estimator input or random seed. `inputDigest`
covers decision-known inputs up to T, including missing and invalid states and the data contract, and is identical in
Python and Java for equivalent inputs.

**[P]** `inputDigest` = lower-case hex SHA-256 of the UTF-8 bytes of these lines, each ended by `\n`:

```text
IRACS-INPUT-DIGEST-1
CONTRACT|<dataContractVersion>
DATE|<yyyy-MM-dd>
T|<HH:mm>
ELIGIBILITY|<ELIGIBLE or INELIGIBLE_EARLY_CLOSE>
SOURCE|<PRESENT or MISSING>
BAR|<completion HH:mm>|<status>|<o>|<h>|<l>|<c>      every slot 09:35 … T, ascending
VIX|<label HH:mm>|<status>|<raw value>               ascending by label, see below
```

- `SOURCE` is `MISSING` when no source exists; live input is `PRESENT`, so live and historical digests agree.
- Bar values are written only when the status is `AVAILABLE`; otherwise the four fields are empty.
- VIX lines: every regular-session row labelled 09:30 … T, because the step check chains over them, plus a
  `ROW_MISSING` line for each 5-minute slot without a row. The value is empty when there is none or the labels conflict.
- Decimals come from the source text, parsed as exact decimals (never through binary floating point), written in plain
  notation without exponent or trailing zeros; zero is `0`. A non-finite or unparsable value is `BAR_INVALID` or
  `VALUE_MISSING` with an empty field.
- Not included: premarket rows, `vwap`, volume, ADD, TICK, gamma, end-of-day statistics, quality flags, file hash.
  A definition that starts using one of them needs a new digest version.
- Identical duplicates therefore give the same digest as no duplicate; conflicting duplicates give
  `DUPLICATE_CONFLICT` whatever their order.

Synthetic example (T = 09:40):

```text
IRACS-INPUT-DIGEST-1
CONTRACT|IRACS-DATA-0.2
DATE|2000-01-03
T|09:40
ELIGIBILITY|ELIGIBLE
SOURCE|PRESENT
BAR|09:35|AVAILABLE|1000|1002|999.5|1001
BAR|09:40|BAR_MISSING||||
VIX|09:30|AVAILABLE|20.1
VIX|09:35|ROW_MISSING|
VIX|09:40|AVAILABLE|20.3
```

## Observation contracts

**[O]** The five-minute delay is its own contract, never a forward fill.

The approved sensitivity (D1, IRD009) concerns the availability of the point observations. **[P]**
`IRACS-DATA-0.2-DELAY5`: at decision time T a VIX row is usable only if labelled at or before T−5, so the model's VIX
is the accepted value of the row labelled exactly T−5 (`vixObservationTime = T−5`), and `inputDigest` holds VIX lines up
to T−5. SPX bars, features built from them, the anchor and the labels are unchanged. IRACS uses neither ADD nor TICK in
these models. Primary contract: `vixObservationTime = T`.

## K3–K6

**[O]** Accepted as in the layer 2 schema. A partial lower bound can establish that a threshold failed, never that it
held. Joint horizons are not resampled independently. Time to MAE is null when MAE is 0 or the path is incomplete.

## K8: parity

**[O]** Exact equality for decimals and categories; stated tolerances for floating point; Java pricer outputs keep
their binary64 value; identical digest inputs and results; same-producer reruns give identical bytes.

**[P]** Tolerances: pricer values obtained through the bridge, bit-equal; ratios and estimator outputs computed
independently in each language with the specified order of operations, bit-equal expected, and a difference above
1e-12 (absolute, or relative for magnitudes above 1) fails.

## K9

**[O]** For session D only labels of earlier authorized sessions are used. Prices of D remain usable for features.

## K10: added fixtures

Numbering continues the [IR004 list](../research/IR004-risk-label-architecture/proposed-parity-fixtures.md). Not
implemented.

| # | Case | Expected behavior |
|---|---|---|
| 31 | A bar after T is changed | layers 1 and 3 at T and `inputDigest` unchanged; file hash changes |
| 32 | A VIX row after T is changed | same |
| 33 | An invalid row after T is added | same |
| 34 | A duplicate labelled after T is added | same |
| 35 | End-of-day statistics are changed | no decision-time value changes at any T |
| 36 | Labels of session D or later are changed | estimates for session D unchanged |
| 37 | Same synthetic inputs in Python and Java | identical canonical lines and digest |
| 38 | Raw spread −5e-13, 10 + 5e-13, −1e-9, 10 + 1e-9 | first two normalized and recorded; last two INVALID |
| 39 | No positive strike in the universe | INVALID `EMPTY_UNIVERSE` |
| 40 | Source file missing for a scheduled date | all rows present, `SOURCE_FILE_MISSING`, null hash, UNKNOWN values |
| 41 | Publication of L0, L1, L2 only | passes integrity; L3–L5 not reported missing |

Known limit kept: a late correction carrying an old label cannot be detected.
