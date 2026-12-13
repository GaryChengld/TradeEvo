# IR011-S4 AC-A5 minimal execution binding repair: results and handoff for targeted verification

Status: **AC5_BINDING_REPAIRED_READY_FOR_TARGETED_VERIFICATION. Scoring is not authorized.** AC-A1 to AC-A4 are accepted and were not reopened. No owner
record, authorized receipt, sudo, production launch or historical value access exists or occurred. No security or authentication mechanism was added,
no deployment infrastructure was redesigned, and no scientific definition, threshold, estimator, gate, verdict or protocol changed.

* Audit baseline: `e982225d24f3c5d377d5873a7f925037e1653def` (focused final acceptance audit, BLOCKED on this one finding).
* Implementation commit: `cc8d40c2cf0f0a73d37310fd31290b7f670dde15` (four files; clean tree for every record below).
* Evidence commit: the commit that carries this file (named in the final report).

## 1. The defect, reproduced

The runbook reads the bindings at the documents-only preflight publication commit **F** and adds the owner's record in its own approval commit **A**, so
the record names F (valid: F is an ancestor of A and no implementation path changed). Assembly copied the launcher's current HEAD (A) into the receipt.
The parent admitted that through its ancestry rule. The confined evaluator has no repository and admits only the receipt's own commit, so it refused the
record that named F, after the run id was reserved and the value copies staged.

`repro-ac-a5.py` builds an invented real Git history with distinct I (implementation), F and A, writes the owner record naming F, and prints what each stage
does, using the production predicates (the real assembler, the parent gate, the real work-order builder and the real child gate, over a JSON round trip,
with a staged copy of the record). Before the repair (`repro-before-repair-output.txt`):

```
assembly           WRITTEN
receipt_binds      5dc897d3...   (= A)
parent_gate        ADMITTED
confined_gate      REFUSED: owner scoring authorization record is not valid: owner record binding implementation_commit differs from the independently derived expectation
RESULT: INCONSISTENT: the owner-approved sequence does not complete
```

The audit's own probe was also replayed unchanged at the baseline (`probe-before-repair-output.txt`): same three lines (parent admits, child refuses,
control passes). It is not replayed after the repair because its line `receipt["bindings"]["implementation_commit"] == a` asserts the defect itself.

## 2. The repair (four files, no new mechanism)

1. `s4_authorize.assemble_from_trusted` reads the implementation commit from the exact authenticated owner-record bytes (`_evidence_bytes`, already
   hash-checked) and `build_receipt` carries that commit in the receipt. The existing record validation still decides whether it is acceptable: an
   ancestor of the running commit with the implementation paths unchanged since, and an approval commit that descends from it.
2. `s4_launcher.authenticate_receipt` (production): the receipt must carry the same implementation commit as the record. Both gates run this function, so
   the parent and the confined child apply the same rule and a mismatched receipt is refused before any reservation, not after.
3. `s4_locked`: the child's gate and the work order are now named functions (`child_gate`, `work_order`) with unchanged behaviour, so the regression
   drives the production predicates instead of a copy. The order's commit is the receipt's, which is the owner-approved commit.
4. `s4_launcher.REPO_PATHS["traceability_matrix"]` points to revision r9.

The preflight, package, environment and other bindings were already consistent between F and A (the package identity hashes file contents, and the
implementation paths are identical at both commits).

## 3. After the repair

`repro-after-repair-output.txt`: assembly writes a receipt that binds F, the parent gate admits it, the work order carries F, the confined gate admits
it, `RESULT: BOTH GATES ADMIT THE OWNER-APPROVED BINDING`. Both authorization gates therefore accept the same correctly bound record and receipt.

## 4. The regression (class `AC5ImplementationBinding`, in the existing required module `test_ir011_s4_final_controls`)

Invented real Git history; a reservation or a value read fails the test.

* `test_the_documented_f_to_a_sequence_is_admitted_by_assembly_the_parent_and_the_confined_evaluator`: distinct I/F/A; assembly, receipt, parent gate, work
  order and confined gate all carry and admit F.
* `test_a_record_naming_the_implementation_commit_itself_is_admitted_by_both_gates`: the record names I; both gates admit I.
* `test_a_record_naming_a_commit_whose_implementation_has_changed_since_is_refused_at_assembly`: changed binding, nothing written.
* `test_a_receipt_that_does_not_carry_the_commit_the_owner_named_is_refused_by_both_gates`: a receipt carrying A (the old behaviour) or I is refused by the
  parent and by the child.

Against the unrepaired code the class fails (3 failures, 1 error: the receipt binds A, the record-naming-I case is refused by the child, and the
mismatched receipts are not refused at the parent); with the repair all four pass (`regression-tests-linux.txt`).

## 5. Regression evidence retaken and matrix r9

* All 17 win32 modules and all 6 linux modules (clean clone on WSL ext4, Python 3.10.12) were retaken at `cc8d40c` on a clean implementation tree:
  23 records, 0 FAIL, 0 ERROR; win32 430 PASS / 79 SKIP (POSIX-only tests), linux 258 PASS / 0 SKIP. The totals are exactly the previous 426 and 254
  plus the four new tests. Records: `final-controls/closure-001/test-records/ac-a5-repair-001/{win32,linux}`.
* Matrix r9 (`final/amended-core-traceability-matrix-r9.json`, sha256 `568422ffa5dea3bf2c070859e3bf32499b3aa36b3591fe4beb363a08a72b81aa`): the unchanged r6
  generator in matrix mode over the 23 new records; `validate_matrix` passes (197 rows, 0 blockers, 23 recorded test runs, one record per reviewed
  (platform, module) pair). r8 is superseded (its records name `5770ceb`).
* The three owner scripts are unchanged; their LF SHA-256 values in the closeout runbook still hold.

## 6. Owner runbook disposition

The documented sequence is unchanged and is now supported end to end: bindings at F, the record in approval commit A, `assemble` at A (the receipt carries
F), `launch`. `<E>` in `../owner-runbook.md` is the evidence commit named in the final report of this repair, not the earlier `508b4a4`; every earlier
preflight, matrix and receipt for the old package identity is superseded because the implementation paths changed. Everything else in the runbook
stands.

## 7. Targeted verification requested

Only this regression: (a) run `repro-ac-a5.py` and the four `AC5ImplementationBinding` tests; (b) confirm the child gate and work order extraction in
`s4_locked.py` preserve behaviour (the locked Linux records and the closure module are the evidence); (c) confirm r9 validates.

## 8. Remaining limitations

The parent-side owner-record provenance check (`_owner_record_provenance`) is skipped in the confined child by design (the child has no repository);
the child instead relies on the parent's proof plus the commit equality above. The first real execution of the owner scripts, the untested refresh
rollback-failure branch and the absence of a real preflight of the repaired build are unchanged from the closeout and remain the owner's to carry out.
