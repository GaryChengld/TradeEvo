# Feature representation and scaling

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Version `IRACS-REPRESENTATION-0.1`, built from `IRACS-FEATURES-0.4`. Layer 1 keeps the raw points; the representation
is derived from them.

## Representation

`S` is the anchor spot of **that snapshot**. `bp(v) = (v / S) × 10000`.

| Feature | Representation | Unit |
|---|---|---|
| time | minutes from 09:30 | minutes |
| VIX | accepted value at T | vol points |
| range15, range30 | bp of the point range | bp |
| location | unchanged | 0 to 1 |
| D15, D30 | bp of the displacement | bp |
| B1 | `bp(s2 − s1)` | bp |
| B2 | `bp(s3 − s2)` | bp |
| rangeEvolution | unchanged | ratio |
| minutesSinceHigh, minutesSinceLow | unchanged | minutes |
| highExtension15, lowExtension15 | bp | bp |

Differences such as `s2 − s1` are formed in exact decimals first, then converted once. All segments of one snapshot
share the same S, so `bp(s1) + bp(s2) + bp(s3) = bp(D30)` holds apart from final rounding. Each record keeps raw
points, bp, S and the representation version.

## Movement representation

With `s1 = C(T−20) − C(T−30)`, `s2 = C(T−10) − C(T−20)`, `s3 = C(T) − C(T−10)`:

```text
D30 = s1 + s2 + s3        B1 = s2 − s1        B2 = s3 − s2
```

**No information is lost**, because the map is invertible:

```text
s1 = (D30 − 2·B1 − B2) / 3
s2 = (D30 +   B1 − B2) / 3
s3 = (D30 +   B1 + 2·B2) / 3
```

**Meaning.** D30 is the net movement over 30 minutes (R1). B1 is the change of pace from the first ten minutes to the
second, B2 from the second to the third. Positive means the movement turned more upward. `B1 + B2 = s3 − s1`.

**Dependence, as a hypothetical.** If the three segments were independent with equal variance, D30 would be
uncorrelated with B1 and B2, and B1 with B2 would have correlation −0.5. Real data need not behave so; nothing is
measured here.

**Distance is not invariant.** The same information in a different basis gives different L1 distances, so this basis
is a design choice.

## Exact overlaps (algebra, not correlations)

| Pair | Relation |
|---|---|
| acceleration15m | `= [C(T) − C(T−15)] − [C(T−15) − C(T−30)] = 2·D15 − D30`. Adds nothing to R1; excluded |
| D15 and segments | D15 uses C(T−15), which no segment uses; `D15 = s3 + C(T−10) − C(T−15)`. Overlapping, not identical |
| rangeEvolution and range15 | the numerator **is** range15 |
| rangeEvolution and range30 | range30 covers both 15-minute windows, so it is at least as large as each |
| highExtension15 and minutesSinceHigh | a positive extension implies `minutesSinceHigh ≤ 10` (not the reverse) |
| lowExtension15 and minutesSinceLow | mirror |

## Scaling

For each market feature f, from the layer 1 records of sessions in H(D) only, all 24 clocks, where the pool's features
are available:

1. `m` = nearest-rank median: sort ascending, take the value at 1-based rank `(50·n + 99) // 100`.
2. `s_f = (Σ abs(v − m)) / n`, summing over the values in ascending order.

- The mean absolute deviation is used, not the inter-quartile range: extensions are often exactly 0, which can make a
  quartile range 0 while the feature still varies.
- `s_f = 0` (every value equal): `UNKNOWN SCALE_DEGENERATE`. The feature is not silently dropped.
- Scaling never reads labels. The same scale serves a feature in every model that uses the same pool.
- Time is not estimated; its scale is the 15-minute window.

**Outliers:** no value is removed or altered; each standardized difference is capped at 3, so one wild feature cannot
decide a match by itself.
