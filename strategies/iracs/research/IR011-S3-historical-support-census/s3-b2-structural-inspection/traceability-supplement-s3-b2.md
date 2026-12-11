# Amended-core traceability supplement: S3-B2 structural code

Scope: only the code added or changed for S3-B2 structural inspection. This is not the S4 traceability matrix and does not claim S4 completeness (blocker B6 stays open). The amended core is `aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200`; the S2 matrix `b30ba3e7...3f16` (revision 1 core) is unchanged and still needs its amended-core regeneration at S4.

| Code | Amended-core clause or owner condition | What it does | Targeted test |
|---|---|---|---|
| `s3_broker.py` per-kind roots (`_kind_root`, role-aware `_file_for`) | SD-STA-1 (inputs only through registered artifacts); continuation section 1 | Roots relative to the base root; absolute, drive, backslash and `..` roots refused; per-date records file chosen by role, duplicates are an integrity error; symlink and root escape refused | `test_ir011_s3b2.PerKindRoots` (10) |
| `s3_broker.py` structural manifest scope | SD-STA-7 boundary; continuation section 5 | A manifest with scope structural may not list value files | `test_ir011_s3b2_structural.ProjectionAndInspection` |
| `s3_broker.py` `StructuralFieldsCapability` | continuation sections 3 and 8; D6, D10 | Field-projected structural reads of forecast, support, geometry and ledger control records; never returns feature, quantile, path, price or value content | `test_projection_never_returns...`, `test_projection_refuses...` |
| `s3_receipts.py` written-approval structural receipt | continuation section 6 | Null signature required, authorization-record hash and manifest identity taken from trusted expected values, tested isolation required, structural receipt can never grant value access, census stays disabled | `StructuralReceipt` (5) |
| `s3_guard_reader.py` | continuation section 4 (D02 exception) | Verifies the registered file pair against the sealed inventory; returns status strings of the registered path only; unrecognized status is UNRESOLVED; no model status copied to another | `GuardReader` (4) |
| `s3_structural.py` | continuation section 8; SD-STA-7 availability classes | Manifest builder without value files, coverage, join, reason-code, quantile-witness-availability and lineage inspection; reports mismatches, never repairs | `test_inspection_counts...`, `test_an_input_digest_mismatch...`, `test_a_broken_lineage_link...` |
| `tools/s3b2_*` | continuation sections 2, 3, 7 | Sealed-metadata manifest and derived geometry inventory builders, names-only schema probes, ext4 staging runner, decoy isolation probe | executed with evidence under `s3-b2-structural-inspection/` |

Deliberately outside this supplement: any change to variant, threshold, limit, conflict, persistence, comparison, margin, floor or bootstrap rules (none was made), and every census-time check on value content.
