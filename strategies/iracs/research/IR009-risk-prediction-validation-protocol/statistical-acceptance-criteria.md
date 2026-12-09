# Statistical acceptance criteria

**PROPOSED — to be frozen before any outcome is opened.** Values marked **[P]** are proposals; the owner may change them now, never after outcomes are seen. Technical feasibility (the IR009-S01 census) satisfies none of these criteria.

## 1. Quantities

For each primary comparison C1–C3 (see the [protocol](validation-protocol.md)): `θ` (primary, bp), `θ_pts` (points), `LB` and `UB` the one-sided 98.33 % lower and upper block-bootstrap bounds on `θ` (Bonferroni over three comparisons, block length 5), `θ_J` and `θ_O` the same estimate on July–September and October–November, `θ_ALL` on the all-model common population, `LB10` the lower bound with block length 10. Practical threshold `δ = 0.02` **[P]**: a 2 % average reduction in pinball loss. It is a judgment, not an estimate; with roughly 15 independent blocks an interval narrow enough to confirm a 2 % effect is unlikely, which is accepted.

## 2. Model-level calibration status

Per model, per level (P80, P90), using the equal-date inclusive coverage `C` pooled over the eight side × horizon cells, with a 95 % block-bootstrap interval `[C_lo, C_hi]`. Nominal value `ν` = 0.806 (P80) and 0.903 (P90) at n = 30. The nominal value is a reference, not a guarantee.

| Status | Condition |
|---|---|
| UNDERSTATED | `C_hi < ν − 0.05` (risk understated, statistically confirmed) |
| SUSPECTED | `C < ν − 0.05`, but not confirmed |
| ADEQUATE | otherwise |
| OVERSTATED (informational) | `C_lo > ν + 0.05`; conservative, not a failure |

Report strict and inclusive coverage, exceedance magnitude and horizon detail beside the status. UNDERSTATED at P90 blocks PASS for that model.

## 3. Verdict per primary comparison

Evaluated in this order; the first matching row applies.

| Order | Verdict | Condition |
|---|---|---|
| 1 | **INCONCLUSIVE** (INSUFFICIENT_SUPPORT) | fewer than 60 counted dates, or fewer than 20 in either July–September or October–November |
| 2 | **INCONCLUSIVE** (DEGENERATE_REFERENCE) | any reference cell scale `Λ_g = 0` |
| 3 | **FAIL** (HARM) | `UB < 0`: A is credibly worse than B |
| 4 | **PASS** | all of P1–P6 below |
| 5 | **FAIL** (NO PRACTICAL BENEFIT) | `UB < δ`: a practical improvement is excluded |
| 6 | **INCONCLUSIVE** | otherwise, including any PASS blocked by a failed guard |

PASS requires all of:

- **P1 Statistical**: `LB > 0`.
- **P2 Practical**: `θ ≥ δ`.
- **P3 Units**: `θ_pts > 0`.
- **P4 Stability**: `θ_J > 0` and `θ_O > 0` (no single-period result).
- **P5 Robustness**: `θ_ALL > 0` and `LB10 > 0`.
- **P6 Tail guard**: model A is not UNDERSTATED at P90, and its P90 equal-date inclusive coverage is not more than 0.03 below B's.

A PASS means: a practical, statistically supported reduction in quantile loss on the common supported population, in this development-exposed sample. It does not mean independent confirmation, trade value, or usefulness outside the supported clocks.

## 4. Reported without a verdict

C4 (REF vs REF-ALL), coverage by side, horizon and level, exceedance magnitude, directional separation (agreement rate with ties excluded and an unadjusted 95 % interval), P50 behaviour, sensitivities S1–S5, opening-history cohorts by period, point-unit results, availability by model and period. A sensitivity result can only add the label CONFIGURATION-SENSITIVE or CONFIGURATION-ROBUST to a primary verdict. It cannot change one. The DELAY5 run is a separately identified research condition, with its own support check before outcomes are opened.

## 5. Stop conditions for IR010

Stop and preserve evidence on any of: a read of a current-session outcome before its DECIDE seals; evaluator or estimator access outside its role; a change of calendar, source hash, configuration or protocol hash; a release-chain or receipt inconsistency; a Python/Java operational disagreement; monotonicity or ordering failure (`ERROR`); an unexplained ERROR state; a supported-date count below the §3 floor discovered at run time; a leaked realized value in any estimator input digest.

## 6. Disposition of results

Record every verdict, including FAIL and INCONCLUSIVE, with the preserved populations, counts and intervals. No rerun with altered parameters, subsets or windows to rescue a result. Further analyses are new, labelled exploratory and cite this protocol. Everything remains development-exposed (the 148 dates were seen by earlier research and R1 inputs followed MR028 findings). The study can reject a model; it cannot independently confirm one.
