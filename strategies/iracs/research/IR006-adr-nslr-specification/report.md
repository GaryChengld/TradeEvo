# IR006 report: ADR and NSLR specification

**PROPOSED — NOT IMPLEMENTED. NOT EMPIRICALLY VALIDATED.** 2026-12-08. Evidence IDs: [register](evidence-register.md).

## Summary

Earlier paths are mapped to today's SPX level and divided by today's strike distance. NSLR is the share of the selected
paths that stay within all four limits at once. The underlying estimate needs no pricing; only the denominator does.

Four findings matter for later decisions:

1. **Exact arithmetic is required for pass/fail.** The floating chain misjudges exact equalities (V01).
2. **A quantile gate is a set of path counts.** At 30 paths the proposed limits mean: at most 2, 5, 2 and 2 failures.
   Alone they allow a joint pass share as low as 19/30; with a joint threshold of 28/30 or more they add nothing (V02).
3. **The limits stop at 120 minutes** while a position can run to 15:45. NSLR is not holding-period risk.
4. **ADR evaluation is largely the underlying evaluation re-weighted**, so it is not a second confirmation; NSLR also
   responds to volatility through the strike, even for the time-only reference.

## Definitions

| Item | Where |
|---|---|
| mapped and own-candidate ADR, exact test, pricing dependence | [normalization contract](adr-normalization-contract.md) |
| limit vector `IRACS-RLV-0.1` and its reading | [limit vectors](proposed-risk-limit-vectors.md) |
| NSLR, calibration target, incomplete outcomes, uncertainty | [probability contract](nslr-probability-contract.md) |
| quantile, joint and hybrid gates; directions; credit | [gate architecture](proposed-risk-gate-architecture.md) |
| record | [output schema](normalized-risk-output-schema.md) |
| evaluation, synthetic examples, parity | [validation requirements](proposed-validation-requirements.md) |

## Owner decisions applied

Mapped ADR as the primary entry representation; own-candidate ADR kept as a diagnostic; limits 0.40/0.50/0.80/1.00 as
unfrozen hypotheses; same joint paths; no admission probability; estimator amendment 001 (pool 60, 30 neighbours,
rank `ceil(p·(n+1))`).

## Proposals for review

| ID | Proposal | Recommendation |
|---|---|---|
| T1 | Decide pass/fail by exact decimal products | adopt |
| T2 | State any future gate as integer counts, not probabilities with decimals | adopt |
| T3 | Store marginal pass counts beside J | adopt |
| T4 | Calibrate on complete outcomes only, with bounds always shown | adopt |
| T5 | Brier reference: REF and REF-ALL on the same candidate distance | adopt |
| T6 | No probability smoothing or confidence gate | keep out unless a review asks |

## Open design decisions

| ID | Question | When |
|---|---|---|
| T7 | Which gate, and its J* or counts | IR011 |
| T8 | Directional preference and tie-break | IR011 |
| T9 | Anything for the uncovered time after 120 minutes | IR011 |
| T10 | Minimum credit and use of the structural flags | IR011/IR012 |
| T11 | Maximum premium deviation (still open from IR003); it changes the distance and so ADR | before IR012 |
| T12 | Under the VIX delay sensitivity, whether construction also uses the delayed VIX | IR009 protocol |
| T13 | Pool ≥ 60, 30 neighbours and distance limit 1.0 stay provisional | after IR009-S01 |

## Limits

- About 30 paths: steps of 3.3 points, and zero failures still compatible with roughly 9.5% even in the ideal case (V03).
- Nothing is calibrated; no value of NSLR or ADR has been computed from history.
- Strikes are simulated, from a model calibrated later than most dates (V04).
- At most about 85 evaluable sessions, all previously exposed (V06). Findings would be exploratory.

## Implementation blockers

None for IR007. Before any value can be produced: data validator, layer 1 and 2 builders, estimator, premium selector
and pricing bridge, exact-decimal transformation, writer and fixtures.

## Registered, not run

IR009-S01, Estimator Support and Feasibility Census: **PLANNED — NOT AUTHORIZED FOR EXECUTION**
([task list](../../task-list.md)).

## Standing reminder

Track B's 62 files in `C:\Workspaces\TradeEvo-track-b` are still uncommitted. Preservation is not complete (IRD089).
