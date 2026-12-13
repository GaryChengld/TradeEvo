# IR011-S4 focused final acceptance audit

**BLOCKED**

Baseline `1f0a240a8a037d9abbfcfe015e6ee166a834abcf`, implementation `5770cebeb0ca6097e29b91ae5c312a201491bc81`, evidence `508b4a4cf8c15d95dd3c9b9a7ed3d49bd178bcb9`. This review assumes the owner, local administrator and authorized environment are trusted. It concerns whether the documented sequence can complete one frozen run, with the existing scientific rules. No implementation changed. No historical outcomes, privileged commands or production scoring were used.

## Material blocker: AC-A5 parent and confined evaluator disagree on the approved commit

The consolidated runbook obtains bindings at the documents-only preflight publication commit F, then adds the owner record in its own approval commit A (owner-runbook.md:90-118). The record therefore names F. This is valid: F is an ancestor of A and the implementation paths are unchanged. At A, `s4_launcher.py:465` derives the current HEAD as the implementation binding. `s4_authorize.py:55-65,156-164` copies that current value into the receipt. The parent accepts the owner record at F through its ancestry check (`s4_launcher.py:371-378,701-715`).

The locked evaluator checks again. Its implementation callback accepts only the receipt's own implementation commit, A, which is also the commit placed in its work order (`s4_locked.py:115-119,414-415`). The owner's record names F. Neither equality to the child's trusted A nor the child's callback admits F (`s4_trust.py:255-258,418-422`). The published handoff test uses one implementation value and a launcher stub that stops at the parent gate (`tests/test_ir011_s4_final_controls.py:1755-1831`). The ordinary locked decoy does not exercise this production owner-record binding.

**Concrete impact.** The documented owner-approved run can pass assembly and the parent gate, reserve its one run ID, and copy the authenticated value files into private staging before the evaluator refuses (`s4_launcher.py:1499-1511`, `s4_locked.py:294-299,407-419`). It stops before outcome parsing or scoring, but the attempted official run is consumed as a failure. This is a reliability issue in ordinary use with trusted actors.

**Minimum repair.** Have assembly select the exact implementation commit in the authenticated owner record, after verifying the existing unchanged-path ancestry rule, and use that identity consistently in the receipt and the child work order. Alternatively, pass the exact owner-approved ancestor already validated by the parent to the child, while retaining the current receipt-commit check. Add a targeted regression with distinct I (implementation), F (preflight publication) and A (owner approval), an unmodified positive control through both production admission gates, and a changed binding negative. Run it on invented inputs before final deployment. Refresh the affected implementation evidence and bindings. Do not compensate by changing the owner record after approval or trying the production launch to see what happens.

## Closure findings that pass

| Finding | Acceptance |
|---|---|
| AC-A1 | Trusted matrix, preflight and owner record bytes are captured once, rehashed before parsing, and the same bytes are staged. Parent verifies the separate approval commit. Refresh and supported production admissions share the operations lock. Original owner-record byte drift is refused and the unmodified control passes. |
| AC-A2 | The preflight checks the named run, typed zero reads and opens, false classification/scoring/bootstrap/census flags, flag state, deployment and operator denial, and matching measured/bound identities. The generator validates its own output before admission publication. Original contradictory report is refused and the unmodified control passes. |
| AC-A3 | Refresh r2 stages and verifies the exact descendant before swapping under the lock, checks command failures, and documents rollback/stop states. Review relied on the retained Linux scratch rehearsals for swap and rollback. No material new defect found within the trusted-owner scope. |
| AC-A4 | Preflight report transfer reads under service authority, verifies the digest, checks admission and deployment postconditions, and publishes exclusively with an explicit status. Prior root path-read and false-success defects are addressed. The published Linux scratch rehearsals cover transfer failures. |
| AC-A5 | The restricted entry, private canonical create-only receipt and explicit launch confirmation are in place. The runbook sequence has the two-commit failure above. Closure is withheld for that reason. |

## Scientific scope and evidence

The scoped diff has no changes to the registered protocol, S4 configuration, policy/estimation modules, bootstrap, reference resampler or statistical verifier. The launcher and confined wrapper changes concern receipt evidence, locking and staging. No change to scientific behavior was identified on an admitted execution path. Previously accepted scientific and evidence limits remain in force.

Matrix r8 exact SHA-256 `b33d842f4395a5d54fdd013d9634405375355571f479ec471f8b6cab0c17c6c2` passed the actual validator with real Git ancestry on the reviewed evidence checkout. All 23 record digests, clean flags, implementation heads and totals reconcile. Counts: 197 rows, 179 mapped, 77 inference-required, 12 deferred and 66 carried independent-evidence rows. Retained Windows records show 426 PASS and 79 SKIP. Linux records show 254 PASS. They support the exercised cases, with the launch handoff gap identified above.

Independent execution used the approved Windows Python 3.12 venv. The original probes both refused and both unmodified controls passed. In the targeted closure suite, 23 tests passed and three POSIX-only tests skipped. The audit probe used a temporary invented Git history and the real assembler and receipt validator, with the exact confined callback condition and sentinels against reservation and value lookup. It reproduced the F/A refusal and verified a same-binding positive control. The Bash syntax checks and all three owner-script LF digests passed. Native Linux rehearsals were reviewed from existing evidence. WSL enumeration was denied in the audit environment.

## Owner runbook disposition

The refresh, fixed-roots preflight, report publication and separate approval sequence is otherwise practical. The owner should hold the deployment of this package for scoring until the handoff is corrected and re-reviewed. After correction, prepare the exact refreshed commit, use the documented dry runs, publish the validated fixed-roots preflight, then request explicit written approval for one run. Assemble and launch only after that decision. Treat any failure or incomplete run as a stop, preserve the report and reservation, and use the existing verification requirements before citing a result. The untested rollback-failure branch and first use on the real deployment remain documented operational limitations. No additional authentication requirement is imposed.
