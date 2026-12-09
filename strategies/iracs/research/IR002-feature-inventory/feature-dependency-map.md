# IR002 feature dependency map

Mathematical relationships between the [proposed definitions](proposed-feature-dictionary.md). No correlation or
importance was computed. No feature is removed on assumed predictive redundancy.

## Exact mathematical dependencies

| Relationship | Identity |
|---|---|
| Segments and 30-minute displacement | `displacement30m = seg1 + seg2 + seg3` |
| Acceleration (15 vs 15) and displacements | `acceleration15m = 2 × displacement15m − displacement30m` |
| Acceleration (10 vs 10, alternative) and segments | `seg3 − seg2` |
| Expansion, compression and range evolution | threshold of `rangeEvolution` at 1 |
| Range evolution and ranges | `range15m(T) / range15m(T−15)` |
| Location and extreme distances | `sessionLocation = (S − Lo) / ((Hi − S) + (S − Lo))` |
| Wall distances | `(callWall − S) + (S − putWall) = callWall − putWall`, constant within a day |
| VIX change and VIX level | difference of two levels |
| Price-breadth relation | product of two signs |

**Consequence for IR005.** R1 and R2 together would hold `displacement15m`, `displacement30m`, `seg1`, `seg2`,
`seg3` and `acceleration15m`: six numbers built from five closes, with only four independent differences. Under
either acceleration definition, acceleration adds no independent information to a model that is linear in these
features. In a non-linear or binned model it can still change behaviour, because it changes the coordinates.

## Derived from shared inputs

| Features | Shared inputs |
|---|---|
| `range15m`, `range30m`, `rangeEvolution` | the same bars; `range30m` is at least as large as each of its two 15-minute halves |
| `highExtension15m`, `minutesSinceHigh`, `sessionLocation`, `retracement` | observed highs |
| `lowExtension15m`, `minutesSinceLow`, `sessionLocation`, `retracement` | observed lows |
| `displacement15m` and `segments30m` | closes at T, T−10, T−15, T−20, T−30 |
| `efficiency30m` and `displacement30m` | same net change |
| `reversal` and segments | `seg2`, `seg3` |
| `vwapDistance`, `sessionLocation` | spot |

## Potential information overlap (not a mathematical identity)

- Ranges and the absolute size of displacements.
- Ranges and `vixLevel` (realized and implied movement).
- `timeOfDay` and observed session range, location and extension features.
- `vwapDistance` and `sessionLocation`.
- Segments and range evolution.

## Distinct concepts

- `vixLevel` (implied) against price-path features (realized).
- ADD and TICK (breadth) against SPX price.
- Net displacement (direction) against range (span).

## Unknown

- Gamma features against any price or volatility feature.
- SPY volume features against anything else.

## Related concept outside the 35

**Episode age** (how long a condition has held) depends exactly on the series of marks that qualify for that
condition. It is not in the feature list and is not an entry rule (owner's design principle 3.4).

## Candidate model association

| ID | Candidate model | Data dependency | Implementation dependency | Overlap | Earliest | Included or deferred because |
|---|---|---|---|---|---|---|
| F01 | R0 | clock | none | time with observed range | 10:00 | owner's R0 |
| F02 | R0 | VIX row | validator, exact-row selection | ranges | 10:00 | owner's R0 |
| F03 | R0 | 3 bars + anchor | exact window | F04, F16 | 10:00 | owner's R0 |
| F04 | R0 | 6 bars + anchor | exact window | F03, F16 | 10:05 / 10:10 | owner's R0 |
| F06 | R1 | session bars | observed extremes | F21, F19, F20 | 10:00 | owner's R1 |
| F09 | R1 | 4 closes | exact window | F10, F12, F13 | 10:00 | owner's R1 |
| F10 | R1 | 7 closes | exact window | F12 (exact) | 10:05 / 10:10 | owner's R1 |
| F12 | R2 | 7 closes | new | F10 (exact), F13 | 10:05 / 10:10 | owner's R2 |
| F13 | R2 | 7 closes | new | F09, F10 (exact) | 10:05 / 10:10 | owner's R2 |
| F16 | R2 | 7 slots | exact window | F03 (exact) | 10:05 / 10:10 | owner's R2 |
| F19, F20 | R2 | session bars | extension logic | F06 | 10:00 | owner's R2 |
| F05, F08, F11, F14, F15, F17, F18, F21–F24 | none yet | price bars | varies | see above | varies | not in the candidate lists; several lack a definition |
| F07, F25–F31 | Tier 4 | VWAP, ADD, TICK, volume, VIX | varies | — | varies | optional context |
| F32–F35 | excluded | GEX snapshot | — | — | 10:00 | D8 |

These groups are provisional research priorities, not a frozen model feature list. No predictive importance is
claimed.
