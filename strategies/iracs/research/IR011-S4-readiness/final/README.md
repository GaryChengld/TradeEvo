# IR011-S4 readiness: final state and independent audit handoff

**Status: `S4_PRE_SCORING_READY_FOR_AUDIT`. Scientific scoring is NOT authorized and cannot run.** No outcome value was read, computed, compared or
classified. No census rerun, no Amendment 002, no change to any scientific rule, parameter, margin, floor or sealed RUN-006 artifact.

Baseline `216c50434bcf7782a332ae74a7026b830bc1e611`. Branch `strategy/iracs` (not merged). The final commit SHA is reported with the session return; this
file cannot name its own commit.

## What changed since the baseline (in order)

| Step | Commit | Evidence |
|---|---|---|
| Inspector, G1 receipt class, scoring gate, confined launcher, decoy isolation probe (15/15 expectations) | `588b701` | `src/.../s4_outcome_structure.py`, `s4_receipts.py`, `tools/s4_g1_*.py` |
| **G1 registered and pushed before any outcome access** (owner record, exact scope, receipt, probe evidence) | `0627370` | `g1-outcome-structural/` |
| RUN-001 (first access): one inspector bug found, no data defect; raw result file lost (see Deviations) | | `g1-outcome-structural/run-001/README.md` |
| Inspector corrected, `s4_outcome_adapter` added; receipt revision 2 registered and pushed before RUN-002 | `5c2e249`, `2a20b7f` | `g1-outcome-structural/r2/` |
| **RUN-002**: 148/148 value records files, 7,104 rows, no findings | | `g1-outcome-structural/r2/run-002/outcome-structural-result.json` |
| S4 runner, S4 config, shared-evaluator `tier` parameter, verifier `EXPLORATORY` profile, Stage B tool, final builders | `623c08a`, `030fa2a` | below |
| Final artifacts, Stage B run, matrix revision 3 | final commit | `final/`, `stage-b/` |

## Verification results

| Check | Result |
|---|---|
| Traceability matrix rev 3 (`final/amended-core-traceability-matrix.json`, sha `25525cef...`) | 191 units; 173/173 code+test mapped; 77/77 inference verified; 12 deferrals preserved, not counted; **0 completeness blockers**; `owner_grant_required` 0 |
| SD-SCO-2 | Resolved by real-artifact structure (RUN-002) plus the registered adapter. Finding: real cells carry `state`, `classify_outcome` reads `status` (unadapted, a COMPLETE path classifies UNKNOWN); `s4_outcome_adapter` maps it and passes only the four gate horizons |
| G1 RUN-002 | Producer schema `IRACS-RISK-VALUES-0.1`, contract `IRACS-DATA-0.2`, horizon keys `H15,H30,H60,H120,UNTIL_1545`, state vocabulary COMPLETE/PARTIAL, presence pattern and exact-decimal syntax hold, **782/782** entered decision keys have a ledger row, no forbidden module loaded, no value emitted |
| Stage B (`stage-b/preflight-stage-b-run-001.json`, sha `2861eddb...`) | 11/11 pass: RUN-006 inventory, seal `da0df322...`, record chain `ba148810...`, census receipt, calendar; **sealed-decision reuse** (3,848 decisions recomputed from the 148 sealed worker files equal the sealed file); populations equal the sealed census; 83-stream EXPLORATORY registry equals the registered and independently verified registry; joins; receipt rejection; guard handling |
| Receipt rejection (real receipts) | draft scoring, G1, S3-B2 structural and S3-C census receipts are each refused by `run_scoring`; the outcome loader was called 0 times |
| Production path on invented data | `execute_authorized` (shared evaluator, EXPLORATORY streams), create-only `publish_result`, independent verifier profile `EXPLORATORY` over the published bytes: PASS |
| Regression | All 12 matrix-referenced modules `ALL_PASS` (`final/unit-evidence-test-run.txt`: Amendment 001 3, S2 35, Repair 002-B 28 + 13, S3-B1 50, S3-B1 amended 22, S3-B2 structural 16, S3-C 51, S4 g1 21, preflight 8, readiness 5, unit evidence 20); `test_ir011_s4_runner` 8 OK and `test_ir011_s3b2` 10 OK separately; under WSL `test_ir011_s4_g1` (including the launcher git-gate test) and `test_ir011_s3b2` 31 OK. A first Repair 002-B run failed 6 tests because my verifier edit left `Context` without a default tier; fixed (default SYNTHETIC) and the module passed |

