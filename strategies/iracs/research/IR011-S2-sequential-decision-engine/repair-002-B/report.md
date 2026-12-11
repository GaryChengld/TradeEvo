# IR011-S2 Repair 002-B: independent verification, traceability and final evidence

**Status: REPAIR_002_B_READY_FOR_REVIEW** (S2 stays open; this is not S2 closure, the delta conformance audit or S3 authorization)  
**Starting commit:** `f1d7cd5652ea2fe559ba1e88c8745b74331ccb32`  
**Registered protocol commit:** `75bf96dd2ed1afecad98c55992ed4686c6cefa3a`  
**Core hash (unchanged):** `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967`

All inputs are invented. No historical artifact, outcome, scoring, matching, repricing or backtest was touched. The seven frozen core documents are unchanged, no unrelated Track B file was modified, and no protocol amendment is needed.

## Dispositions

| Item | Disposition |
|---|---|
| R1 independent verifier | DONE. New verifier imports no `iracs` module; 19 corruption tests and 3 designed-verdict tests; two fixtures verified in separate processes |
| R2 traceability | DONE. 181-unit matrix, function-level references verified with `ast`; 160 CONFORMANT, 8 PARTIALLY_VERIFIED, 0 NONCONFORMANT, 1 UNVERIFIED, 12 deferred. Not 100%, by design |
| R10 test hardening | DONE. All 12 items covered (table below) |
| R11 reporting | DONE. Seven reporting items added, all recomputed by the verifier |

## R1. Independent verifier (`tests/verify_ir011_synthetic_result.py`, schema `-RESULT-2`)

The verifier shares no code with production except `tests/reference_jdmb.py` (the Audit 001 reference resampler, itself importing no production code). It reads the registered inventory, constants, ranks, floors and margins from the seven frozen core documents, uses its own canonical serialization and SHA-256, recomputes the core hash, registration hash, every stream identity and the decision seal, and trusts no result-supplied identity, mask or verdict. It uses integers and exact `Fraction` values only.

Checks performed on each fixture (counts from `evidence/*/independent-verification.json`):

| Check | main (28 dates) | small (12 dates) |
|---|---:|---:|
| sealed decision records re-hashed, joined to date results and structurally checked | 728 | 312 |
| support flags cross-checked against outcome-free inputs | 728 | 312 |
| support populations (SCMP13: 15) recomputed | 15 | 15 |
| date-level estimand groups, entry-clock and reason distributions | 26 | 26 |
| availability decompositions | 5 | 5 |
| stream identities recomputed and compared with the receipt | 58 | 53 |
| comparisons recomputed (point estimates, interval endpoints, ranks, floors, guards, verdicts) | 58 | 43 |
| bootstrap draws recomputed | 580,000 | 430,000 |
| block-10 sensitivity flags | 5 | 5 |
| NOT_EVALUABLE comparisons confirmed | 0 | 10 |
| C1 wait aggregates, P4 diagnostic summaries, hindsight variants, taxonomy state counts | 26, 5, 26, 3 | 26, 5, 26, 3 |

It also recomputes the registered 1/100, 1/200 and 0.025 ranks (101/9900, 51/9950, 251/9750), the variable monthly SCMP14 inventory from the calendar (two months in the small fixture, three in the main), the registered tie-break from SHA-256, and the actual side-restricted index sequences and their source-stream relationships (V03 reuses PCMP5's draws, V06 reuses SCMP2's).

**Not performed** (listed in every verifier summary under `checks_not_performed`): it does not re-implement P0-P4 or recompute decisions from predictor states, does not recompute P4 descriptor values or taxonomy classification, and does not recompute side-restricted V03/V06 decisions. Audit 001 probes A-POL and A-SIDE and the R10 cross-product tests carry that evidence.

**Corruption tests** (`TestRepair002BCorruption`, 19 tests): seal edit without and with reseal; entry-ISD and skipped-clock edits after reseal; variant substitution and missing record; calendar substitution; date-result outcome label substitution; outcome-export substitution; core, registration, schema, tier and scope fields; guard upgrade; support-flag and mask substitution (the Audit 001 `MONTH_` and mask counterexamples); variable SCMP14 and registered-inventory substitution; registered comparison identity override; stream-id, source-stream and index-sequence substitution and receipt mismatch; side-restricted row substitution; point estimate, interval endpoint, draw count, verdict, floor, label and block-10 flag corruption; structural NOT_EVALUABLE handling; every R11 report section.

