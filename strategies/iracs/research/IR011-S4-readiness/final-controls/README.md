# IR011-S4 Final Execution Controls: handoff for a focused delta audit

**FINAL_EXECUTION_CONTROLS_READY_FOR_AUDIT**

Baseline `37f95a28521a0b0366b26cce7f9fdd4734f24446` (Repair 001 delta-audit publication). Work register: [delta-audit-001/README.md](../repair-001/delta-audit-001/README.md). Amendment 001 remains the scientific authority; no scientific rule, estimator, threshold, registered stream or verdict changed. **Scoring authorization stays WITHHELD and scoring execution stays disabled** (`SCORING_EXECUTION_ENABLED = False`). No historical outcome value was opened, scored, bootstrapped, tuned or repriced; no census was rerun. The preflight records 0 value reads.

## Implementation commits (branch `strategy/iracs`)

| Commit | Content |
|---|---|
| `ca0818f` | Locked execution package, safe path resolution, trusted evidence validators, publication rewrite, field scope, tests, tools |
| `604d6f5`, `2d13e2d` | Linux-only defect found by the clean-clone run: the accepted S3-C receipt sealed the D02 guard projection in its CRLF form while the repository stores LF. `sealed_form` reconciles that one case deterministically; the locked stage and the unlocked verifier receive the authenticated bytes |
| `521e820` | Preflight tool counted probe outcomes by equality instead of prefix (tool only; not in the execution package) |
| `3dc1f1f` | Trusted validator read test records with the exact-number rule and refused their wall-clock `seconds`; regression test added |
| `38cd2fd` | After any documents-only commit HEAD no longer equals the bound commit, so a valid preflight read INVALID and the owner's record could never be satisfied. Both validators now use the launcher's own rule (the bound commit is an ancestor and the implementation paths are unchanged), as the receipt gate already did; regression tests added. **Implementation commit bound by the preflight, package, matrix and receipt draft** |

Evidence in this directory was produced from clean checkouts of these commits. Defects found on the way are kept in the history above rather than hidden. Draft evidence produced at `3dc1f1f` was never published; it was regenerated at `38cd2fd` (its records are kept in `test-records/superseded-3dc1f1f/`).

## Finding to control to evidence

Test ids are `module::Class::method`; `FC*` classes are in `tests/test_ir011_s4_final_controls.py`. **L** marks tests that run only on Linux ext4 (skipped on Windows; the Linux record is required by the matrix validator).

