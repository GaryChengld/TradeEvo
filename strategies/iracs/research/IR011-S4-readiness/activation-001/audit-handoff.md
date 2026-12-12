# Independent-audit handoff — IR011-S4 activation change 001 and deployment controls

Scope: **only** this activation delta and the deployment controls named below. Out of scope, and unchanged since `4cf0847`: every scientific definition, threshold, estimator, gate, verdict rule, the S1 protocol documents, the S4 configuration, the verifier, the reference resampler, RUN-006, the G1 lineage, the locked-execution implementation (`s4_locked.py`, `s4_fsafe.py`, `s4_deploy.py`) and the provisioning evidence. Nothing here is a request to authorize scoring.

Baseline: `0850b1a` (published deployment files). Implementation commit: `17e8e777a8d52746cd597f5a455d31f00573154a`. Reproduce the delta: `git diff 0850b1a 17e8e77 -- strategies/iracs/src strategies/iracs/tools strategies/iracs/tests` (7 files, +403 −51 lines including tests). Results and numbers: `activation-results.md`.

## 1. Claims to verify (each is testable from the repository)

| # | Claim | Where to look | How to falsify |
|---|---|---|---|
| A1 | The flag is the only enablement and grants nothing alone. A PRODUCTION launch needs, in this order: trusted evidence (matrix, preflight, G1 lineage, owner record present), then a receipt that passes `authenticate_receipt`, then the parsed owner record, then the scoring-class validator. | `s4_launcher.py` `launch` (steps 2–3 precede `_outcome_free_steps` and `reserve_run`), `authenticate_receipt` (PRODUCTION branch) | Find a path to `reserve_run`, `_outcome_free_steps`, `run_locked` or a value read that skips the gate; or a receipt that opens it without the owner record |
| A2 | `require_scoring_authority` checks every item the launcher checks and is independent of it, and refuses when it is not given the registered context. | `s4_receipts.py` | A receipt the validator accepts but the registered scope, run, grant, field scope, binding set or owner-record hash would reject; a call path that omits the context |
| A3 | A receipt cannot supply its own trust: the owner-record hash, every binding and the implementation commit are compared with values the launcher derived (`trusted`), never read from the receipt. `ABSENT` never equals a hash. | `s4_receipts.py` authorization branch; `authenticate_receipt` | A binding or the record hash taken from the receipt |
| A4 | The S3 validator still refuses the scoring class; the S3 historical-execution constants are unchanged. | `s3_receipts.py` (untouched) | A change to it, or a scoring receipt it accepts |
| A5 | `validate_preflight` still requires zero outcome reads, now also `boundary.value_files_opened == 0`, `scoring_started is False`, `outcomes_classified is False`, and refuses a flag state that differs from the validating implementation. | `s4_trust.py:261-` | A preflight with a read, opened file, started scoring, or a mismatching flag that validates |
| A6 | The preflight tool writes to the service home only, create-only, and the receipt builder writes only an UNAUTHORIZED draft that both gates refuse. | `tools/s4_final_controls.py` `preflight`, `receipt`, `write_new` | A write into the deployed checkout, an overwrite, or a builder path that sets `AUTHORIZED` or grants |
| A7 | No scientific file changed. | `git diff 4cf0847 17e8e77 --stat -- strategies/iracs/src strategies/iracs/tools strategies/iracs/tests strategies/iracs/config` lists only the seven files of `activation-results.md` §1 | Any other path |
| A8 | The matrix is the reviewed one. | `s4_trust.validate_matrix` against the pinned `config/ir011-s4-reviewed-evidence.json` (SHA unchanged, pinned in the launcher); the 23 records are at one clean head | Matrix r7 accepted with a missing, duplicated or unreviewed (platform, module) pair; a record from a dirty tree |
| A9 | Omitting the new matrix real-artifact reference is consistent with the registered requirement (see `activation-results.md` §4), and a matrix that cited the preflight would be circular. | `README.md` of the S4 readiness folder (3 units), `generate_ir011_a001_matrix.py:38`, `s4_preflight.py:74`, `s4_launcher.py` `REPO_PATHS` | A registered requirement that names the FIXED_ROOTS preflight as S4-NOW evidence |

## 2. Tests that carry the claims (invented data only; run with `python -m unittest` from `tests/`)

* `test_ir011_s4_final_controls.AC1ActivatedScoringGate` (9 tests): gate opens only with every registered element and refuses 47 enumerated receipt defects at the launcher gate and, separately, at the scoring-class validator; the flag is necessary and not sufficient; every owner-record defect (missing file, not a fenced object, another run, another binding, another scope, widened grants, not the owner, implied approval, another implementation) refuses; every refusal through `launch("PRODUCTION", ...)` happens before any value read and before any reservation (sentinels on every later step, a counter, an empty runs directory) while a positive control stops exactly at the first sentinel; production launch still takes no caller roots, verifier or confinement; the S3 validator keeps refusing the scoring class; the receipt builder writes only an unauthorized draft refused by both gates and never overwrites; the preflight is written to the service home and never inside the checkout.
* `FC3TrustedEvidence` preflight cases: flag mismatch, non-boolean flag, value file opened, scoring started, outcomes classified, boundary missing.
* `test_production_mode_refuses_every_receipt_and_reads_nothing` (existing, cited by the matrix) and `test_the_launcher_is_enabled_but_grants_nothing_without_the_owner_record`.

Suggested mutation checks for the auditor: make `require_scoring_authority` return without checking (the validator test must fail); compare the receipt's own record hash instead of `expected` (A3 tests must fail); drop the `boundary` conditions (the preflight cases must fail); move `reserve_run` before the gate (the sentinel test must fail).

## 3. Deployment controls to review

* `owner-refresh-code.sh` (SHA-256 `d04cc232…e2f5`): fast-forward only, refuses while a run is reserved or `work` is not empty, never touches `inputs`, `runs`, `work` or `home`, re-checks ownership, modes, links, tree equality and the service account's read access, runs the service self-test, reports whether implementation paths change, create-only report.
* `owner-run-fixed-roots-preflight.sh` (SHA-256 `7c78e368…b14d`): preconditions (deployed HEAD equals the named commit, clean tree, 151 and 148 files, `runs` and `work` empty, no earlier preflight in the home, destination absent), runs the tool as `iracs-s4` with `HOME` and the probe scratch directory set to the service home, copies the report create-only, verifies identity, summarizes the report. Both are dry-run by default and have been tested as an ordinary user on scratch trees only; neither has run as root.
* The pre-existing provisioning evidence (`4cf0847`…`30bf63e`) is not re-reviewed here.

## 4. Questions the agent could not settle and asks the auditor to judge

1. Is it acceptable that the S3 module keeps refusing the scoring class while the S4 validator accepts a fully bound S4 receipt? (Alternative: a single shared validator. Chosen against it to keep the S3 scope and tests unchanged.)
2. Is requiring the preflight's flag to equal the validating implementation's flag the right binding, given the flag is already inside the bound package digest?
3. Does the draft v9 builder's refusal proof (both gates, `implementation_ok` forced false for the validator) adequately show that a draft cannot be used?
4. The authorized-receipt assembler and the launch invocation do not exist yet; is leaving them to follow the owner's record the right order?

## 5. Known limitations

First real exercise of the owner-record parser and the validator is after the owner's record exists. Deployment scripts untested as root. The Windows tree is CRLF with LF blobs; identities are measured on Linux clones. Historical evidence generators that print the old "disabled" wording were not edited (`activation-results.md` §6).