## Unauthorized scientific scoring receipt

`final/draft-scoring-receipt-v5-unauthorized.json` (identity `cd2ad3d3...`): status `DRAFT_UNAUTHORIZED`, authorization null, grants empty,
`access.outcome_artifacts` NOT_GRANTED. Every identity binding is now real (implementation commit, Stage B hash, inventoried manifest, matrix, registry, G1
receipt, RUN-006 seal) and `binding_mismatches` is empty, so **the only missing element is the owner's authorization**. `validate_receipt` still refuses
every scoring receipt, `SCORING_EXECUTION_ENABLED` is `False`, and `run_scoring` asks the gate before it touches the outcome loader.
`final/scoring-artifact-manifest-inventoried-unauthorized.json` (sha `bd851a91...`) inventories path, SHA-256, length and date of all 148 value records and
all RUN-006 decision inputs; `value_access` is `NOT_GRANTED`.

## Audit order (no access to this conversation needed)

1. `g1-outcome-structural/`: owner record, receipt r1/r2, probe evidence; check commit order (`git log`): receipt registered and pushed before RUN-001 and RUN-002.
2. `s4_outcome_structure.py` (whitelist, `assert_structural_only`; imports only json/re/typing), `s4_receipts.py`, `tools/s4_g1_structural_run.py` (git gate, staging, Landlock).
3. `s4_outcome_adapter.py`; test `test_adapter_makes_producer_cells_reach_the_classifier_label_contract`.
4. `s4_runner.py`, `seqdecision_engine.run_evaluation` (shared by synthetic S2 and S4; S2 results unchanged: S2 suites pass), `config/ir011-seqdecision-s4-exploratory.json`
   (differs from the S2 config only in execution scope, two historical flags and the Amendment 001 identities; test `test_s4_config_differs_from_s2_only_...`).
5. `tests/verify_ir011_synthetic_result.py` profile `EXPLORATORY` (recomputes the amended core hash itself).
6. `tools/s4_stage_b_preflight.py` and its report; `tools/s4_final_readiness.py` and `final/`.

## Deviations and limits (stated, not hidden)

- **RUN-001 raw result lost.** It was written to WSL `/tmp`, which WSL cleared on restart before the copy. Its facts are transcribed from the printed report in
  `run-001/README.md`; RUN-002 re-observes all of them with the raw result preserved. The launcher now copies results out in the same invocation.
- **RUN-001 finding was an inspector bug**, not a data defect: the inspector assumed side order PCS,CCS while the producer emits CCS,PCS.
- **G1 carries no signature and no approval time**: the owner supplied none, none is invented (`authorized_at_status NOT_SUPPLIED_BY_OWNER_NOT_INVENTED`).
- **VT-5a independence limitation preserved.** The independent verifier remains the S2 recomputation reading the amended documents; it does not re-implement P0 to P4
  admission policy. Compensating evidence is the standard-library recomputations (owner-accepted, subject to your conformance audit).
- The structural access let the inspector hold value rows in memory inside the confinement; only the whitelisted report leaves it (`assert_structural_only`).
- VT-4 and CP-2 remain deferred to their registered later stages and must follow the amended wording (owner decision 4).

## Owner decisions still required

1. **Authorize or withhold scientific scoring.** If authorized: supply the authorization record (and time/signature if wanted); a scoring-receipt validator and the
   execution switch are added only by that change.
2. **REF guard basis.** The registered documentation says REF guard is UNRESOLVED; the sealed D02 projection accepted in S3-C reads REF 8/8 ADEQUATE. The S4 verifier
   profile and manifest assume the accepted projection. Confirm that it governs S4. REF-ALL stays NOT_RECORDED (PCMP1 can only end INCONCLUSIVE, reason GUARD).
3. Review the inventoried scoring manifest and this implementation commit.
