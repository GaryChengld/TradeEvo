# S2 Repair 002-B supersession record

Repair 002-B publishes new synthetic evidence in `repair-002-B/evidence/`. It does not delete or edit any earlier artifact. All of these remain in place unchanged:

| Artifact | Location | Relationship |
|---|---|---|
| Original S2 synthetic result, receipt, manifest, verification and 122-row matrix | `evidence/`, `traceability-matrix.json` | Preserved; superseded for implementation evidence by Repair 001 |
| Repair 001 result `8c0b18951ce32011bcf4651eae19de4f585f921f90635d35c05ce6c2546d0094`, decision seal `034488e41a7394630ccd78c5a68950ab6aafa0a125b318dd7e91d3e113a941aa`, prior matrix | `evidence/repair-001/` | Preserved. Its verifier lacked the reach Audit 001 found missing (AF-01); its schema is `-RESULT-1` |
| Audit 001 report, findings, 181-unit clause matrix, probes and their outputs | `audit-001/` | Preserved. Seed of the 002-B matrix |
| Repair 002-A report and targeted evidence | `repair-002-A/` | Preserved. Accepted bounded implementation corrections R3 to R9 |

## What the 002-B results replace

The 002-B results use result schema `IRACS-SEQDECISION-0.1-SYNTHETIC-RESULT-2` and two invented fixtures (see `report.md`). They replace the Repair 001 synthetic result as the **current** S2 synthetic evidence because Repair 002-A changed decision, identity and reporting behaviour (exact arithmetic, structural `NOT_EVALUABLE`, stream registry, LF stream identities, side-stream reuse, reason diagnosis) and 002-B added support flags to the decision seal. Identities are therefore not comparable with Repair 001 identities, and the difference is expected, not a regression.

| Fixture | Result SHA-256 | Decision seal SHA-256 |
|---|---|---|
| main (28 dates, 3 months, evaluable P4 branch) | `8c2ddbca0aa1b8005b1820f4bb4843ee39a943d73b01b5baaba0e424afb79dfb` | `62f57505f1a76f5ba9cbdd057395b2802fce2e95bb0c0a816b234b37a851046a` |
| small (12 dates, structural `NOT_EVALUABLE` P4 branch) | `4c9fcb822f0265555cbad27a6cbd33032985c7c5b9dfa5be964a292997597b2a` | `17693b5b367a9ccb78c0c9a346d231e00f584af22359391b61932ebf7ec5e465` |

The main result is stored gzip-compressed (`synthetic-result.json.gz`, deterministic, mtime 0). Its SHA-256 above is of the decompressed canonical bytes; the compressed bytes' SHA-256 is in `evidence/manifest.json`.

## Matrices

`clause-matrix-002-B.json` supersedes `audit-001/clause-audit-matrix.json` as the current clause-level view. The Audit 001 matrix, the Repair 001 prior matrix and the original 122-row `traceability-matrix.json` are retained unchanged.

No protocol amendment, registration change, or core document change is involved. The seven frozen core documents keep core hash `0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967`. S2 stays open: this record does not close S2, start the delta conformance audit or authorize S3.