**Designed verdict branches** (`TestRepair002BVerdictBranches`): 80-date designed rows make production produce PASS, FAIL, INCONCLUSIVE/PRECISION and INCONCLUSIVE/UNKNOWN_OUTCOME_SENSITIVITY on PCMP5, and GUARD on PCMP1. The independent recomputation matches production field for field, with 10,000 draws each. A second design shows the SAFE-yield loss margin separates PASS from not-PASS.

**Finding made while building it (AF-14, Low, fixed):** secondary failure reasons were ordered differently from the registry table. Evaluator now lists failures in registry order and takes `reason` as the first.

## R2. Traceability (`clause-matrix-002-B.json`, `.md`, sidecar SHA-256)

Seeded from the Audit 001 181-unit matrix (kept unchanged). Each row has the exact requirement text and source line, function-level code references, test references with assertion counts, independent-evidence references, baseline and current disposition, reason and remaining gap. A build step fails if an explicit reference does not resolve with `ast`. A CONFORMANT row with no executable, verifier-stage or audit-probe reference is downgraded automatically (none was).

| | CONFORMANT | PARTIALLY_VERIFIED | NONCONFORMANT | UNVERIFIED | DEFERRED | Total |
|---|---:|---:|---:|---:|---:|---:|
| Audit 001 | 126 | 35 | 7 | 1 | 12 | 181 |
| Repair 002-B | 160 | 8 | 0 | 1 | 12 | 181 |

34 dispositions changed (all improvements, each with a stated basis). Evidence totals across the 181 units: 160 with a function-level code reference, 158 with a verified test reference, 82 with an independent verifier stage, 122 with an Audit 001 independent probe, 158 with any independent evidence, 13 with none (12 deferred plus PRM-GATE). 18 rows describe absence or descriptive properties and have no function. The eight open and one unverified units are listed with reasons in `remaining-gaps-and-deferrals.md`. The Audit 001 matrix, the Repair 001 prior matrix and the 122-row `traceability-matrix.json` are retained.

## R10. Test hardening

| Requirement | Test |
|---|---|
| fixed independent tie-break vectors | `test_r10_fixed_independent_tie_break_vectors` (20 literals from an independent SHA-256) |
| independent path-set count recomputation | `test_r10_gate_decisions_from_independently_counted_path_sets` (1,200 cases) |
| exact-arithmetic boundaries | `test_r10_exact_boundary_counterexamples_under_a_tiny_decimal_context`, `..._descriptor_signs_equal_independent_integer_cross_products` (800 checks), fixture test that 28-digit rounding would flip results |
| no rounded-division decisions | `test_r10_no_rounded_division_in_the_decision_path` (AST over ten decision functions) |
| import-graph isolation | `test_r10_policy_import_graph_is_outcome_free` |
| stream registry mismatch rejection | `test_r10_stream_registry_mismatch_missing_and_extra_entries_are_rejected` |
| source-index substitution rejection | `test_r10_source_index_substitution_is_rejected` |
| acyclic dependencies and amendment invalidation | `test_r10_hash_layers_are_acyclic_by_perturbation_and_amendment_invalidates_identities` |
| tier separation | `test_r10_exploratory_confirmatory_and_synthetic_identities_never_coincide` |
| repeated-run byte determinism | `test_small_fixture_repeated_run_is_byte_identical`, `test_main_fixture_decision_phase_is_deterministic_and_matches_the_sealed_identity` |
| independent rank and interval verification | verifier stages `ranks`, `interval`, `indices`; corruption test above |
| registered comparison override rejection | `test_r10_registered_comparison_override_is_rejected_for_every_registered_identity` |

## R11. Reporting (result keys)

`primary_result_label` and per-comparison `result_label` (`COMBINED_EFFECT_OPERATIONAL_AVAILABILITY_AND_DECISION_QUALITY`); `guard_evidence` (sources and limitations); `c1_conflict_wait_aggregates`; `taxonomy_state_counts`; complete `evolution_diagnostics` by kind U, A and N; `availability_decomposition`; `structural_not_evaluable_reporting` (reported as NOT_EVALUABLE, never as NO_TRADE); NON-EXECUTABLE `non_executable_hindsight_diagnostic` with per-variant summaries. No new scientific metric was added.