| Audit | Required control | Where | Evidence |
|---|---|---|---|
| A01 authority | Locked execution, not Python tokens. Trusted parent authenticates, then spawns an evaluator and a verifier under Landlock (read-only on staged trees, create-only `out`) and seccomp (no sockets, ptrace, io_uring). Immutable staged code; fixed roots from `config/ir011-s4-production-roots.json` (ext4, 0700); network denial; no caller roots, confinement or verifier in production | `s4_locked.py`, `sandbox.py:restrict_policy`, `s4_launcher.launch` | FC1 (L): evaluator reads only its staged inputs, denied source roots, other runs, verifier inputs, any create/overwrite/unlink/rename/hardlink-into-output/symlink/mkdir/exec/socket, on invented decoys; `test_replacing_a_staged_path_after_the_policy_binds_does_not_move_the_policy` (L); FC4 `test_a_production_launch_refuses_any_verifier_substitute_unconditionally`; FC6 (L) full locked decoy launch |
| A01 / A06 | Evaluator and verifier have separate permissions | `s4_locked.policy` | FC1 `test_the_two_roles_have_different_policies` and `test_the_verifier_policy_is_read_only_and_cannot_see_values_code_or_the_evaluator_output` (L) |
| A03 trust | Validate completeness and PASS, not hashes; bind G1 lineage, accepted evidence, environment, implementation, matrix and preflight; authenticate before reserving the run id | `s4_trust.py`, `derive_trusted`, `_validate_evidence`, `launch` ordering | FC3 (matrix, preflight, G1 recomputation, owner record, environment, package identity); FC4 `test_collisions_with_completed_failed_staged_and_reserved_ids_are_refused_without_a_change`; Repair 001 `A01A03ReceiptAndTrust::test_every_binding_mismatch_is_refused_before_any_value_read` and `::test_production_mode_refuses_every_receipt_and_reads_nothing` (refused launches leave no trace); real artifacts: [preflight](final/locked-preflight-production.json), [matrix r5](final/amended-core-traceability-matrix-r5.json) |
| A04 containment | Safe resolution immune to path-substitution races | `s4_fsafe.py` (`openat2` with `RESOLVE_BENEATH\|NO_SYMLINKS\|NO_MAGICLINKS` under a pinned root descriptor; metadata and bytes from the same descriptor) | FC2 (L): symlink at any component, `..`, absolute, empty, a directory swapped after the root was pinned, fixed-root permissions, `_read_authenticated` integration |
| A05 evidence | Update A01/A03/A04/A06/A07 mappings only; keep the accepted S2 causal and P4 evidence for SM-24; rebind matrix, preflight, receipt | [assertion-evidence.json](assertion-evidence.json), `tools/generate_ir011_a001_matrix_r5.py` | Matrix r5 (below) |
| A06 publication | Unconditional pinned verifier; exact mandatory file set; independent cross-check of receipt, run id, manifest, result and report; re-authenticate staged bytes before completion; reject incomplete, forged and self-consistent invalid seals; reuse the write-once publisher; prove it on ext4; keep WinError 5 evidence; private protected exports | `s4_launcher.finalize_publication`, `cross_check_run`, `verify_completed_run`, `_write_create_only` (uses `s3_stream._publish`), `recover_interrupted` | FC4 (rejection matrix of 14 self-consistent forgeries, result-only, missing and extra file, changed staged byte, interruption, OS error at rename); FC6 (L) published, sealed and audited on ext4; FC7 (L) SIGKILL and SIGTERM on ext4 and audited recovery; [winerror5-evidence.md](winerror5-evidence.md); [protected-exports-retention.md](protected-exports-retention.md) |
| A07 fifth horizon | Explicit integrity-only access to UNTIL_1545 fields inside the confined validator; only the registered state released; never a gate, label, classification, estimator or verdict input; exact full-grid hindsight and field permissions prepared, none granted now | `FIELD_SCOPE`, `UNTIL_1545_INTEGRITY`, `HINDSIGHT_SCOPE` (hashed into the receipt), `load_values` requires `mark_confined()` | FC5: scope text and hash, widened or altered scope refused, fifth-horizon magnitudes change no gate cell, validator inspects but never releases them, unconfined production load refused; FC6 (L): only `state` leaves the confined validator |
| A08 guard | Retained accepted projection | unchanged pins; `sealed_form` reconciles only the line-ending form of the same sealed bytes | `test_a_pinned_text_document_is_accepted_only_in_the_form_the_evidence_sealed` and Repair 001 A08 tests (Windows and Linux) |

D2 and D3, accepted by the delta audit, are unchanged.

## Test evidence

Records are per module, one process each, create-only, under [test-records/](test-records/). Records superseded by a later implementation commit are kept in `test-records/superseded-2d13e2d/` and `test-records/superseded-3dc1f1f/` and are not cited.

| Platform | Modules | PASS | FAIL / ERROR | SKIP | Heads |
|---|---|---|---|---|---|
| Windows (development) | 16 | 363 | 0 / 0 | 24 (23 Linux-only plus 1 existing) | 12 modules at `2d13e2d` (S2, S3, amendment, preflight, readiness, unit evidence: none imports a later-changed file on a tested path; the engine imports the launcher only lazily for historical contexts), 4 launcher modules (`s4_g1`, `s4_runner`, `s4_final_controls`, `s4_repair001`) at `38cd2fd` |
| Linux native ext4 (WSL2 Ubuntu 22.04, clean clone) | 5 | 136 | 0 / 0 | 0 | `s3b2` at `2d13e2d`; `s4_final_controls` (57), `s4_g1` (21), `s4_runner` (5), `s4_repair001` (43) at `38cd2fd` |

The locked tests ran from a clean `git clone` on `/home/gary` (ext4), not on NTFS; the filesystem type is measured by `FC3TrustedEvidence::test_the_execution_environment_must_be_native_ext4_unprivileged_with_landlock` and bound into the environment identity. The `s4_final_controls` Linux record runs the full locked decoy launch (about 2 minutes) and both interruption tests.

## Real-artifact evidence (all outcome-free)

