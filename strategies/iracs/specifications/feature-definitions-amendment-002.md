# Feature definitions, amendment 002

**PROPOSED — NOT IMPLEMENTED**

2026-12-08. Applies A1 (IRD049) and the confirmed IRD032 (IRD050) on top of
[amendment 001](feature-definitions-amendment-001.md). Earlier documents are not edited.

## A1: endpoint displacement (owner decision)

| Feature | Required bars (named by completion time) | Not required |
|---|---|---|
| `displacement15m = C(T) − C(T−15)` | T, T−15 | T−10, T−5 |
| `displacement30m = C(T) − C(T−30)` | T, T−30 | the five between |
| `seg1 = C(T−20) − C(T−30)`, `seg2 = C(T−10) − C(T−20)`, `seg3 = C(T) − C(T−10)` | T−30, T−20, T−10, T | T−25, T−15, T−5 |
| `acceleration15m` (optional) | T−30, T−15, T | the others |

- Anchors are exact. No nearby bar substitutes.
- Every endpoint feature records `intermediateMissingCount`. A valid difference says nothing about the path.
- Range, extrema, extension, range evolution, efficiency and other path features keep their complete windows
  (amendment 001).
- The three segments are available together or not at all (proposal: they are one input group).
- Earliest decision times in amendment 001 are unchanged, because they are set by the anchors.
- Track B definitions and published results are unchanged.

## Premarket VIX and the step check (owner decision)

Premarket rows supply no value and no replacement, do not seed the intraday step check, and cannot cause a
regular-session value to be rejected.

Proposed reference-reset behavior:

1. On each date the accepted-value reference starts **empty** and only rows labelled 09:30 or later enter the check.
2. The first regular-session value is tested for finiteness and the absolute range 5 to 100 only.
3. Later values are tested against regular-session references only, with the existing algorithm otherwise unchanged.
4. A premarket row that is malformed, duplicated or out of order is reported as a data-quality event and has no other
   effect.

Known limitation: a wrong but in-range first value becomes the reference and can cause correct later values to be
rejected until the existing algorithm accepts the new level. Neither existing validator behaves as above, so both
would need an adapter.
