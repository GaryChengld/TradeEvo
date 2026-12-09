# Valuation and exit, amendment 001

**PROPOSED — NOT IMPLEMENTED**

2026-12-08. Applies the owner's P5–P7 and the spread-value requirements (IRD043–IRD045, IRD052) to the
[IR003 valuation contract](../research/IR003-pricing-construction/proposed-valuation-contract.md). Marks: **[O]**
owner decision, **[P]** proposal.

## Scenarios

**[O]** Track B Baseline primary; Track B Conservative stress; parameters unchanged; same raw geometry. Neither is a
verified market price. Unfavorable Conservative results are reported; no parameter is chosen to offset them.

| | Baseline | Conservative |
|---|---|---|
| entry credit `C` | `r − 0.025` | `0.8r − 0.05` |
| exit debit `D(m)` | `clamp(m + 0.025, 0, 10)` | `clamp(1.2m + 0.05, 0, 10)` |
| round-trip fee | $2 | $4 |

`r` raw entry credit, `m` raw spread value at the mark.

## Small-credit properties (algebra, not observed frequencies)

Take profit needs `D ≤ 0.30C`; stop needs `D ≥ 2C`.

| Property | Baseline | Conservative |
|---|---|---|
| Scenario credit positive | `r > 0.025` | `r > 0.0625` |
| **Stop already met at an unchanged raw value** (`m = r`, `C > 0`) | `0.025 < r ≤ 0.075` | `0.0625 < r ≤ 0.375` |
| **Target structurally impossible** (even at `m = 0`) | `r < 13/120 ≈ 0.1083` | `r < 13/48 ≈ 0.2708` |

Also, a stop cannot be reached when `C > 5`, because the debit is bounded at 10.

Four different things, recorded separately: **structurally impossible target** (from `r` alone); **unchanged-value
stop condition** (from `r` alone); **simulated stop event** (a mark met the threshold); **market-driven adverse
movement** (SPX moved against the side). No minimum-credit rule is introduced.

## Mark states

**[P]** Consistent with construction:

| State | Condition | Used for triggers |
|---|---|---|
| UNKNOWN | spot or VIX unavailable at that clock | no |
| PRICING_ERROR | a leg threw or returned a non-finite or negative value | no |
| INVALID | unclamped `m < −1e-12` or `m > 10 + 1e-12` | no |
| VALID | `0 ≤ m ≤ 10` | yes |

Entry needs `0 < r < 10` because a trade needs a positive credit; a held spread may legitimately be worth 0 or 10.
The anomaly rule (outside the range) is the same. Scenario clamping of `D` is an intended bound and is flagged, not
treated as an anomaly. Leg values, unclamped and clamped values and the clamp flag are kept for every mark.

## Deadline

- **[O]** Research exit mark: the bar completing 15:45, assumed usable at 15:45. This does not show an order could be
  filled. Production needs a separate liquidation contract before IR013. Delayed-availability sensitivity retained.
- **[O]** Unpriceable deadline: outcome **UNRESOLVED**; no invented, stale or settlement price; no extension; the
  trade stays in every report.
- **[P]** Contractual bounds per spread, in dollars: lowest `(C − 10) × 100 − fee`, highest `C × 100 − fee`.

## Open

A mark missing **before** the deadline can hide a stop or target. The gap count is recorded. Whether such a trade
counts as resolved is not decided (IR012).