| Artifact | SHA-256 |
|---|---|
| [locked-preflight-production.json](final/locked-preflight-production.json) (PASS; dry launch, G1 recomputation, measured environment and package, 60 denied decoy probe accesses, 0 unexpected allowed, 0 value reads) | `82cd39354a2d9c784fc6f441ba47399e49744374138d8953d47ad21d6f2cdaaa` |
| [amended-core-traceability-matrix-r5.json](final/amended-core-traceability-matrix-r5.json): 197 rows, 179 of 179 mapped with recorded passes, 77 of 77 inference rows (14 by named passed assertions, 66 carried from revision 3), 12 later rows, 0 blockers; 21 test records, Linux present | `02787ff4483114d9a38811ec836a77cefe5961f4faf4cbce8114c83d5a747882` |
| [scoring-artifact-manifest-final-controls-unauthorized.json](final/scoring-artifact-manifest-final-controls-unauthorized.json) (148 inventoried entries; value access NOT_GRANTED) | `266f48920d2977edd6730e9043776f83aef0c62969c2889dbce5d49d04946532` |
| [draft-scoring-receipt-v7-unauthorized.json](final/draft-scoring-receipt-v7-unauthorized.json); canonical identity `885bf86f51dc2edc0fe5c4640a8467e83e30d1b467de7fddb84fd63f32923263`; [refusal](final/draft-scoring-receipt-v7-launcher-refusal.txt): `receipt is not authorized` | `1c6496f2380c8afceeda68c900118f2d69679cc2a13ba382ecd0f3750890c672` |
| [assertion-evidence.json](assertion-evidence.json) | `879049774d96a14c7acb1c7e137747c943d1e8e838e440d0afb7329150d70502` |

Bound identities: implementation `38cd2fd2f01798f491c253e7391e285dc269402f`, execution package `827091ae…`, environment `b317f94c…`, roots `ea45ea92…`, field scope `d75ed3fc…`, G1 receipt `0130dd54…`, guard projection `654e9fb7…`, value inventory `298e98aa…`. In the draft the only ABSENT binding is the owner authorization record.

[final-clone-verification-output.txt](final/final-clone-verification-output.txt) (script: [final-clone-verification.sh](final/final-clone-verification.sh)) records a fresh clone at the evidence commit: matrix, preflight and G1 lineage VALID with HEAD two commits after the bound implementation commit; owner record ABSENT in the repository; with an invented owner record in a throwaway clone and the switch patched in memory only, a correctly bound receipt passes the production gate and an altered one is refused; 0 value reads.

The preflight does not bind the matrix (the matrix cites the preflight as real-artifact evidence); the receipt binds both. The launcher validates each item (`evidence_status` is VALID for matrix, preflight and G1; ABSENT for the owner record) and refuses to launch while any item is absent or invalid.

## What a reviewer should challenge

1. **Operator access.** The operator account owns the fixed roots and the run directory, so the OS does not stop that account from reading them. The controls confine the code that runs, not the operator. Scoring under a dedicated account would close this.
2. **Landlock does not mediate `stat`**, and the trusted parent is unconfined while it copies the authenticated inputs.
3. **Same-directory second name.** Inside its own create-only `out` directory the evaluator may create a hard link to its own file (within the granted right); the parent's exact output-set check rejects it. The probe records this as ALLOWED on purpose.
4. **`sealed_form`.** A pinned text document is accepted as found or, only if it has no carriage return, in its deterministic CRLF form. This reconciles the sealed CRLF identity with the LF checkout. Nothing else is reconciled.
5. **Records at two heads.** Twelve Windows modules and the Linux `s3b2` module are recorded at `2d13e2d`; later commits changed only `s4_trust.py`, `s4_launcher.py` (wiring), `tests/test_ir011_s4_final_controls.py` and `tools/s4_final_controls.py`, none of which those modules import on a tested path. `tools/s4_final_controls.py` is exercised by running it (the preflight above) and is not in the execution package.
6. **Windows WinError 5** was not reproduced or explained; production is specified for ext4 only.
7. **Fixed roots are not populated.** The production dry run used the outcome-free roots by override (`run006`, `values`) and the fixed ext4 `runs` and `work` roots, read through pinned descriptors. Staging real values into the fixed roots is a later owner step.
8. VT-5a and the same-series resampler limits are unchanged (no independent P0-P4 reconstruction).

## Remaining owner decisions

1. Accept this package for a focused delta audit (or return it).
2. Scoring authorization: an owner record naming one run, the field scope hash, the grants and every binding above. **Withheld.**
3. Run account and fixed roots: whether to run scoring under a dedicated account, and the staging of `run006` and the values into `/home/gary/IR011-S4-FIXED-ROOTS`.
4. Activation: the separate owner-authorized change that sets `SCORING_EXECUTION_ENABLED` and enables the S3 scoring-class validator.
5. Approve or amend the protected-export retention policy and the `sealed_form` reconciliation.
6. The full-grid hindsight diagnostic stays non-executable; running it needs its own approval.
