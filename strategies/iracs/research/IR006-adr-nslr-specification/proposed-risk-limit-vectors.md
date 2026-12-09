# Proposed risk limit vectors

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.** Not frozen for trading.

## `IRACS-RLV-0.1`

| Horizon | Limit a | Quantile level (quantile gate) | Underlying reading | Strike proximity at the limit |
|---|---|---|---|---|
| 15 min | 0.40 | P90 | worst adverse move uses at most 40% of the starting distance | 60% of the distance remains |
| 30 min | 0.50 | P80 | at most half | half remains |
| 60 min | 0.80 | P90 | at most 80% | 20% remains |
| 120 min | 1.00 | P90 | may reach the short strike, not pass it | none remains |

These are the owner's research hypotheses. No horizon or limit is added.

## Reading ADR

| ADR | Meaning |
|---|---|
| 0 | no bar low (PCS) or high (CCS) went beyond the anchor in the adverse direction |
| < 1 | the short strike was not reached within the horizon |
| 1 | the worst point reached the short strike |
| > 1 | SPX went beyond it |

- **A 120-minute limit of 1.00 is not a no-touch guarantee.** It allows touching, and a quantile or probability
  condition allows some paths to go beyond.
- **ADR below 1 does not mean the stop was avoided.** The stop is a debit of twice the credit, a small amount of premium
  that a move toward the strike, a rise in volatility or the valuation assumptions can produce well before the strike.
  Conversely ADR says nothing about when, or whether, the profit target is reached.

## Holding period not covered

The limits end 120 minutes after entry. A position may be held until 15:45: that leaves 3 h 45 min uncovered for a
10:00 entry and 1 h 50 min for an 11:55 entry. NSLR is **not** the risk over the holding period. The 15:45 figure stays
diagnostic and is never a gate.

## Which limits can bind

Because every path has `ADR15 ≤ ADR30 ≤ ADR60 ≤ ADR120`, a shorter-horizon limit that is **not smaller** than a longer
one would be implied by it. The proposed limits rise strictly, so none is implied and each can fail on its own.
