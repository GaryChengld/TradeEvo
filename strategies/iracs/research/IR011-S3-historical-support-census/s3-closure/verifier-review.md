# Independent verifier review and repair disposition

Numerical verification (re-deriving counts, decisions and witnesses from inputs) and access-control verification (proving only authorized, authenticated, earlier-dated inputs were read) are **different properties**. A strictly-earlier-date check alone proves neither authorization nor integrity.

## Review of the original verifier (as run on RUN-006, `independent-verification.json`)

| Property | Original | Finding |
|---|---|---|
| Confinement | none (ordinary Windows process) | not access-controlled |
| Manifest and file identity | manifest not recomputed, files not hashed | gap |
| Release lineage and availability | not checked | gap |
| Selected-path membership | date comparison; digest form failed in real data until `7c94ba88` | repaired |
| Field projection | records parsed in full | gap |
| Current/future value denial | by code path | not evidenced |
| Retained value rows | full rows cached | gap |
| Witness, joint, digest checks | present | adequate numerically |
| Audit completeness | not cross-checked | gap |

## Minimum bounded correction (commit `5b29e77d`, separate from the scientific implementation)

`tools/s3c_independent_verify.py`: recompute the manifest identity; SHA-256 and length of every read file against the sealed manifest; `release_index[d].lineage == registered_lineage` and `available_from <= decision day` for value files; field projection on load (dropped fields counted by name); compact value cache (anchor, source, joint, gate-horizon state and mae, only for earlier dates); value-row identity relation (`joint = sha256(canonical(["IRACS-RISK-VALUES-0.1", day, minute, contract, source]))`, twin rows agree, schema, COMPLETE state, monotone MAE); digest-form selected paths equal to the authenticated support `inputDigest`; audit-log identity, boundary and completeness cross-check; optional Landlock confinement. Tested on invented fixtures (`VerifierDigestForm` and the hardening tests in `tests/test_ir011_s3c.py`).

## Repeat verification on unchanged outputs

Confined run (WSL ext4, Landlock ABI 3) on the unchanged RUN-006 outputs: **PASS**, full calendar, 148 dates, completion marker verified, totals match, manifest identity recomputed and matched, audit 366,436 entries with no issues, 0 support reads beyond own day and digest lookups, value file sets equal to the verifier derivation per date. Reads by kind: forecast 148, geometry 148, support 291, values 143. Three denial probes (other worker file, system file, repository file) returned errno 13. Wall time 1:38.89, peak 99,040 kB. Output: `run-006/independent-verification-confined.json` (sha256 `10663ed3...b38fb3b8`); the original is untouched. Census-artifact hashes before and after: `run-006/confined-census-artifact-hashes-after.txt`, no change.

## Limits that remain

- The OS grants the process all staged artifacts at once; chronological order is enforced by code plus the audit, not by the kernel.
- Confinement is file-level, not field-level: geometry files contain credit fields that are parsed before projection (fields dropped on load are counted, e.g. `rawNetCredit` 7,104).
- The staged copies are authenticated by hash, but staging itself is a trusted step.

## Disposition of the original failure

The `7c94ba88` fix (digest-form selected paths) is retained, as is the original failure record. The final confined verification report binds to the **verifier commit `5b29e77d`**, not to the census commit `650fb620`, which did **not** contain either fix. No census artifact changed.
