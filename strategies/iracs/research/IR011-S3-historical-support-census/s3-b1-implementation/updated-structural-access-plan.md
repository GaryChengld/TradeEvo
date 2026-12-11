# Updated structural access plan (supersedes the S3-A plan where they differ)

Receipts, the broker and the runner now enforce this plan in code (`s3_receipts.py`, `s3_broker.py`, `s3_runner.py`).

1. **Structural receipt** (STRUCTURAL_METADATA, optionally GUARD_STATUS). Identities, sizes, SHA-256 hashing under D10, key sets and counts, manifest generation. It can never carry path values, and no value row is opened.
2. **Census receipt** (FORECAST_SUPPORT, GEOMETRY, RELEASED_HISTORICAL_PATH_VALUES, optional GUARD_STATUS). It binds the passed structural receipt identity and a preflight hash. Value access is limited to: dates strictly before the decision date; registered release lineage; release available before the decision; membership in the sealed selected set of that decision; exact date, clock, side, horizon and inputDigest checks. Dates are processed chronologically; the value ledger is never loaded whole; current and future realized values are never exposed.
3. **Always denied:** evaluation envelopes, DELAY5, evidence kinds, R1 and R2 forecast rows (skipped unread), the UNTIL_1545 horizon in gates.
4. **HISTORICAL tier** receipts are refused by the code in S3-B1 (`HISTORICAL_EXECUTION_ENABLED = False`). Enabling needs a separate owner authorization and a code change.
5. **Resolved S3-A contradictions:** structural inspection is metadata only; derivation from released path values belongs to the census receipt only.
6. **Environment:** WSL2 with Landlock and seccomp (D11), granting only the manifest-listed files needed. See the isolation section of the README.
