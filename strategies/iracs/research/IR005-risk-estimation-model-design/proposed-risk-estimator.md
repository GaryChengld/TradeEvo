# Proposed risk estimator

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Version `IRACS-ESTIMATOR-0.1`. A date-constrained nearest-neighbour estimate of the empirical distribution of future
adverse movement. No fitted coefficients; nothing is learned from outcomes.

## Notation

| Symbol | Meaning |
|---|---|
| D, T | evaluation session and decision clock |
| H(D) | released history: authorized regular sessions strictly before D |
| i = (d, c) | historical snapshot: session d in H(D), clock c |
| x_f(.) | value of representation feature f |
| S_i, S_now | anchor spot of snapshot i and of (D, T) |
| y(i, side, h) | complete MAE of path i, in basis points of S_i |

## Parameters

| Parameter | Value | Origin |
|---|---|---|
| warm-up | `abs(H(D)) ≥ 40` sessions | owner candidate |
| time window | `abs(c − T) ≤ 15` minutes | owner candidate |
| one clock per date | yes | owner |
| neighbour count k | 40 dates | owner candidate |
| minimum qualifying dates k_min | 40 | owner candidate |
| weighting | equal per selected date | owner candidate |
| history | expanding | owner candidate |
| per-feature cap | 3 | IR005 proposal |
| comparability limit τ (market distance) | 1.0 | IR005 proposal |
| quantiles | 50, 80, 90; nearest rank | owner outputs; rank rule in the [quantile contract](quantile-estimation-contract.md) |

All are parameters of the code, so fixtures can use small values. The owner's candidates have two consequences that
the [report](report.md) asks to be reconsidered (N1, N2). They are not replaced here.

## Algorithm

1. If D is not eligible (early close): `INELIGIBLE`.
2. Build the current representation from the layer 1 record of (D, T). If the anchor or a feature required by the
   model is unavailable: `UNKNOWN`. No fallback to a smaller model.
3. If `abs(H(D)) < 40`: `UNKNOWN WARMUP`.
4. Candidate clocks: all (d, c) with d in H(D), `abs(c − T) ≤ 15`, pool features available, and both sides'
   15, 30, 60 and 120-minute labels COMPLETE.
5. If fewer than k_min dates have a candidate clock: `UNKNOWN INSUFFICIENT_SUPPORTED_DATES`.
6. Estimate each feature scale from H(D) ([representation](feature-representation-and-scaling.md)). A zero scale:
   `UNKNOWN SCALE_DEGENERATE`.
7. For each candidate clock compute the total distance and the market distance. Drop clocks with market distance above
   τ (REF has no market features, so drops none).
8. Within each date keep the closest remaining clock; rank dates; if fewer than k_min dates remain:
   `UNKNOWN INSUFFICIENT_COMPARABLE_DATES`. Otherwise take the first k
   ([matching contract](historical-matching-contract.md)).
9. For each side and horizon, take the k values y and compute the quantiles. The **same k identities** serve both sides
   and all horizons.
10. Check monotonicity. A violation is `ERROR`, never repaired.
11. Convert to current points: `points = (bp × S_now) / 10000`.

## What is causal

| Input | From |
|---|---|
| current features | layer 1 of (D, T): data up to T |
| scales | layer 1 of sessions before D |
| label support flags and label values | layer 2 of sessions before D |
| never | any label of D, any later session, file hashes, option prices, trade results |

Labels enter only as a yes/no support flag (step 4) and, after the neighbours are fixed, as the values of step 9.
