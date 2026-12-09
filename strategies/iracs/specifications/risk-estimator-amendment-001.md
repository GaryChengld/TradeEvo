# Risk estimator, amendment 001

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

2026-12-08. Applies the IR005 review (IRD075–IRD085) to the
[IR005 documents](../research/IR005-risk-estimation-model-design/README.md), which are not edited; this page takes
precedence. Marks: **[O]** owner decision, **[P]** proposal to complete it.

## Versions

| Item | Was | Now |
|---|---|---|
| Estimator | IRACS-ESTIMATOR-0.1 | **IRACS-ESTIMATOR-0.2** |
| Models | IRACS-MODELS-0.1 | **IRACS-MODELS-0.2** (REF-ALL) |
| Representation and scaling | IRACS-REPRESENTATION-0.1 | **IRACS-REPRESENTATION-0.2** (zero scale) |
| Prediction record | IRACS-PREDICTION-0.1 | **IRACS-PREDICTION-0.2** |

## N1: pool and neighbours (provisional)

| Parameter | Value |
|---|---|
| minimum supported pool | **60 dates** with an eligible candidate clock (features and complete primary labels), counted **before** the distance limit |
| minimum comparable dates | **30** (after the distance limit) |
| neighbours | the **30** closest comparable dates |
| clocks per date, window, history, weight | 1; ±15 minutes; expanding; equal |

**[O]** Same dates and clocks for both sides, all horizons and all quantiles. No same-day labels. No relaxation.

**[P]** The 40-session warm-up of IR005 can no longer bind, because 60 supported dates need at least 60 sessions; the
`WARMUP` reason is retired and `INSUFFICIENT_SUPPORTED_DATES` covers it. Census configurations A and C use minimum
comparable = their k (40). From documented counts (three early sessions without VIX), R0–R2 can be evaluated on at most
85 sessions under these values.

## N2: quantile rank

**[O]** `rank = (p·(n+1) + 99) // 100`, one-based. For n = 30: 16, 25, 28; for n = 40: 21, 33, 37. If `rank > n` the
quantile is **unsupported** (null with a flag), never the largest value. No interpolation. (For p = 90 this needs
n ≥ 9.)

**[O]** `rank / (n+1)` is the coverage of a new value only if it and the n values are exchangeable and continuous.
Matched, serially dependent market dates do not guarantee that. Calibration must be measured. Monotonicity over levels
and horizons is unchanged, since all use ranks of the same paths.

## N3 and N4

**[O]** `MarketDistance ≤ 1.0` stays as a provisional heuristic; `INSUFFICIENT_COMPARABLE_DATES` otherwise; no widening
of window, limit or weights.

**[O]** Equal group weights. Volatility's share falls from 2/3 (R0) to 2/5 (R1) and 2/8 (R2), so an R2–R1 difference
compares complete matching models, not the isolated value of the new inputs. A later controlled sensitivity may hold the
time and base-volatility influence fixed; it is not designed here.

## N5: REF-ALL

**[O]** All eligible prior dates, one clock each, as a long-history diagnostic; actual count reported; same release,
eligibility, label support and quantile rules; not claimed comparable in history or tail precision; shared pool when
comparing references; no fallback.

**[P]** Clock choice as REF: smallest time gap, then earlier clock. It requires the same minimum pool of 60.

## N6: scaling, cap, zero scale

**[O]** Prior-session scales, mean absolute deviation from the historical median, capped L1, cap 3, no small-denominator
trick, no silent feature removal, no new outlier admission rule.

| Historical scale | Current value | Feature distance |
|---|---|---|
| positive | any | `min(abs difference / scale, 3)` |
| zero | equal to the constant | 0 |
| zero | different | **UNKNOWN `OUTSIDE_CONSTANT_SUPPORT`** |

This replaces `SCALE_DEGENERATE`. Every candidate then holds the constant too, because candidates are part of the
scaling population.

**[O]** Also record: uncapped feature and group distances, capped group distances, the largest uncapped feature
distance, each feature's historical range and out-of-range flags. A capped distance does not measure how abnormal a
market is.

## N8 and N9

**[O]** SHARED pool for comparing models, OWN pool for availability; report full, feature-, label- and
estimation-supported and common populations separately; common-pool results are not full-calendar performance.

**[O]** Production history deferred: preferred is a versioned artifact built before each session and read locally by
Java, without current-session labels; designed in IR007/IR008; nothing scheduled.

## Corrections

**A. VIX times.** The prediction record has `requiredVixObservationTime` (T, or T−5 under the delay contract; null for
REF and REF-ALL, which need no current VIX) and `actualVixObservationTime` (null when unavailable). This replaces
`vixObservationTime`. Historical candidates in the SHARED pool still need their own VIX.

**B.** The VIX-only delay stays; SPX anchor and labels are unchanged. It does not test every live data delay.

**C. Parity.** Candidate eligibility, comparability acceptance, selected identities, their order, quantile ranks and
estimate status must be **identical** in Python and Java. A floating-point tolerance applies only to diagnostic numbers
and never excuses a different sample.

**D.** The 15:45 diagnostic mixes path lengths and is never a risk gate.

**E.** The 148 exposed sessions are exploratory. Walk-forward does not remove prior knowledge; positive findings need
independent confirmation.

## Status reasons (replaces the IR005 table)

| Order | Status | Reason |
|---|---|---|
| 1 | INELIGIBLE | `EARLY_CLOSE` |
| 2 | UNKNOWN | `SOURCE_MISSING` |
| 3 | UNKNOWN | `NO_ANCHOR` |
| 4 | UNKNOWN | `FEATURE_UNAVAILABLE` |
| 5 | UNKNOWN | `INSUFFICIENT_SUPPORTED_DATES` |
| 6 | UNKNOWN | `OUTSIDE_CONSTANT_SUPPORT` |
| 7 | UNKNOWN | `INSUFFICIENT_COMPARABLE_DATES` |
| 8 | ERROR | `MONOTONICITY`, `INTEGRITY` |
