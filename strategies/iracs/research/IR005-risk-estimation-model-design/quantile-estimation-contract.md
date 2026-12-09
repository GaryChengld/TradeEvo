# Quantile estimation contract

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

## Values

For neighbour j: `y_j = (mae_points_j / S_j) × 10000`, both operands parsed from the exact decimals to binary64. The
n = k values of one side and horizon.

## Rule

Nearest rank, no interpolation:

```text
sort y ascending into v[1..n]
r = (p·n + 99) // 100          integer arithmetic, p in {50, 80, 90}
Q_p = v[r]                     1-based
```

For n = 40: ranks 20, 32, 36. Integer arithmetic avoids `ceil(0.7 × 10)`-type floating-point surprises. No library
quantile function is used in either language.

Current points: `(Q_p × S_now) / 10000`.

## Guarantees

- `0 ≤ Q50 ≤ Q80 ≤ Q90`: ranks of one sorted list, values are nonnegative.
- `Q_p(H15) ≤ Q_p(H30) ≤ Q_p(H60) ≤ Q_p(H120)`: every neighbour path satisfies `mae15 ≤ … ≤ mae120`; dividing by its own
  positive `S_j` keeps the order; and if `a_j ≤ b_j` for all j, each order statistic of a is at most that of b.
- Points keep the same order, since the same positive factor applies.

A failed check means broken inputs: status `ERROR`, no estimate, cause reported.

## What 40 dates can tell

For exchangeable, continuous values, the chance that a new value is at or below the r-th of n sorted values is
`r / (n + 1)`. This is a mathematical property, not an observed result:

| n | rule | P50 | P80 | P90 | values above P90 |
|---|---|---|---|---|---|
| 40 | `ceil(p·n)` (specified) | rank 20, 0.488 | rank 32, 0.780 | rank 36, 0.878 | 4 |
| 40 | `ceil(p·(n+1))` (alternative N2) | rank 21, 0.512 | rank 33, 0.805 | rank 37, 0.902 | 3 |
| 30 | `ceil(p·n)` | rank 15, 0.484 | rank 24, 0.774 | rank 27, 0.871 | 3 |
| 30 | `ceil(p·(n+1))` | rank 16, 0.516 | rank 25, 0.806 | rank 28, 0.903 | 2 |

So the specified rule is expected to sit **below** its stated level even in the ideal case, which for a risk estimate
means understating risk. The alternative formula is `r = (p·(n+1) + 99) // 100`.

Other limits:

- At n = 40 and P90, the coverage of one estimate has a standard deviation of about 0.05.
- P95 would rest on 2 values and P99 on none; neither is offered.
- The neighbours are chosen, not random, and neighbouring dates are serially dependent, so the real uncertainty is
  larger than these figures.
- Many MAE values can be exactly 0, so ties can make observed coverage exceed the nominal level.

## 15:45 diagnostic

`UNTIL_1545` quantiles are reported only when all selected neighbours have a COMPLETE label to 15:45, so that the
sample is the same; otherwise null with the count. Neighbours matched up to 15 minutes away have paths of different
length, so this figure is descriptive only.
