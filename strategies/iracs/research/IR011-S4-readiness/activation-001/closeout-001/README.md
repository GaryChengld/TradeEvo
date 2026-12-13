# IR011-S4 activation final repair and execution closeout 001: results and audit handoff

Status: **CLOSEOUT_IMPLEMENTED_READY_FOR_FOCUSED_CLOSURE_AUDIT. Scoring is not authorized.** Nothing here creates an owner scoring record, an authorized
receipt or a production launch, runs `sudo`, opens a historical value file or classifies an outcome. The scientific definitions, thresholds, estimators,
gates, verdict rules and the registered protocol are unchanged.

* Audit baseline: `1f0a240a8a037d9abbfcfe015e6ee166a834abcf` (independent audit 001 of activation change 001, verdict BLOCKED).
* Implementation commit: `5770cebeb0ca6097e29b91ae5c312a201491bc81` (code, tests and the three owner scripts; clean tree for every record below).
* Evidence commit: the commit that carries this file (named in the final report and in `<E>` of the runbook).

## 1. Both audit probes: reproduced before, refused after

| Probe | Before (baseline code) | After (implementation commit) |
|---|---|---|
| 1. owner-record bytes changed after the trusted hash | a context was minted from bytes that were never hashed (`probe-before-repair-output.txt`) | `REFUSED: ... owner_authorization does not have the digest the trusted expectations were derived from` |
| 2. preflight attesting another run and a bootstrap/census rerun | admitted | `REFUSED: preflight is not for the registered run` |

`probe-after-repair.py` runs both against the invented fixtures; each probe first proves its unmutated control is accepted, so a refusal cannot come from a
broken fixture (`probe-after-repair-output.txt`). The same two cases are permanent tests (`test_probe_one...`, `test_probe_two...`).

## 2. Closure of AC-A1 to AC-A5

**AC-A1 (single authenticated snapshot, approval-commit binding, serialization).**
`derive_trusted` reads the matrix, the preflight and the owner record once. The bytes that are hashed are kept in memory (`trusted["_evidence_bytes"]`,
never serialized or sent to the confined child); `_evidence_bytes()` re-hashes them against the trusted digest immediately before every parse, and
`staged_source_bytes` stages the same bytes, so there is no hash-then-read gap. The owner record is accepted only if `_owner_record_provenance` finds that
exactly one commit added it, that commit changed no `src`, `tools`, `tests` or `config` path, the record's implementation commit is its ancestor, the
tracked file is unmodified and the committed blob equals the authenticated bytes. One shared lock (`/run/lock/iracs-s4-operations.lock`, root-owned,
no group/other write, `O_NOFOLLOW`, exclusive non-blocking `flock`) is taken by preflight, dry launch, launch, recovery, receipt assembly and the
refresh script, whenever the code is the deployed checkout in PRODUCTION; a busy lock refuses (`LaunchError("lock")`).
Tests: `CO1EvidenceBytes` (6), `CO1ApprovalProvenance` (4), `CO1OperationsLock` (5, including a real second process holding the lock), the
`AC1ActivatedScoringGate` set, and the refresh/preflight rehearsals' busy-lock cases.

**AC-A2 (run identity, zero-activity boundary, operator denial, deployment identity, documentation).**
`validate_preflight` now requires: `run_id_checked` equals the registered `S4-RUN-001`; `bootstrap_run` and `census_rerun` false; admission FIXED_ROOTS;
the registered service account name, uid and gid in the measured deployment; a complete denial block (`all_denied`, exactly the four protected paths, each
denied); an operator uid that is neither root nor the service account; and one environment identity across the launcher measurement, the report and
the bound `execution_environment_sha256`. The producer applies the launcher's own admission predicate before publishing, includes `operator_denied`
in `deployment.passed`, and keeps a refused report as `fixed-roots-preflight-NOT-ADMISSION-*.json`, never as evidence.
**Documentation correction:** Amendment 001 requires the production-path preflight before **both** S4 and S5 authorization. The activation documents that
called it a later-stage S5 item were imprecise; it is an S4 admission input. The matrix does not cite the preflight (that would be circular, because
the package would change); the authorized receipt binds both hashes. Corrected in the tool docstring and the generator note, and here.
Tests: `CO2PreflightAdmission` (5), `FC3TrustedEvidence` (17 negative cases added), rehearsal CO4.

**AC-A3 (refresh).** `owner-refresh-code-r2.sh`: controlled environment (`env -i`, no user/system Git configuration), shared lock first, every command status
checked, report created exclusively, a root-owned staging repository fetched from the owner's clone (never trusted in place), the new tree cloned and
**verified before the swap**, two `mv -T` renames, the previous tree kept, post-swap verification and self-test, and a rollback to a restored and
re-verified tree on failure (the failed tree is preserved); the last line states `DEPLOYMENT STATE`. A real bug found only by rehearsal (the staging
repository had no ref) was fixed; the failure had already been fail-closed. Tests: `CO3RefreshRehearsal` (9): dry run changes nothing, apply stages /
verifies / swaps and keeps the previous tree, a busy lock refuses, a failed self-test rolls back to the verified previous tree, a failing status
command is a failure and not a clean result, a staged tree that breaks an invariant never reaches the live path, every precondition refuses before
anything changes, bad commits and sources are refused, an existing report is never overwritten. (The QUARANTINED state for a failed rollback is
implemented in the script and documented in the runbook but has no dedicated rehearsal; see limitations.)

