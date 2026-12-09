# Historical matching contract

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

## Candidate eligibility

A historical clock (d, c) is a candidate when all hold:

| Rule | Detail |
|---|---|
| prior session | d in H(D): authorized, regular (early closes excluded), strictly before D, released |
| clock | one of the 24 decision clocks, `abs(c − T) ≤ 15`. At 10:00 and 11:55 the window is one-sided |
| features | available for the pool policy (below) |
| label support | PCS and CCS 15–120 minutes COMPLETE. Both sides need the same bars, so they are complete together |
| versions | same data, feature, representation and label versions |

Label support is decided **before** any distance is computed and is only a yes/no flag. So a selected neighbour can
never turn out unsupported, and nothing is substituted after seeing a risk value. Dates lost this way are counted.

## Pool policy

| Policy | Features required of a candidate | Used for |
|---|---|---|
| SHARED | all R2 inputs, for every model | comparing models: they differ only in features |
| OWN | the model's own inputs | each model's own availability |

SHARED is needed because otherwise REF and R0 would draw on 10:00 clocks and dates that R1 and R2 cannot use, and a
score difference could come from the pool.

## Distance

```text
d_f(i)  = min( abs(x_f(now) − x_f(i)) / s_f , 3 )
G_g(i)  = ( Σ d_f(i), f in g, in the listed order ) / (number of features in g)
G_time  = abs(T − c) / 15
M(i)    = ( Σ G_g(i), market groups in table order ) / (number of market groups)      market distance
Dist(i) = ( G_time + Σ G_g(i) ) / (number of market groups + 1)                       total distance
```

REF: `Dist = G_time`; M is not defined. Sums are plain left-to-right binary64 loops.

## Comparability

A clock is comparable only if `M(i) ≤ τ`, with τ = 1.0 proposed.

Reasoning, as a hypothetical for a normally distributed feature: two independent draws differ on average by √2 ≈ 1.41
mean absolute deviations. `M ≤ 1` therefore asks for dates clearly closer than a random pair. Real features are not
normal, so this is a heuristic, not a calibrated level.

Two consequences to weigh:

- Coverage under τ is **unknown**. It may leave many clocks UNKNOWN, mostly early in the history.
- The same τ is likely stricter for larger models: if the groups are not strongly dependent, averaging more of them
  pulls a random date's distance towards its mean, which lies above 1.0 in the normal case, so fewer dates pass. R2
  may well answer less often than R0.

τ is frozen before validation and is never tuned on outcomes. Distant dates are never added to reach k.

## Selection and ties

1. Within each date, the comparable clock with the smallest `(Dist, abs(c − T), c)`.
2. Rank the dates by `(Dist, abs(c − T), more recent date first, c)`.
3. Take the first k = 40.

Comparisons are exact; there is no distance tolerance. Every key is known at decision time. Never used: future MAE,
SLR, ADR, profit or any trade result.

## Incomplete opening history

Dates are not excluded and cohorts are not forced to match, because 77 of 148 sessions lack the 09:30 candle and a
cohort rule could not reach 40 dates early on. On such dates location and extreme inputs describe observed bars only.
Each estimate records how many neighbours had an incomplete opening or history; cohort diagnostics and a possible
sensitivity study are left to IR009.

## Diagnostics per estimate

Counts, kept distinct: scheduled prior sessions; dates with a feature-supported clock; dates with a supported and
labelled clock; comparable dates; selected neighbours.

Distances: nearest, median (nearest rank), farthest; mean `d_f` per feature over the selected; features whose current
value lies outside the pool's range (`OUT_OF_RANGE`, a flag, not a rejection); neighbours at the exact clock; number of
distinct calendar weeks among the neighbours (clustered dates carry less independent information).

None of these is a calibrated confidence.

## Selected identities

Each neighbour is stored as `(date, clock, inputDigest, risk label version)` in rank order with its distances. File
hashes live in the release manifest, outside the estimator's input.