## Final synthetic experiment

Two bounded fixtures, because exact-quantile capability is bundle-level and a structurally NOT_EVALUABLE P4 bundle and an evaluable one cannot coexist in one run.

| | main | small |
|---|---|---|
| dates, months | 28, April to June (20 / 5 / 3 dates) | 12, two months |
| P4 branch | evaluable | structurally NOT_EVALUABLE (V21 to V24; V25 unaffected) |
| decisions | 728 | 312 |
| primary / block-10 / secondary comparisons | 5 / 5 / 48 | 5 / 5 / 43 |
| draws per estimable comparison | 10,000 (all retained) | 10,000 |
| result SHA-256 | `8c2ddbca0aa1b8005b1820f4bb4843ee39a943d73b01b5baaba0e424afb79dfb` | `4c9fcb822f0265555cbad27a6cbd33032985c7c5b9dfa5be964a292997597b2a` |
| decision seal | `62f57505f1a76f5ba9cbdd057395b2802fce2e95bb0c0a816b234b37a851046a` | `17693b5b367a9ccb78c0c9a346d231e00f584af22359391b61932ebf7ec5e465` |
| independent verification | PASS | PASS |
| production run time | 292 s | about 100 s |

Coverage: all 26 variants, all 5 primary comparisons with block-10 sensitivity, all registered secondary comparisons (SCMP8 to SCMP10 letter suffixes, SCMP11 per side, 15 SCMP13 populations, SCMP14 per month), multiple monthly populations, UNKNOWN outcomes (71 of 728 main date results), missing-state handling (taxonomy counts include NO_SUPPORT_POOL, GEOMETRY_UNPRICEABLE, PREDICTION_UNKNOWN, DATA_MISSING_OR_CLOSED), structural NOT_EVALUABLE, both conflict rules (146 C1 waits on 61 dates; C2 tie-break entries checked against the independent tie-break), exact arithmetic (sub-28-digit steps in quantiles and ISD), and stream reuse. Main primary verdicts: four INCONCLUSIVE/UNKNOWN_OUTCOME_SENSITIVITY and one INCONCLUSIVE/INSUFFICIENT_SUPPORT. PASS and FAIL are shown by the designed rows, not by these fixtures. REF and REF-ALL comparisons are INCONCLUSIVE/GUARD in every fixture because guards stay at the registered documented statuses.

## Test results

| Suite | Result |
|---|---|
| Targeted first: R10 unit tests (`test_ir011_s2_repair002b_unit.py`) | 13 passed |
| Targeted: corruption, designed verdicts (`test_ir011_s2_repair002b.py`) | 22 passed |
| New end-to-end tests (same file) | 6 passed |
| Complete S2 suite: new modules | 41 run, 41 passed (332 s) |
| Complete S2 suite: `test_ir011_s2.py` | 35 passed (the 002-A tests included) |
| Foundation regression (`fixtures/synthetic/test_foundation.py`) | 16 run, 2 skipped by existing platform guards, OK |

The first complete run of `test_ir011_s2.py` had one failure: my updated assertion expected 43 recomputed comparisons, but the legacy fixture has no NOT_EVALUABLE comparisons, so the correct count is 48. I fixed the assertion and reran the full module. The failing output is kept as `evidence/test-output-s2-legacy-run1-one-failure-superseded.txt`.

## Files

Production: `src/python/iracs/seqdecision_engine.py`, `seqdecision_evaluation.py`. Tests: `tests/verify_ir011_synthetic_result.py` (rewritten), `test_ir011_s2.py`, new `ir011_repair002b_fixtures.py`, `run_ir011_repair002b_fixture.py`, `test_ir011_s2_repair002b.py`, `test_ir011_s2_repair002b_unit.py`. Evidence and records: this folder (`evidence/`, `legacy/` copy of the Repair 001 verifier, matrices, `supersession-record.md`, `remaining-gaps-and-deferrals.md`, `manifest.json`).
