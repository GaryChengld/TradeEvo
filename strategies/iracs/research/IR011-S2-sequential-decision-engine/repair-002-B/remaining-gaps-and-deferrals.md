# S2 Repair 002-B remaining gaps and deferrals

Source of truth: `clause-matrix-002-B.json` (181 units). The reasons below are copied from its `remaining_gap` fields.

## Remaining nonconformities

None. The seven NONCONFORMANT Audit 001 units (SD-EVO-1, SD-EVO-3, SD-EVO-5, SM-20, CR-V5, SV-17, SV-21) now carry executable and independent evidence and are CONFORMANT.

## Open units (not CONFORMANT, not deferred)

| Unit | Disposition | Why it stays open |
|---|---|---|
| PRM-GATE | UNVERIFIED | SD-GATE-5 cites `PRM-GATE-*`, which the frozen parameter register does not define. A frozen document cannot be edited without an amendment (AF-12). |
| PRM-SAFEN | PARTIALLY_VERIFIED | The code follows the comparison registry (floor applies to A). The frozen parameter register says "per policy". Text inconsistency (AF-12). |
| SD-GATE-6 | PARTIALLY_VERIFIED | The owner direction limits the clause to its n = 30 example. The frozen wording still says "for every n", which Audit 001 showed false for small n (AF-12). |
| SD-SCO-2 | PARTIALLY_VERIFIED | Real-artifact schema compatibility cannot be shown with synthetic data; it belongs to the S3 structural preflight. |
| SD-SCO-3 | PARTIALLY_VERIFIED | Exclusion of R1/R2 is coded but no assertion exercises it. Not addressed in 002-B. |
| SM-16 | PARTIALLY_VERIFIED | The block-10 pass runs and is verified for every primary comparison, but no fixture produced a `BLOCK_SENSITIVE` case, so that branch is unexercised. |
| SM-19 | PARTIALLY_VERIFIED | Layers 1 to 3 and acyclicity are verified. Binding matrix and implementation commit into a receipt belongs to S3/S4. |
| VT-2 | PARTIALLY_VERIFIED | The matrix is now function-level and AST-verified, but 100% completeness is an S4 authorization condition and is not met. |
| VT-5a | PARTIALLY_VERIFIED | Receipt binding of matrix and commit belongs to later receipts. The verifier is code-independent of `iracs` but was authored in the same repair series as the engine. |

## Registered deferrals (12 units, `DEFERRED_TO_AUTHORIZED_LATER_STAGE`)

PRM-MISS, PRM-NCONF, VR-3b, CR-T, VT-3, VT-4, VT-5b, VT-5d, CP-1, CP-2, CP-3, CP-4. Each belongs to S3, S4 or S5 as registered in the confirmation plan and the verification document. None is claimed by this repair.

## Independent-verifier limits (reported in every verifier summary under `checks_not_performed`)

- Policy decisions are not recomputed from predictor states (no P0-P4 re-implementation). Retained evidence: Audit 001 probe A-POL (thousands of independent entries), plus the verifier's structural invariants on sealed traces (first admissible clock, conflict rule, registered tie-break, entry side admissible).
- P4 descriptor values and taxonomy classification are not recomputed by the verifier. Descriptor signs are covered by the R10 integer cross-product test; taxonomy by the existing taxonomy test and the state-count recomputation from the inputs export.
- Side-restricted V03/V06 decisions are not recomputed (identity, side constraint, outcomes, statistics and draw reuse are). Retained evidence: Audit 001 probe A-SIDE.

## Coverage limits of the synthetic fixtures

- Every primary verdict in the two end-to-end fixtures is INCONCLUSIVE or NOT_EVALUABLE. PASS, FAIL and both INCONCLUSIVE reasons (PRECISION, UNKNOWN_OUTCOME_SENSITIVITY) plus the GUARD reason are reproduced by designed 80-date rows, compared field for field between production and the independent recomputation (`TestRepair002BVerdictBranches`), not by the end-to-end fixtures.
- No fixture yields a `BLOCK_SENSITIVE` primary comparison.
- Guards use the registered documented statuses (R0 ADEQUATE, REF UNRESOLVED, REF-ALL NOT_RECORDED). Comparisons that involve REF or REF-ALL therefore remain INCONCLUSIVE with reason GUARD in every fixture, by design.

## Findings made during 002-B

- **AF-14 (Low, fixed).** Secondary comparisons reported failure reasons in an order that differed from the registry table. The evaluator now lists failures in registry order (GUARD, DEGENERATE, INSUFFICIENT_SUPPORT), takes `reason` as the first, and records all in `all_failures`. A test checks every secondary result of both fixtures.
- **Reporting note (not a conformance defect).** `structural_not_evaluable_reporting.affected_comparison_ids` lists a primary comparison identifier twice, once for the full-calendar run and once for the block-10 sensitivity run. Primary `all_failures` can repeat INSUFFICIENT_SUPPORT once per policy. The independent verifier reproduces both exactly.

## Protocol deviations

None. No core document, registration, scientific predicate, floor, margin, draw count, block length or policy variant changed. No historical artifact, outcome, scoring, matching, repricing or backtest was touched.
