# Proposed risk gate architecture

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Three candidates for IR011. No winner, no threshold, no executable rule, no admission rate.

## A quantile gate is a set of counts

The r-th smallest of n values is at most a exactly when at least r values are at most a. So

```text
ADR_p,h ≤ a_h     ⇔     m_h ≥ r_p = (p·(n+1) + 99) // 100
```

with `m_h` the paths passing horizon h. At n = 30 the proposed limits are:

| Condition | Needs | Failures tolerated |
|---|---|---|
| P90 ADR15 ≤ 0.40 | m15 ≥ 28 | 2 |
| P80 ADR30 ≤ 0.50 | m30 ≥ 25 | 5 |
| P90 ADR60 ≤ 0.80 | m60 ≥ 28 | 2 |
| P90 ADR120 ≤ 1.00 | m120 ≥ 28 | 2 |

This is exact and needs only integers.

## How quantile and joint conditions relate

- A path counted in J passes every horizon, so `J ≤ min m_h`. Hence **`J ≥ J*` implies `m_h ≥ J*` for every h.**
- Failures at different horizons can be different paths, so `J ≥ n − Σ(n − m_h)`. Under gate A that is only
  `J ≥ 30 − (2+5+2+2) = 19`, that is NSLR as low as 0.633. The bound can be attained.

So at n = 30:

| Joint threshold J* | Effect of also requiring the proposed quantile conditions |
|---|---|
| 28 or more | **completely redundant**: gate C equals gate B |
| 25 to 27 | only the P30 condition is redundant; the 15, 60 and 120-minute conditions can bind |
| 19 to 24 | all four can bind |
| below 19 | gate A alone is already stricter than J ≥ J*: the joint threshold adds nothing |

## The three candidates

| | A. Quantile gate | B. Joint NSLR gate | C. Hybrid |
|---|---|---|---|
| Estimates needed | four ADR quantiles (or `m_h`) | J | J and one or more `m_h` |
| Admission condition | all four conditions above | `J ≥ J*` | `J ≥ J*` and a limited tail condition, for example `m120 ≥ k` |
| UNKNOWN | estimate not ESTIMATED: the gate is UNKNOWN, never a pass | same | same |
| Redundancy | none among the four | none | tail condition redundant when its required count ≤ J* at the same limit |
| Tail behaviour | up to 2–5 paths per horizon may fail by any amount | up to `n − J*` paths may fail by any amount | extra control only at the chosen horizon |
| Joint behaviour | does not control how often a path fails somewhere | controls it directly | controls it |
| Sample limits | rests on 3 values beyond P90 | one count in steps of 1/30 | both |
| Relation to premium stop | none direct | none direct | none direct |
| Complexity | four comparisons | one | two or more, more parameters to justify |

None of the three limits how **large** a failure is. A magnitude condition would rest on the one or two most extreme
neighbours and would be unstable; none is proposed.

For a hybrid to mean something, its tail condition must require more than J* does: a count above J* at one horizon, or
a limit tighter than the vector's.

## Directions

PCS and CCS each get their own distance, credit, ADR, J and states, from the **same** neighbour identities.

- **Acceptability** is judged per side against fixed conditions. A lower-risk side need not be acceptable.
- **Preference** between two acceptable sides is a separate question. No trade is chosen merely because one side has a
  higher NSLR, and no tie-break or minimum difference is set. Both are IR011 decisions.

## Credit economics (kept separate)

| State | Question |
|---|---|
| geometry VALID | does the spread exist |
| scenario FEASIBLE | is the adjusted credit inside (0, 10) |
| economically attractive | **not defined**; no minimum credit is approved |
| risk gate | is the underlying likely to stay within the limits |

With raw net credit `r`: Baseline entry credit is `r − 0.025`, Conservative `0.8r − 0.05`. The target is a debit of at
most 30% of the scenario credit (70% kept); the stop is a debit of at least twice it.

| Structural property (algebra) | Baseline | Conservative |
|---|---|---|
| stop already met at an unchanged value | `0.025 < r ≤ 0.075` | `0.0625 < r ≤ 0.375` |
| target impossible even at a zero mark | `r < 0.108` | `r < 0.271` |

A risk gate uses no credit, and ADR is not a substitute for the actual net credit. With small credits the Conservative
scenario can meet the stop at an unchanged value or make the target impossible
([valuation amendment 001](../../specifications/valuation-amendment-001.md)), whatever NSLR says. IR011 and IR012 must
record raw, Baseline and Conservative credit and the two structural flags with every candidate.
