# E023 — Final Integrity Adjudication Record

Ruled by the user, 2026-12-07 ("E023 Final Integrity Adjudication", **Option B**), on the
[Pre-closing Integrity Review](E023-pre-closing-integrity-review.md), which is accepted.

**Timing: POST-OUTCOME HUMAN ADJUDICATION.** This is not a pre-registered exception.

This record changes the **formal eligibility** of evidence. It does not change the frozen design, any run record, any score
output or the original [Final Research Review](../phase3/E023-final-research-review.md). Nothing was rerun or rescored.
Where an earlier E023 document states a G1 status, an E4 result or a non-Base conclusion differently, **this record
governs**.

## 1. EPD-1 — Execution Protocol Deviation (registered)

| | |
|---|---|
| Frozen Design Requirement | each pricing scenario may run separately; consistency is verified by checking historical entry identity. **Met** |
| Execution Authorization Requirement | Base decides the complete entry identity; non-Base scenarios must not run entry scoring again. **Violated** |
| Affected runs | the 9 non-Base candidate runs: v26, v27, v28 × a0.6-b0.6, a0.6-b1.0, a1.0-b0.6 |
| Discovery | before any candidate economic result was read |
| Failure | it was not put to the user under the STOP rule; the runs continued; an unconditional G1 PASS was then reported. **A research execution management error** (the executor's) |

**Observed Entry Identity Consistency** was verified: all 12 runs show the same entries as the Phase 1 manifest.
**Enforced Frozen Entry Identity** was **not** implemented. Trade-by-trade equality must not be described as compliance with
the execution protocol.

## 2. G1 final status

**G1 — PARTIAL ACCEPTANCE. BASE EVIDENCE RETAINED. NON-BASE EVIDENCE NON-COMPLIANT.**

E023 is not ruled INVALID. An unconditional G1 PASS is not approved.

## 3. Formal evidence eligibility

| Evidence | Eligibility |
|---|---|
| v26, v27, v28 in a1.0-b1.0 (Base): 3 runs | **FORMAL** |
| v26, v27, v28 in the three other cells: 9 runs | **NON-COMPLIANT — EPD-1. EXPLORATORY ONLY** (kept with their hashes and score outputs) |
| v3 and v25 archived records, all cells | unchanged (EPD-1 concerns the candidate runs) |
| Every candidate comparison in a non-Base cell (paired differences, R1–R8, metrics, exit transitions, exit-pricing check) | EXPLORATORY ONLY |

**E4 Pricing Robustness, all eight comparisons: NOT ASSESSABLE — INSUFFICIENT COMPLIANT SCENARIOS.** The stored `met`
values and cell counts in `score-result.json` count neither as a formal pass nor as a formal failure. The pricing
robustness evidence is withdrawn.

Withdrawal changes no label: for v26 vs v25 (the primary), Base E1 already fails, so **NO HISTORICAL ECONOMIC ADVANTAGE**
stands. The same holds for v27 and v28 vs v25. This does not excuse the deviation.

## 4. Final candidate decisions (compliant Base evidence)

| | v26 (Arm B, primary) | v27 (Arm C) | v28 (Arm D) |
|---|---|---|---|
| Practical Trading Suitability | PASS | PASS | PASS |
| Risk Acceptability | RISK CONCERN | RISK CONCERN | RISK CONCERN |
| Historical Economic Advantage | NO | NO | NO |
| Adoption | Development: NOT ADOPTED | Development: NOT ADOPTED | Experimental Common Foundation: NOT ADOPTED |
| Status | RESEARCHED — NOT ADOPTED | RESEARCHED — NOT ADOPTED | RESEARCHED — NOT ADOPTED |

Not obtaining a historical economic advantage is **not** proof of a statistical economic disadvantage. The bootstrap
intervals (descriptive, daily difference vs v25, Base) all cross zero: v26 [−11.13, +9.48], v27 [−9.36, +7.93],
v28 [−10.25, +7.09]. Against v3 the stored label stays MIXED ECONOMIC EVIDENCE (E1 met, E2 not met), which is not an
advantage.

Sample limits: 146 reused days; VIX low 8 and high 1 trade (v26); v27 / v28 trade counts below the E5 range; the v27 vs v26
reference reach is one day.

## 5. v28 risk benchmark

Cumulative risk is judged against **v25 (Development Baseline)** and **v3 (Official Baseline)**: RISK CONCERN against both.
v28 vs v27 being acceptable (Base combined) evaluates only the adjacent exit-policy change and cannot replace the
cumulative judgment. The user fixed this reading **after** the economic results existed.
