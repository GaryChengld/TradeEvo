# IR011-S4 activation change 001 — results — 2026-12-12

Status: **IMPLEMENTATION ACTIVATED AND TESTED. SCIENTIFIC SCORING IS NOT AUTHORIZED.** Owner decision of 2026-12-12: Option A approved; implementation authorization only. No owner scoring record exists, no AUTHORIZED scoring receipt exists, no value file was opened, nothing was classified or scored, nothing was run on the deployment, and main is untouched.

Implementation commit: `17e8e777a8d52746cd597f5a455d31f00573154a` (parent `0850b1a`). Evidence (this folder, matrix r7, test records) is published in the evidence commit named in the final report; documents cannot name their own commit.

## 1. What changed (7 files; nothing scientific)

| File | Change |
|---|---|
| `src/python/iracs/s4_launcher.py` | `SCORING_EXECUTION_ENABLED = True`; `REPO_PATHS["traceability_matrix"]` moves to `amended-core-traceability-matrix-r7.json`; the PRODUCTION receipt gate now passes the registered run, schema, grants, field scope, binding set and implementation callback to the scoring-class validator; the preflight validator receives the running flag state; docstrings say the flag is necessary and not sufficient. Receipt authentication, the parsed owner-record check, the run-id and reservation order are untouched. |
| `src/python/iracs/s4_receipts.py` | `require_scoring_authority` is a real scoring-class validator (class, schema, AUTHORIZED, identity recomputes, authorization shape, owner-record hash equal to the registered record's hash and never `ABSENT`, run, exactly the single grant, field scope, exact binding set, each binding equal to the independently derived value, implementation by ancestry). G1, structural, census and decoy classes are refused by class. It refuses when the registered context is not supplied. It is independent of the launcher's own checks; both must pass. |
| `src/python/iracs/s4_trust.py` | `validate_preflight`: the disabled-flag clause is replaced by (a) the report's flag must equal the validating implementation's flag, and (b) the zero-outcome properties are required and strengthened: `value_files_read == 0` (integer), `boundary.value_files_opened == 0`, `boundary.scoring_started is False`, `boundary.outcomes_classified is False`. |
| `tools/s4_final_controls.py` | FIXED_ROOTS preflight is written create-only to the service account's registered home (`/srv/iracs-s4/home/fixed-roots-preflight.json`), not into the read-only deployed checkout (finding F1). The receipt builder writes draft **v9** only (status `DRAFT_UNAUTHORIZED`, authorization null, no grants), proves that both the launcher and the scoring-class validator refuse it before writing, and writes to the service home when run under the fixed roots. It cannot produce an authorized receipt. |
| `tests/test_ir011_s4_runner.py`, `tests/test_ir011_s4_repair001.py` | The two assertions of the disabled flag now assert the enabled flag (the tests that refuse every receipt are unchanged). |
| `tests/test_ir011_s4_final_controls.py` | Preflight helpers and negative cases updated for the new rule; new class `AC1ActivatedScoringGate` (9 tests). |

Not changed: every scientific module, the S4 configuration, the S1 protocol documents, the verifier and reference resampler, `s3_receipts.py` (S3 keeps refusing the scoring class: S3 never scores), `s4_locked.py`, the reviewed clause inventory and its pin. `git diff 4cf0847 17e8e77` over `src tools tests config` lists exactly the seven files above.

## 2. Requirement-by-requirement

1. **Preflight output to the service home, create-only.** Done (`write_new` is exclusive; tested: a second write raises `FileExistsError`; the path is never inside the deployed checkout). The launcher still reads the committed copy at `REPO_PATHS["preflight"]`, which the owner script copies from the home, create-only.
2. **Scoring implementation and validator enabled without weakening.** Flag on; no check removed. One check added (the independent scoring-class validator). The flag alone grants nothing (test `test_the_scoring_flag_is_necessary_and_not_sufficient`).
3. **Preflight validation.** Accepts the activated build and only a report whose flag equals the validator's own, keeps and strengthens zero-outcome-read.
4. **Receipt v9 builder.** Draft only; unusable for production (refused by both gates; tested against the builder with invented trusted data).
5. **Matrix r7 and the 23 records.** See section 3.
6. **Explicit regression of the activated gate** (invented data only; each case refused by the launcher gate and, separately, by the scoring-class validator; and through `launch("PRODUCTION", ...)` with sentinels on every later step, a counter on value reads and an empty runs directory): missing owner record (absent hash; file missing; record not a fenced JSON object); missing, draft, unauthorized or edited scoring receipts (empty, draft, `authorized` false, wrong role, wrong approval, identity not recomputing, edited after sealing); invalid authorization bindings (each of the 27 other registered bindings altered one at a time in the receipt; a missing and an extra binding; implementation commit not the running one; owner record hash differing; an owner record that differs in any of 10 respects: another package, another preflight, a missing binding, another run, not single-run, widened grants, other field scope, not the owner, implied approval, another implementation); wrong run id or receipt class (decoy, G1, structural, census class; receipt naming another run; a run id argument that differs; a malformed run id); widened grants and field scope; the flag off. 9 tests, 47 distinct receipt defects (the 29 registered binding keys: the implementation commit and the owner-record hash have their own cases). Every case refuses before any outcome read and before any run reservation; a positive control with every registered element reaches the first step after the gate and stops there.
7. **Scientific definitions, thresholds, estimators, gates, verdict rules and negative evidence preserved.** No scientific file is in the diff (above); the S1 protocol documents, configuration, verifier and reference resampler are byte-identical to `4cf0847`.
8. **Matrix real-artifact reference.** See section 4.
9. **Audit handoff.** `audit-handoff.md` in this folder.
10. **Publication.** See the final report for commit identities and the remote HEAD check.

## 3. Test evidence (clean checkouts of `17e8e77`, implementation paths unmodified)

| Platform | Modules | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|---|
| win32 (Python 3.12, this worktree) | 17 | 402 | 0 | 0 | 49 (the linux-only classes) |
| linux (WSL2 Ubuntu 22.04, Python 3.10, clean clone on ext4) | 6 | 200 | 0 | 0 | 0 |

Records: `final-controls/closure-001/test-records/activation-001/{win32,linux}/record-*.json` with their logs. Matrix r7: `final-controls/closure-001/final/amended-core-traceability-matrix-r7.json`, SHA-256 `c95b21f3de9d8aaf5a3d60950181dc920bb41e4996e36c03cb961d96e0fac849`: 197 rows, 179/179 mapped, 77/77 independent inference, 12 deferred (never counted as verified), 0 blockers, 23 records at one head, accepted by `s4_trust.validate_matrix` against the pinned reviewed inventory (`recorded_test_runs` 23, `reviewed_rows` 197, `carried_rows_reconciled` 66). Matrix schema and revision stay 6: the pinned reviewed inventory records them, and the clause set did not change; "r7" is the seventh matrix artifact (new test records, new file name), not a new reviewed design.

Process facts, for the record. (a) Before committing, the three launcher-heavy modules and ten others were run on the working tree: all passed except one closure test, which refused for a different, correct reason (the dirty-tree guard fired before the text the test expects); on the clean commit it passes. (b) The first attempt to take the win32 records ran without the source path and had a create-only collision from a process that I had not yet stopped; those outputs were deleted, 13 modules were retaken with the repository root on the path (needed by one `test_ir011_s2` import) and four were kept from the earlier batch (`s2_repair002b`, `s3c`, `s4_closure`, `s4_repair001`), all taken at the same clean commit and verified. No result was edited.

Mutation checks (in-process monkeypatches, no source edited; baselines pass, each mutation fails the named test): validator accepts anything; validator takes the owner-record hash from the receipt; owner record not validated; preflight boundary conditions ignored; run reserved before the gate.

## 4. The omitted matrix real-artifact reference: consistent with the registered requirement

Proposal: do not add the FIXED_ROOTS preflight to the matrix (the README step "updated matrix real-artifact reference"). Checked against the registered requirement, not only against `validate_matrix`:

* **What is registered.** `research/IR011-S4-readiness/README.md` registers "Requiring a real-artifact structural preflight: 3 (`SD-HASH-1`, `SD-STA-1`, `SD-STA-7`); evidence recorded for 3". The generator marks exactly these units (`REAL_ARTIFACT_PREFLIGHT`, `generate_ir011_a001_matrix.py:38`) and `completeness_blockers` blocks only a marked unit without evidence (`s4_preflight.py:74`). In r7 all three carry real-artifact evidence: `SD-HASH-1` the standard-library recomputation of the real core hashes, `SD-STA-1` and `SD-STA-7` the S3-B2 structural receipt and the independently re-derived S3-C census counts. None of that is a deployment, activation or FIXED_ROOTS artifact, so none is affected by this change.
* **What the FIXED_ROOTS preflight is.** The production preflight is the *later-stage* obligation of `VT-4` (registered as "S5 production preflight", deferred, never counted as verified). The `VT-4#S4-NOW` row (`requires.real_artifact_structural_preflight` false) cites the diagnostic-override preflight only as supplementary evidence and is not the registered requirement for admission; `VT-5d#S4-NOW` likewise.
* **Why adding it would be wrong, not only unnecessary.** The matrix path is fixed in `REPO_PATHS`; a matrix that cites a preflight needs a new file name, which edits `s4_launcher.py`, which changes `execution_package_sha256`, which invalidates the very preflight it cites. The registered binding of the two is the receipt, which binds both hashes (`preflight_sha256` and `traceability_matrix_sha256`) and the owner record. That order is therefore the only consistent one: matrix, then preflight, then receipt.
* **Result.** The omission is consistent with the registered evidence requirements. The FIXED_ROOTS preflight remains required for production admission by `validate_preflight` and the receipt gate, and for VT-4's later-stage obligation, and is still outstanding.

## 5. Remaining blockers (all owner decisions or owner-side executions; none is a code defect known to me)

1. **Owner refresh of the deployed checkout** to the evidence commit (`owner-refresh-code.sh`; dry run first). Changes the execution package identity, as intended.
2. **Final FIXED_ROOTS preflight** under `iracs-s4` (`owner-run-fixed-roots-preflight.sh`), then publication of its report (agent) and a documents-only refresh.
3. **Receipt v9 draft** as the service account (builder written, tested on invented data; not run).
4. **Owner scoring authorization record** (R6): the owner's separate decision; the agent will prepare the draft with every binding only after the preflight exists, and will not sign it.
5. **Authorized-receipt assembly.** The builder makes drafts only, as instructed. After the owner's record exists, a small assembler (authorization block, the single grant, the record hash, reseal) and a launch invocation (`launch()` is a Python call; there is no command line entry) are still needed. Neither exists and neither is needed before step 4.
6. First **real** exercise of the owner-record parser and the scoring-class validator will be at step 4/5; until then they are tested on invented data only.

## 6. Limitations and notes

* Tools still carrying the old "disabled" wording are historical, create-only evidence generators that no test or gate runs (`tools/s4_repair001_readiness.py`, `tools/s4_stage_b_preflight.py`, the `manifest()` text of `s4_final_controls.py`, whose output file exists and is pinned). They would describe the pre-activation state if regenerated.
* The earlier artifacts bound to the pre-activation package (matrix r6, draft receipt v8, `diagnostic-preflight-override.json`) are superseded and kept unchanged as history; none can validate against the activated package.
* The owner scripts and the preflight tool change have been tested as an ordinary user on scratch trees; they have not run as root or as `iracs-s4`.
* Root and the owner's sudo remain trusted. The Windows working tree is CRLF with LF blobs (autocrlf); package identities are measured on Linux clones.
* Script digests: `owner-refresh-code.sh` `d04cc2321353de61e42cf6351e4a34e6a6ba390eb27ef4048c219cf85f17e2f5`; `owner-run-fixed-roots-preflight.sh` `7c78e36838b08c40e06939a430a0df77ffadc7da9fafeffa38c3dc480f6eb14d`.
