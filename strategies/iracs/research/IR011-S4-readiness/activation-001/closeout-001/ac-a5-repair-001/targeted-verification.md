# Targeted AC-A5 verification

**AC_A5_VERIFIED_READY_FOR_OWNER_DEPLOYMENT**

Reviewed baseline `e982225d24f3c5d377d5873a7f925037e1653def`, implementation `cc8d40c2cf0f0a73d37310fd31290b7f670dde15`, evidence `5f1a6de5ae44fc63273053695b21deef00f34eb9`.

- Ran `repro-ac-a5.py` in the approved Windows Python 3.12 environment. With distinct invented implementation, preflight publication and approval commits, the record, receipt and work order all carried the owner-approved preflight publication commit. The parent and confined receipt gates both admitted it after the work order JSON round trip.
- Ran all four `test_ir011_s4_final_controls.AC5ImplementationBinding` tests: 4 passed, 0 skipped (11.788 s). The tests cover the documented F-to-A handoff, direct approval of I, refusal when implementation paths changed, and refusal by both gates when a receipt carries a commit other than the approved one.
- Compared the locked runner before and after extraction. `child_gate` passes the same mode, run, receipt and trusted context to authentication with the same receipt/work-order commit equality predicate. It remains after confinement and before outcome-free checks and loading. `work_order` preserves the fields, JSON normalization and exclusion of the evidence-byte snapshot. It remains after input staging and before evaluator startup. The intentional admission change is carrying and enforcing the same owner-approved identity.
- Independently validated matrix r9 (SHA-256 `568422ffa5dea3bf2c070859e3bf32499b3aa36b3591fe4beb363a08a72b81aa`) against the pinned reviewed inventory and real Git ancestry. Result: 197 rows, 179 mapped, 77 independently verified, 12 deferred, 66 carried rows reconciled, 0 blockers. All 23 cited record hashes, clean-tree flags and implementation identities matched. Recorded results: Windows 430 PASS / 79 SKIP; Linux 258 PASS. The full regression and locked Linux runs were reviewed from the published records.
- Reviewed the implementation and evidence diffs. The only production changes are to receipt assembly, gate binding, work-order extraction and the matrix path. Scientific logic, protocol, S4 configuration, reference resampler and verifier are unchanged.

AC-A1 through AC-A4 were outside this verification. No implementation edits, historical outcome access, production scoring or sudo. The documented deployment and separate owner authorization steps remain pending.
