# Feature definitions, amendment 001

**PROPOSED — NOT FROZEN**

2026-12-08. Applies owner dispositions O1 to O6 (decision log IRD022 to IRD030) to the
[IR002 proposed dictionary](../research/IR002-feature-inventory/proposed-feature-dictionary.md). The IR002 files are
not edited; where they differ from this page, this page is the current proposal. Nothing is implemented or counted.

`C(T)`, `H(T)`, `L(T)`: the bar **completing** at T. All inputs are completed, valid, current-session observations.

## Changed definitions

| Feature | Current proposal | Requirement |
|---|---|---|
| `range15m` | `max H − min L` over bars completing T−10, T−5, T | those 3 bars; no bar at T−15 |
| `range30m` | same, bars completing T−25 … T | those 6 bars |
| `range60m` (deferred) | same, bars completing T−55 … T | those 12 bars |
| `rangeEvolution` | `range15m(T) / range15m(T−15)`; zero denominator UNKNOWN | the 6 bars completing T−25 … T |
| `minutesSinceHigh` | T minus the completion time of the **latest** bar whose high equals the observed session high | bar T and every valid earlier bar |
| `minutesSinceLow` | mirror | same |
| `highExtension15m` | `observedHigh(T) − observedHigh(T−15)`, never negative | at least one valid bar completing ≤ T−15, and the bars completing T−10, T−5, T |
| `lowExtension15m` | `observedLow(T−15) − observedLow(T)`, never negative | same |
| `acceleration15m` | `[C(T) − C(T−15)] − [C(T−15) − C(T−30)]` | optional diagnostic; not a required input |

Notes on high/low:

- Touch time is known only to the bar: the completion time of the bar. Intrabar timing is not inferred.
- A missing bar among T−10, T−5, T would understate the extension, so the extension is UNKNOWN.
- Gaps before T−15 are allowed for **observed** values and counted. **Complete** session values exist only with every
  slot from 09:35 present, so never on a day without the 09:30 bar.
- Java and Track B use the **first** occurrence of the extreme. The latest-touch rule differs from both.

## Unchanged

`displacement15m`, `displacement30m` and `segments30m` keep exact anchors: `C(T−h)` is required and no nearby price
substitutes. IR002 also required every bar between the anchor and T. The range rule (O1) suggests asking whether
those intermediate bars are needed, since displacement does not use them. **Open question A1**; the IR002 rule
stands until decided.

Difference from Track B, kept for the record: MR016, MR020, MR028 and MR039 require the anchor slot for ranges.
Values agree where both exist; availability differs. The six-bar ratio equals Track B's `pattern_discovery` form.
Historical Track B results are not recalculated.

## Earliest decision time

First T in the window at which the feature can exist: *complete / incomplete opening*.

| Feature | Earliest T |
|---|---|
| `vixLevel`, `timeOfDay`, `sessionLocationObserved`, high/low development, `range15m`, `displacement15m` | 10:00 / 10:00 |
| `range30m`, `rangeEvolution` | 10:00 / 10:05 |
| `displacement30m`, `segments30m`, `acceleration15m` | 10:05 / 10:10 |
| `range60m` | 10:30 / 10:35 |

## Model candidates

| Model | Inputs | First complete T |
|---|---|---|
| R0 | timeOfDay, vixLevel, range15m, range30m | **10:00 / 10:05** |
| R1 | R0 + sessionLocation, displacement15m, displacement30m | 10:05 / 10:10 |
| R2 | R1 + segments30m, rangeEvolution, high and low development | 10:05 / 10:10 |

Each model is ready on its own schedule (O2). Reported figures imply, on SPX price alone and assuming no other gaps,
3,475 of 3,552 decision marks for R0 and 3,327 for R1 and R2. This is arithmetic on IR002 evidence G17, not a census.
Exact-row VIX lowers all three; the joint numbers are unknown.

Redundancy for IR005: `displacement30m = seg1 + seg2 + seg3`, so R2 as listed carries that identity.

## Data contract (O5, O6)

| Case | Rule |
|---|---|
| Identical duplicate | keep one; record the event |
| Conflicting duplicate | UNKNOWN unless an authoritative resolution exists |
| Out of order | report; reorder only under a documented safe timestamp contract (not yet written) |
| Invalid | that observation is unavailable |
| Missing | stays missing; never zero, interpolated or carried forward |
| Window touching any of these | UNKNOWN |
| Date | stays in the calendar; unsupported marks are reported |
| Premarket VIX | diagnostics only; never a value, substitute or eligibility filter; a malformed row does not invalidate the day |

Reading to confirm (IRD032): premarket rows also do not seed the 50% step plausibility check. Java and Track B both
chain from premarket rows, so reusing either validator needs an adapter. The first regular-session value then has no
reference and is checked by range only.
