# IR011-S4 run files: retention classes and access policy (closure-001, replaces the final-controls policy for FC-A5)

Applies to every locked or production S4 run. The earlier policy (`final-controls/protected-exports-retention.md`) stays as the record of what was reviewed; this document supersedes it and is the one the code mirrors (`s4_launcher.FILE_CLASSES`, `PROTECTED_FILES`, `RESTRICTED_FILES`, `FAILURE_FILE_CLASSES`). The seal and the launch manifest of every run carry the classes, so a run cannot be accepted under different ones.

## Access boundary

Under the dedicated service account (`iracs-s4`, see `deployment-runbook.md`) the run directory, the work area and the diagnostics are owned by that account with mode 0700 or 0500 and files 0400. The interactive operator account is a different uid with no membership in the service group, so the kernel denies it every path below. This is demonstrated on the deployed layout by `tools/deploy/s4-operator-denial-probe.sh`. A root or OS administrator is trusted and is an accepted limitation; so is the owner's own sudo.

## Classes

| Class | Meaning | Files |
|---|---|---|
| `OWNER_REVIEW_PUBLISHABLE` | aggregates, identities and decisions; may enter research evidence only after the owner reviews it | `COMPLETION-SEAL.json`, `launch-manifest.json`, `receipt.json`, `result.json`, `verification-report.json`, `FAILURE.json` |
| `RESTRICTED_OUTCOME_FREE_PRIVATE` | outcome-free but the verifier's private input; never published | `verifier-inputs.json` |
| `PROTECTED_OUTCOME_NEVER_EXPORTED` | historical outcome magnitudes; never leaves the run directory | `verifier-outcomes.json` |
| `PROTECTED_CHILD_OUTPUT_NEVER_EXPORTED` | raw stdout and stderr of the evaluator or verifier after a failure | `runs/.diagnostics-<run>/`, then `<run>.FAILED/diagnostics/` |

## The seven mandatory files of a completed run

| File | Class | Rule |
|---|---|---|
| `COMPLETION-SEAL.json` | `OWNER_REVIEW_PUBLISHABLE` | hashes of the six other files, run id, mode, confinement, bindings digest, package, environment and manifest identities, the protected, restricted and class lists; written last |
| `launch-manifest.json` | `OWNER_REVIEW_PUBLISHABLE` | the identities the run was launched against and the retention classes |
| `receipt.json` | `OWNER_REVIEW_PUBLISHABLE` | the authorized scoring receipt |
| `result.json` | `OWNER_REVIEW_PUBLISHABLE` | verdicts and diagnostics; publishable only after the owner's review |
| `verification-report.json` | `OWNER_REVIEW_PUBLISHABLE` | the independent verifier's report, its limitations and the performed-check counters |
| `verifier-inputs.json` | `RESTRICTED_OUTCOME_FREE_PRIVATE` | registry, projection and sealed decision identities used by the verifier (per-date clock, side and model-support rows). Outcome-free, yet private: it stays in the run directory, is shown to the independent audit only on the owner's approval, and is never copied into the repository, a log, a chat or an artifact. Only its SHA-256 may be cited |
| `verifier-outcomes.json` | `PROTECTED_OUTCOME_NEVER_EXPORTED` | per-key gate-horizon outcome cells and the fifth-horizon state. Never copied anywhere; only its SHA-256 (seal and verification report) may be cited; statistics derived from it are published only through `result.json` after owner review |

## Failure and interruption evidence

* `FAILURE.json` records the stage, the error type and a fixed message. Arbitrary exception text from a child process is **never** written into it, into the verification report of a failed run, or into a log: it is reduced to its type and a digest. Raw child output is written only to `runs/.diagnostics-<run>/` (directory 0700, files 0400) and is attached unchanged to `<run>.FAILED/diagnostics`.
* Files staged before an interruption keep the class of their name in the published run (`verifier-outcomes.json` stays protected in `<run>.FAILED/`).
* A reservation (`.reserved-<run>`), a completion ledger (`.completion-<run>.json`) and a post-seal note (`.post-seal-note-<run>.json`) are identities and states, class `OWNER_REVIEW_PUBLISHABLE`.
* The staged value copies in the work area are removed at the end of every run, on success, failure and recovery, after the children are proved stopped.

## Never published

Raw value records, per-key gate cells, fifth-horizon magnitudes (`observedMae`, `mae`, `bp` of `UNTIL_1545`), staged value copies, child process output and the contents of `verifier-inputs.json`.

## Retention

Keep the sealed run directory for as long as the run is cited, so verification can be repeated by an independent re-run (`verify_completed_run(..., reverify=roots)`). Deleting a protected or restricted file is an owner decision recorded in the decision log; the seal and the report remain, and the run is then verifiable by hash only. Failed and interrupted runs are never deleted automatically and never retried: the reservation stays and the run id stays spent.

## Publication of a run

In order: a sealed run that passes `verify_completed_run` against independently derived expectations and the seal digest the owner recorded outside the run directory (the completion ledger `runs/.completion-<run>.json`, or the owner's own record), or that an independent re-run of the pinned verifier reproduces; the owner's review of `result.json`; an index entry that cites the seal hash.

## Owner decision requested

Approval of this policy, in particular the classification of `verifier-inputs.json` as private and the handling of diagnostic logs. Until the owner approves it, no S4 outputs are published.
