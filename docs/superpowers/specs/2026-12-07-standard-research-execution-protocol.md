# Standard Research Execution Protocol (SREP)

**Status: APPROVED (user, 2026-12-07).** Aim: reduce routine human waiting without lowering integrity requirements.
It does not change the approval records of E008 or E022.

## 1. Eligibility
An ordinary research study with a bounded, frozen scope that: does not modify the production engine; does not access
sealed data; introduces no new research mechanism requiring staged review. Studies that change the production engine,
introduce a new mechanism or touch sealed data keep staged review.

## 2. Pre-authorization at design approval
When the Research Design is approved **and frozen**, the user may pre-authorize continuous execution of:
1. implementation, 2. synthetic tests, 3. provenance verification, 4. outcome-free coverage, 5. parity (if applicable),
6. formal scoring or diagnostic analysis, 7. the Final Research Report.
Every definition (populations, measures, groups, tolerances, classification rules) is frozen first.

## 3. Execution rules
- Order: **Verify Provenance → Parse → Analyze / Score.** No step may be skipped to save approvals.
- Each phase leaves its own result and audit record (create-only, UTF-8, LF, no BOM; a new file per run).
- Full SHA-256 values for every input and output; storage manifest verified at the end.
- Raw data are opened only inside the frozen file list.

## 4. Immediate STOP
Integrity failure; provenance mismatch; unexpected implementation defect; unauthorized data access; scientific
definition change; frozen-configuration mismatch; unapproved scope expansion. After a STOP: keep all records, report,
and wait for new authorization. Never change a formal definition, widen the scope or rescore to improve a result.

## 5. Local data gaps
A gap that does not stop the primary study is handled by the pre-registered rule (mark the question `UNANSWERABLE`
and report missing fields, affected counts, valid sample and distribution), without changing the definition.

## 6. After execution
One Final Research Review. These stay separate decisions: Development Baseline adoption; Development Baseline
rollback; formal strategy adoption; a closing commit (unless explicitly pre-authorized); push; sealed-data access;
production-engine modification.

## 7. Provenance without a commit
If a study has no authorized implementation commit, its code is bound by file SHA-256 values recorded in the runtime
record, and the missing clean-commit identity is disclosed as a limitation. It never substitutes for the stricter
clean-clone binding when a commit is authorized.
