# IR011-S4 protected verification exports: retention and publication restrictions

Applies to every locked or production S4 run. Delta audit 001 (A06) asked which files may persist, their access limits and what may be published as research evidence. A dot-directory and read-only attributes are not access control, so this document states the policy and the code enforces the parts it can.

## The mandatory completion set

A completed run directory contains exactly these seven files (`s4_launcher.MANDATORY_FILES`). The completion seal is written last and is the only completion marker. A directory with any other file set, or without a valid seal, is not complete.

| File | Content | Class |
|---|---|---|
| `COMPLETION-SEAL.json` | hashes of the six other files, run id, mode, confinement, execution package and environment identities, verification status | publishable |
| `launch-manifest.json` | the identities the run was launched against | publishable |
| `receipt.json` | the authorized scoring receipt | publishable |
| `result.json` | the run result: verdicts, diagnostics, `until_1545_diagnostic` (state only) | publishable after owner review |
| `verification-report.json` | the independent verifier's report, its limitations list and the digests it checked | publishable |
| `verifier-inputs.json` | registry, projection and sealed decision identities used by the verifier | publishable |
| `verifier-outcomes.json` | **protected**: the per-key gate-horizon outcome cells (historical outcome magnitudes) and the fifth-horizon state | **protected** |

## Protected export rules (`s4_launcher.PROTECTED_FILES`)

1. **Storage.** `verifier-outcomes.json` exists only inside the run directory on the fixed ext4 runs root. The run directory is mode 0500 and its files 0400, owned by the operator account. The seal lists it under `protected_files`.
2. **No copies.** It is never copied into the repository, into `research/`, into an analysis, a log, a chat or an artifact. Nothing in the engine copies it.
3. **Citation.** Research documents may cite only its SHA-256 (the seal and the verification report carry it). Statistics derived from it are published only through `result.json` after owner review.
4. **Confinement.** During a run the evaluator writes it into a private output directory; the verifier reads it from a staged read-only copy under a policy that grants no write access; neither can send it anywhere (no sockets, no exec, no write outside the output directory).
5. **Retention.** Keep it for as long as the run is cited, so the verification can be repeated. Deleting it is an owner decision recorded in the decision log; the seal and the report remain, and the run is then audit-verifiable only by hash.
6. **Access limit of this control.** The operator account that owns the run directory can read the file through the operating system. The policy above is enforced for the code that runs under Landlock, not against the operator. If operator-level separation is required, the owner must run scoring under a dedicated account (an owner decision, below).

## Not published, ever

Raw value records, per-key gate cells, fifth-horizon magnitudes (`observedMae`, `mae`, `bp` of `UNTIL_1545`) and the staged value copies. The staging directory is removed when the run ends, on success, failure or interruption (`recover_interrupted` removes a left-over work area after an audited check).

## Publication of a run

Publication into research evidence needs, in order: a sealed run that passes `verify_completed_run` against independently derived expectations; the owner's review of `result.json`; an index entry that cites the seal hash. Failed and interrupted runs keep their `FAILURE.json` and are listed in the index as failed; marker absence stays decisive.
