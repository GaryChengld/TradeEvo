# S3-B2 prerequisites, S4 completeness and blockers

Nothing here is authorized. Real artifacts stay unopened until a separate owner receipt exists.

## Before S3-B2 (real structural inspection)
1. Owner-authorized structural inspection receipt (draft v3), with the final S3 integration commit bound. A receipt never authorizes itself.
2. Real manifest generated from inherited sealed inventories: exact files, sizes, SHA-256, day and release lineage for forecast, support, geometry, values and guard.
3. Manifest declarations: `value_contract`, and `exact_quantile_capability` for R0, REF and RALL, read from the schema only.
4. Real-schema checks recorded as findings: integer minutes versus HH:MM text; `limit` text and pool/profile values; support `ready` keys including REF-ALL; exact witness fields in every quantile cell; value-row `source` versus support `inputDigest` relation.
5. Repeat the WSL2 Landlock and seccomp isolation test on the real manifest and set `os_isolation_tested` only then.
6. Owner confirmation of the supported-population flag and of the exact-order-mismatch classification.
7. Enabling HISTORICAL execution is a separate code change after the above.

## Before S3-C (census) and S4 (scoring)
- Census receipt (separate authority) with a passed structural receipt identity and preflight hash.
- Scoring receipt (separate authority, not implemented): traceability matrix regenerated for the amended core and final implementation commit at 100% coverage, independent verification completeness (blocker B6), separate owner authorization before any outcome artifact is opened.

## Blockers
- B2: receipts are unauthorized drafts.
- B4: REF per-cell guard UNRESOLVED, REF-ALL NOT_RECORDED (affected comparisons INCONCLUSIVE `GUARD`).
- B6: S4 traceability and independent-verification completeness.
- B5 (exact Q) is resolved by Amendment 001 for synthetic verification; real availability is confirmed only at S3-B2.
