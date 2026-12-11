# IR011 S2 — Sequential decision engine

**Status: READY_FOR_REVIEW — synthetic implementation and verification only**

## Registered identity and boundary

S2 implements registered protocol `IRACS-SEQDECISION-0.1`, revision 1. The seven normative core documents remain unchanged. Protocol core hash: `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967`. Registration record hash: `1669a2fa5b40e46e9b78845c715f9ef77b48074ef0ce4933ac83c227daa6df6c`.

All S2 execution inputs are invented synthetic data. No historical artifacts or outcomes were accessed. The engine has no historical data adapters, separates outcome-blind policy decisions from outcome evaluation, seals decisions before labels are joined, and validates the registered receipt and configuration. Package C findings and limitations are unchanged. DELAY5 and configuration robustness remain `NOT_ASSESSABLE`. No later stage has started.

## Implementation

- `src/python/iracs/seqdecision_inputs.py`: exact-decimal predictor and geometry adapters, state taxonomy, and full selected-path identities.
- `src/python/iracs/seqdecision_policy.py`: reusable registered 26-variant engine, exact integer gates, independent side admissibility, P0–P4 policies, persistence, evolution descriptors, and C1/C2 conflict handling.
- `src/python/iracs/seqdecision_evaluation.py`: sealed decision/outcome join, SAFE/UNSAFE/UNKNOWN labels, estimands and bounds, registered comparisons, support floors, guard checks, and verdict rules.
- `src/python/iracs/seqdecision_resampler.py`: `IRACS-JDMB-1`, exact rejection sampling, all 10,000 retained draws, registered ranks, and undefined-draw handling.
- `src/python/iracs/seqdecision_protocol.py` and `seqdecision_config.py`: registration, receipt, and frozen S2 configuration validation.
- `src/python/iracs/seqdecision_engine.py`: synthetic-only orchestration, structural preflight, decision seal, primary and secondary outputs, availability decomposition, and non-executable hindsight diagnostic.

## Repair 001 findings and corrections

1. Removed the whole-session future-quantile scan from the causal path. Artifact-level exact-quantile capability is separate from a clock-level missing quantile; missing clock state retains registered WAIT behavior. A later unavailable quantile does not invalidate an earlier valid entry.
2. Corrected paired point estimates to apply unknown outcomes in policy role A and comparator role B under the adverse and favourable treatments. Structural `NOT_EVALUABLE` now remains distinct and propagates to affected comparisons.
3. Added fixed-entry-clock P1 support and outcome-free unsupported/common-support decomposition with counts, shares, coverage, SEY, and UEY.
4. Completed per-variant P4 forecast, geometry, ADR, and NSLR diagnostics; used exact cross-products for sign attribution and retained full historical path identities and continuity.
5. Normalized nested decision-record keys before sealing. Python integer map keys otherwise had a different sort order from their published JSON string keys, so a recomputed seal did not match the published record bytes.
6. The independent verifier now recomputes the decision seal, date-level estimands, and paired adverse/favourable point estimates; it checks all primary, block-10, and secondary inventories and draw counts and rejects corrupted records.

No registered scientific rule or one of the seven frozen core documents changed.

## Verification

Approved native Windows Python 3.12 venv: `C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2`.

- Targeted repair tests: 6 passed.
- Complete S2 suite: 29 passed, including independent reference resampler parity and a production-format synthetic end-to-end run with publication and separate-process verification.
- Relevant foundation regressions: 16 run, 2 skipped by existing platform guards.
- The synthetic end-to-end run contains 12 invented dates, 312 decisions, 5 primary comparisons, 5 block-10 sensitivities, 38 secondary comparisons, and 10,000 draws per estimable comparison.
- Independent verification recomputed 26 date-level estimand groups and 48 paired point-estimate outputs and verified the decision seal. Result identity: `8c0b18951ce32011bcf4651eae19de4f585f921f90635d35c05ce6c2546d0094`. Decision seal: `034488e41a7394630ccd78c5a68950ab6aafa0a125b318dd7e91d3e113a941aa`.

## Traceability and limits

The clause-level matrix contains 122 normative clause IDs. It explicitly verifies 8 clause-to-function-and-test mappings; 114 remain unverified. Of 57 clauses classified as inference-related, independent implementation/test evidence is mapped for 1. The remaining clauses are not claimed as conformant by category-based inference. See `traceability-matrix.json` and its SHA-256 sidecar. The prior matrix is retained at `evidence/repair-001/prior-traceability-matrix.json`.

The original S2 evidence is preserved unchanged. Corrected synthetic output, receipt, manifest, and separate-process verification are published in `evidence/repair-001/`; `evidence/repair-001/supersession-record.md` identifies the prior and replacement result identities and scope.

The registered owner guard rule remains intact: REF and REF-ALL are not presumed ADEQUATE; UNRESOLVED and NOT_RECORDED remain distinct. S2 remains `READY_FOR_REVIEW`. This work does not authorize or start S3, S4, IR012, backtesting, repricing, matching, or historical scoring.

## Repair 002-A (2026-12-11)

The bounded owner-approved repairs R3-R9 are implemented and eight targeted synthetic tests pass. The owner clarification directions were found compatible with the frozen clauses; no core document or scientific predicate changed. Structural `NOT_EVALUABLE`, exact rational decisions, all P4 diagnostics, strict ADEQUATE guard configuration, registered stream checks, side-stream reuse, favourable PASS-tail reason diagnosis, and comparison-registry validation are covered. Full experiment and full regression verification remain explicitly deferred to Repair 002-B. S2 remains open. [Repair 002-A report](repair-002-A/report.md), [targeted evidence](repair-002-A/evidence/).
