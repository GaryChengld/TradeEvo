# Proposed model definitions

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Version `IRACS-MODELS-0.1`. One estimator; the models differ only in their features. Not frozen until the validation
protocol is.

| Group | Features | REF | R0 | R1 | R2 |
|---|---|---|---|---|---|
| time | minutes from 09:30 | ✓ | ✓ | ✓ | ✓ |
| vix | VIX level | | ✓ | ✓ | ✓ |
| range | range15, range30 (bp) | | ✓ | ✓ | ✓ |
| location | sessionLocationObserved | | | ✓ | ✓ |
| displacement | D15, D30 (bp) | | | ✓ | ✓ |
| movementChange | B1, B2 (bp) | | | | ✓ |
| rangeEvolution | rangeEvolution | | | | ✓ |
| extremes | minutesSinceHigh, minutesSinceLow, highExtension15 (bp), lowExtension15 (bp) | | | | ✓ |
| **Number of groups** | | 1 | 3 | 5 | 8 |

## Group weights

Each group has equal weight, and features inside a group are averaged, so adding a correlated feature to a group adds
no weight.

| Share of total distance | REF | R0 | R1 | R2 |
|---|---|---|---|---|
| time | 1 | 1/3 | 1/5 | 1/8 |
| volatility (vix, range) | — | 2/3 | 2/5 | 2/8 |
| context (location, displacement) | — | — | 2/5 | 2/8 |
| behaviour (3 groups) | — | — | — | 3/8 |

**Dilution.** R2 matches volatility with less than half the weight R0 gives it. R2 could be worse than R1 only because
its neighbours are less alike in volatility. Alternative (N4): R0 groups keep half of the market weight in every model.

## Availability

| Model | Needs | First possible T (opening complete / not) |
|---|---|---|
| REF | anchor spot | 10:00 / 10:00 |
| R0 | + VIX at T, range15, range30 | 10:00 / 10:05 |
| R1 | + location, D15, D30 | 10:05 / 10:10 |
| R2 | + all behaviour inputs | 10:05 / 10:10 |

Each model is reported only as itself. A missing R2 input gives no R2 estimate, never an R1 or REF value under the R2
name.

## REF

With only time, every date offering the same clock is tied at distance 0, so the tie-break decides: REF is the same
clock on the **40 most recent** qualifying dates. That makes it a rolling, recency-adaptive reference, not a long-run
average. Proposed extra diagnostic **REF-ALL** (N5): same clock rule, all qualifying dates, so that "better than REF"
can be separated into "uses similarity" and "differs in window".

## Excluded

Chart patterns, episode age, gamma, VWAP, ADD, TICK, volume, V3 scores, and `acceleration15m` (it equals
`2·D15 − D30`, both already in R1).