**AC-A4 (report transfer).** `owner-run-fixed-roots-preflight-r2.sh`: root never opens the service-writable path. The service account's own
`emit-preflight` streams the bytes (it opens without following links and requires a regular, private, owner-matching, single-link, size-capped file whose
digest matches); root writes them to a root-owned temporary file, rechecks the digest, validates strictly under `python3 -I -B`, checks the
postconditions (runs and work still empty, probe scratch removed, checkout unchanged) and publishes create-only. No success line follows a failed
command or postcondition. Tests: `CO4PreflightRehearsal` (9): a valid report is transferred, validated and published exclusively; a failed preflight
command is never reported as success; a transfer that fails or changes the bytes is never published; a report that is not valid admission evidence
is refused at publication; a report the tool kept as NOT-ADMISSION is never published; a postcondition failure blocks publication; a destination that
cannot be created exclusively is a failure; every precondition refuses before the service account runs anything; the dry run runs nothing (and
recreates the lock file after a simulated reboot).

**AC-A5 (assembler and restricted launch invocation).** `s4_authorize.py`: `bindings` (reports the independently derived identities and the status of the
evidence; it is how the owner learns the values the record must name, since the service home is closed to the owner), `assemble` (derives all
expectations itself, requires the owner record with the full AC-A1 enforcement, authenticates the canonical receipt through the launcher's own
`authenticate_receipt` and `require_scoring_authority` **before** writing it create-only, mode 0600, into the service home) and `launch`
(`load_receipt` requires the canonical file the assembler wrote, then the launcher's locked launch). `tools/s4_service_entry.py` accepts exactly
`<bindings|assemble|launch> S4-RUN-001`, only from the deployed checkout, as the service account, with an allowlisted environment, no terminal, isolated
Python, and prints an outcome-free report. `owner-launch-s4.sh` is a dry run by default; `launch` also needs `CONFIRM=S4-RUN-001`.
Tests: `CO5ServiceEntry` (4), `CO5SyntheticHandoff` (7, complete invented deployment-to-launch chain with the real validators, owner-authorization
refusals, and a proof that no value is read), `CO5LaunchWrapperRehearsal` (5).

## 3. Integrated verification

* **Regression retaken at the implementation commit on a clean tree:** all 17 win32 modules (Windows venv, Python 3.12) and all 6 linux modules (clean clone
  on WSL ext4, Python 3.10.12), 23 records, 0 FAIL, 0 ERROR. Records: `final-controls/closure-001/test-records/closeout-001/{win32,linux}`. On Linux
  the shell rehearsals are exercised (120/120 passes in `test_ir011_s4_final_controls`, 0 skipped); Windows skips POSIX-only tests as before.
  One first attempt of `test_ir011_s2` ran without the repository root on the module path and errored; it is preserved as
  `test-records/closeout-001/not-evidence-attempt1/` and is not evidence; the rerun passed (35/35).
* **Matrix r8** (`final/amended-core-traceability-matrix-r8.json`, sha256 `b33d842f4395a5d54fdd013d9634405375355571f479ec471f8b6cab0c17c6c2`): generated by the
  unchanged r6 generator in matrix mode from the 23 new records; `validate_matrix` passes (197 rows, 0 blockers, 23 recorded test runs, one record per
  reviewed (platform, module) pair). The launcher binding `REPO_PATHS["traceability_matrix"]` points to r8 in the implementation commit. r7 is retained and
  superseded (its records were taken at an earlier implementation commit).
* **Test teeth:** 18 mutations of the Python repairs and 13 of the shell scripts were applied one at a time; every one is caught by the new tests, with
  one accepted equivalent mutant (the assembler's early ABSENT check, redundant with `_evidence_bytes`). A first mutation harness gave false catches
  because `env -i` broke every test; it was fixed and now requires a baseline PASS before it counts a catch.
* **Concurrent refresh/admission refusal, failed refresh, failed report publication:** `CO1OperationsLock`, `CO3RefreshRehearsal` and `CO4PreflightRehearsal`
  (names and results in `closeout-tests-linux.txt`).

## 4. Owner action sequence

See `owner-runbook.md` (one consolidated runbook; the r1 scripts are withdrawn, see `deployment/SUPERSEDED-r1-scripts.md`).
In order: refresh to `<E>` (dry run, apply) → FIXED_ROOTS preflight (dry run, apply) → return the reports → documents-only publication `<F>` and refresh to
`<F>` → `bindings` → **your separate scoring decision** (record, own approval commit `<A>`, refresh) → `assemble` → `launch`. Stop after any `RESULT:` line
other than success.

## 5. Remaining limitations

* The refresh script's QUARANTINED path (rollback itself failing) has no dedicated rehearsal; the rollback-success path does.
* No script was run as root, on `/srv/iracs-s4`, under real `runuser`, or with real Landlock confinement. All were rehearsed as written on invented trees by a
  non-root user. The first real execution is the owner's.
* Root and the owner's escalation are trusted; the lock excludes registered operations from one another and is not a defence against a hostile root.
  `/run/lock` is recreated empty after a reboot; the preflight and launch scripts recreate and verify it, the refresh script creates it.
* The restricted entry narrows the intended invocation; it is not a security boundary against code already running as `iracs-s4`.
* The preflight of the repaired implementation does not exist yet (it needs the owner's refresh and run), so the matrix and receipt of the real run cannot
  be completed before the steps in the runbook.
* No claim is made about the outcome, the values or the scientific content of S4.
