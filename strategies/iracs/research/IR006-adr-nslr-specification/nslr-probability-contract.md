# NSLR probability contract

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.**

Version `IRACS-NSLR-0.1`.

## Estimate

For each selected neighbour i of the underlying estimate, with vector `a`:

```text
Pass_i = for all h in {15, 30, 60, 120}:  mae_i,h × S ≤ a_h × ISD × S_i
NSLR   = (number of passing paths J) / (number of selected paths n)
```

- Exactly the neighbours of the underlying estimate: same dates and clocks, whole paths. No resampling of horizons, no
  product of marginal probabilities, no independence assumption.
- Every selected path is complete by eligibility, so supported paths equal n (30 for the primary models; at least 60 for
  REF-ALL).
- Store J, `n − J`, n, `J / n`, the vector and its version, and the neighbour identities.
- Also store the **marginal pass counts** `m_h` (paths passing horizon h alone); the quantile gate and diagnostics need
  them.
- No admission probability is approved.

## Calibration target

For the evaluated candidate j, from **its own** future path and **its own** distance:

```text
E_j = for all h:  mae_j,h ≤ a_h × ISD_j
```

The estimate maps earlier paths onto `ISD_j`; the outcome measures today's path against `ISD_j`; both use the same
vector. E_j is not an MR028 fixed-point SLR label, is not measured against any historical candidate's distance, and is
not a stop or profit outcome. It is defined here, before any evaluation.

| Observation | E_j |
|---|---|
| some horizon has `observedMae > a_h × ISD_j` (even if partial) | FALSE |
| all four horizons COMPLETE and within limits | TRUE |
| otherwise | UNKNOWN, never converted |

## Incomplete outcomes without bias

A partial path can prove failure but never success, so keeping partial failures while dropping partial unknowns would
push the observed success rate down.

- **Primary calibration:** only candidates with all four horizons COMPLETE (their partial failures included in the
  exclusion).
- **Always reported beside it:** counts of proven-FALSE partials and of UNKNOWNs, and the bounds
  `TRUE / all ≤ success rate ≤ (TRUE + UNKNOWN) / all` over all candidates with an estimate.
- Brier bounds: each unknown contributes between `min(p², (p−1)²)` and `max(p², (p−1)²)`.

## What n paths can say

| | n = 30 | n = 40 |
|---|---|---|
| step of J/n | 3.33 points | 2.50 points |
| zero failures: one-sided 95% upper bound on the failure probability, `1 − 0.05^(1/n)` | about 9.5% | about 7.2% |

The bound assumes independent, identically distributed Bernoulli trials. Neighbours are selected, and dates are serially
dependent, so it is an illustration, **not** a confidence bound for this estimate. Report J and n, not extra decimals.
`J/n = 1` is not a safe trade.

Keep five things apart: the empirical share; its statistical uncertainty; how comparable the neighbours are; how much
independent information they hold (clustered weeks); and out-of-sample calibration, which only evaluation can show.

## Conservative adjustment: not adopted

Pseudocounts (such as `(J+1)/(n+2)`) or a binomial lower bound are increasing functions of J when n is fixed. A gate
using one is therefore the **same gate** as a different minimum J, and adds no safety by itself. They would matter only
for scores and when n varies (REF-ALL). Nothing is adopted; any such change needs a review decision.
