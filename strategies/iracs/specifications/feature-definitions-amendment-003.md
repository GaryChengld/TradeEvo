# Feature definitions, amendment 003

**PROPOSED — NOT IMPLEMENTED**

2026-12-08. Version **IRACS-FEATURES-0.4**. Applies IR004 clarifications B, E and F (IRD064).

## Opening bar versus observed history

| Field | Meaning |
|---|---|
| `openingComplete` | the bar completing at 09:35 (labelled 09:30) is usable. Meaning unchanged |
| `sessionHistoryComplete` (**new**) | every completion slot from 09:35 to T has a usable bar, that is, `missingSlots` is empty |

A day can have the opening bar and still lack a later one. `sessionLocationObserved` and the high/low development
inputs describe the **observed** bars; only when `sessionHistoryComplete` is true do they describe the whole session so
far.

## Segments

The three 10-minute movements are one input group: available together or not at all.

## VIX reference (limitation, no change of rule)

The first regular-session VIX value is checked by range only. A wrong in-range value becomes the reference and can
cause correct later values to be rejected, which shows as `STEP_REJECTED` and makes R0–R2 unavailable. No other
validator or recovery algorithm is introduced.
