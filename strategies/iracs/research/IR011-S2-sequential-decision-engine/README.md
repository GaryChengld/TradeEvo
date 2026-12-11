# IR011 S2 — Sequential decision engine

**Status: CLOSED (2026-12-11) — synthetic implementation and verification only. See the [closure record](s2-closure-record.md). S3 is not authorized.**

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

## Repair 002-B (2026-12-11)

Independent verification, traceability and final synthetic evidence. Status: REPAIR_002_B_READY_FOR_REVIEW. S2 stays open; the delta conformance audit and S3 are not started.

- **Independent verifier** (`tests/verify_ir011_synthetic_result.py`, schema `-RESULT-2`) imports no `iracs` module, reads the registered inventory and constants from the frozen documents, and recomputes the decision seal, joins, support populations, availability decompositions, stream identities, side-restricted index sequences, estimands, paired points, interval endpoints and ranks, floors, guards, verdicts, block-10 flags and monthly populations. It lists what it does not recompute. 19 corruption tests cover the Audit 001 counterexamples.
- **Final synthetic experiment:** a 28-date, three-month fixture (evaluable P4 branch, 728 decisions, 58 comparisons, all 10,000 draws kept) and a 12-date fixture (structural NOT_EVALUABLE P4 branch, 312 decisions, 53 comparison entries). Both pass independent verification in a separate process. Main result `8c2ddbca0aa1b8005b1820f4bb4843ee39a943d73b01b5baaba0e424afb79dfb`, decision seal `62f57505f1a76f5ba9cbdd057395b2802fce2e95bb0c0a816b234b37a851046a`; small result `4c9fcb822f0265555cbad27a6cbd33032985c7c5b9dfa5be964a292997597b2a`, decision seal `17693b5b367a9ccb78c0c9a346d231e00f584af22359391b61932ebf7ec5e465`.
- **Traceability:** a 181-unit matrix with AST-verified function and test references. 160 CONFORMANT, 8 PARTIALLY_VERIFIED, 0 NONCONFORMANT, 1 UNVERIFIED, 12 deferred (Audit 001: 126, 35, 7, 1, 12). Not 100% by design; see the remaining gaps record.
- **Tests:** 13 R10 unit tests, 22 corruption and designed-verdict tests and 6 end-to-end tests pass (41 new). `test_ir011_s2.py` 35 pass. Foundation regression: 16 run, 2 skipped by existing platform guards.
- A newly found Low finding (AF-14, secondary failure-reason order) was fixed. No protocol deviation; no core document changed.

[Report](repair-002-B/report.md), [supersession record](repair-002-B/supersession-record.md), [remaining gaps](repair-002-B/remaining-gaps-and-deferrals.md), [matrix](repair-002-B/clause-matrix-002-B.md), [evidence](repair-002-B/evidence/).

## Delta audit 001 and final SM-16 verification (2026-12-11)

Codex ran an independent delta audit of the pinned implementation `4ebc55d0fcbe89be306d6f04b58e2e9b845d57de`. It accepted SV-01 to SV-23 as CONFORMANT, upgraded SD-SCO-3 to CONFORMANT and kept SM-16 PARTIALLY_VERIFIED as the only S2 evidence blocker. The six audit deliverables are published unchanged under `delta-audit-001/`.

A bounded synthetic supplement then exercised SM-16 end to end. On an invented 60-date PCMP5 fixture the production run reported BLOCK_SENSITIVE: block 5 PASS (UB dUEY adverse -7/60), block 10 INCONCLUSIVE (PRECISION, UB 0). The primary verdict stayed PASS. The independent verifier and reference resampler recomputed both streams, intervals, verdicts and the flag. No production code, protocol or earlier evidence changed. Recommended disposition: SM-16 CONFORMANT for the S2 synthetic implementation, subject to the listed limits. Status FINAL_S2_VERIFICATION_READY_FOR_REVIEW; S2 is not closed and S3 is not authorized.

[Audit report](delta-audit-001/final-audit-report.md), [remaining findings](delta-audit-001/remaining-findings.md), [SM-16 report](delta-audit-001/sm16-verification/report.md), [clause supplement](delta-audit-001/sm16-verification/clause-matrix-supplement.json).

## Formal closure (2026-12-11)

Owner closed IR011-S2 after accepting the final review, Delta Audit 001 and the SM-16 verification. Accepted implementation `4ebc55d0fcbe89be306d6f04b58e2e9b845d57de`. Final dispositions: 162 CONFORMANT, 6 PARTIALLY_VERIFIED, 0 NONCONFORMANT, 1 UNVERIFIED, 12 DEFERRED (181). Later-stage gaps (SD-SCO-2, SM-19, VT-2, VT-5a), the 12 deferrals and the S4 completeness requirements stay binding; S3 prerequisites are carried forward. No historical scoring authorization exists. [Closure record](s2-closure-record.md).

## Next stage (2026-12-11)

S3-A preparation is published under `research/IR011-S3-historical-support-census/preparation/`. S2 stays CLOSED. [S3-A README](../IR011-S3-historical-support-census/preparation/README.md).
