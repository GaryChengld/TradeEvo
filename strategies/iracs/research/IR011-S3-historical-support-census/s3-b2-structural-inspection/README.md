# IR011-S3-B2 structural inspection report

Status: **S3_B2_READY_FOR_REVIEW**. Structural inspection of authorized non-value artifacts only. No historical census, no policy evaluation, no value content, no SAFE or UNSAFE, no SEY or UEY, no bootstrap, no matching, repricing or backtest. `HISTORICAL_EXECUTION_ENABLED` stays `False`.

## Identities
| Item | Value |
|---|---|
| Structural implementation commit | `0c32613cda73ca1ae885d1c7a3ba430cb07c6418` |
| Protocol core / registration | `aa0a236a...a200` / `28e8ac9b...0e0b` (Amendment 001, registration commit `1ca4c2cd...`) |
| Authorization record | `6f0d6ef2027fbb5ac38ba15b87ad76be9603739d0e456ce2806987a85571e325` (preparation `cff3c738...`, continuation `bbd70de4...`); integrity hash, not independent authentication of the owner |
| Candidate manifest (accepted as preparation evidence) | `76fbd80aec5d7512610dea4b5ad0b123e2b56735d07f595e61ea57a517d99f17`; superseded by the final manifest |
| **Final artifact manifest identity** | `0d4634f5b9123d203dcabfc47c6fa0ca2fa31ecaa6b4e16ff8587b4cf5349b6c` (file SHA-256 `0fb0447a...cf09`) |
| Derived geometry inventory | canonical `7496789bb7d5689253abb541fa91095a4884d453cf6a6f277835103debbebe68`; status DERIVED_NOT_AN_INDEPENDENT_HISTORICAL_SEAL, bound to the C-S2 seal `131c1144...` |
| **Formal structural receipt** | `1d3a3e1d34dc1beca4939abb2eb2e6ef62e9f19027b040b96c65026a9410b93d`; authority STRUCTURAL_INSPECTION_ONLY; signature null; approval time 2026-12-11T19:43:00Z |
| Isolation evidence | `b0c06a19ced58ae29337e2177b8b104dfe8b6bc64e7ac28f71aad018938e972c` |
| Traceability supplement | `33d4c737...9709` (structural code only; not S4 completeness) |
| Census receipt draft v4 (unauthorized) | `5607bee563bd1c6edd9255f7ae9aa5a6ea85e5b0d82c93e182ecc1a41fef74d2` |

The receipt's expected identities were recomputed from the registered Amendment 001 files, the preserved authorization records, the final manifest and git, not read from the receipt. A structural receipt cannot grant value access, a signature, or census authority; a census receipt is still refused.

## Authorization dependency
Resolved without bypassing validation: manifest construction, source-identity checks and the real-manifest isolation test ran under the preparation authority. The formal receipt then bound the final manifest, the committed implementation and the actual isolation evidence (conditions A to G, all verified; see `structural-inspection-receipt.json`). `os_isolation_tested` was set only after the probe passed.

## Artifact integrity
148 dates, three artifact kinds: forecast 148, support 148, value 148 sealed identities. No findings: every inventory entry present, sizes match, each manifest hash equals its directory identity and the C-S4 identity, no duplicate identities, no symlinks, no path escapes. Staged and hash-verified by the launcher: 1,927 files, 520,521,747 bytes (forecast 296, support 296, geometry 296, ledger control 1,036, guard 3). Value files staged: 0. Geometry (derived inventory): 148 dates, 7,104 records, 113 dates resolved through commit markers and 35 original-run dates with one visible hash directory and no marker (hash and lineage checks still passed).

## Schema and join coverage (all counts exact)
- Calendar 148 dates, 2026-04-01 to 2026-11-24; 24 clocks per date, identical across forecast, support and geometry; rows per date: forecast 720, support 24, geometry 48.
- Forecast 106,560 rows: sides PCS and CCS 53,280 each; models R0, R1, R2, REF, REF-ALL 21,312 each; pool SHARED, profile B; limits 0.75, 1.0, 1.25 (35,520 each). Registered binding (SHARED, B, limit text `1.0`, R0, REF, REF-ALL): 21,312 expected keys, 21,312 present, 0 missing, 0 duplicates.
- Minute is an integer (minutes after midnight, 600 onward); limit is text `1.0`, not `1.00`; the model name is `REF-ALL` (the S3 predictor id RALL maps to it).
- Support: 3,552 rows, ready keys exactly R0, R1, R2, REF, REF-ALL (all boolean), contract IRACS-DATA-0.2, schema IRACS-FEATURES-0.4.
- Joins: forecast inputDigest equals the support inputDigest on 106,560 of 106,560 rows; forecast to geometry 106,560 of 106,560; 0 forecast rows without support.
- Geometry 7,104 rows: VALID/OK 6,560, UNKNOWN/NO_VIX 544; spot always a decimal string; ISD decimal on 6,560 and null on 544.
- Selected-path identity: each element is a [date string, integer minute, side string] triple; 48,736 forecast rows have nonempty selections (all SUPPORTED) and 57,824 have none.
- Reason codes: SUPPORTED 48,736; UNKNOWN/FEATURE_UNAVAILABLE 7,740; UNKNOWN/INSUFFICIENT_COMPARABLE_DATES 8,474; UNKNOWN/INSUFFICIENT_SUPPORTED_DATES 41,610. All map in MAP-2 with no unmapped pair; OUTSIDE_CONSTANT_SUPPORT, SOURCE_MISSING, NO_ANCHOR and EARLY_CLOSE do not occur. On the 21,312 registered-binding rows the producer reason agrees with the support record (eligible, source present, anchor present, model ready) on all 21,312, and reason and selection are consistent on all 21,312.
- Release lineage: 148 of 148 dates pass nine parent and identity checks (IR010 OPEN, DECIDE and RELEASE chain, values identity, links to IR009 OPEN and RELEASE, IR009 features identity).

## Exact quantile capability by predictor (schema evidence, names and counts only)
Every quantile cell carries rank, path, joint, mae, anchor, bp and state; mae and anchor are decimal strings where present. Horizons present: H15, H30, H60, H120 and UNTIL_1545 (UNTIL_1545 stays forbidden in decisions). Cells with all witness fields (of 106,560 per predictor at limit 1.0): R0 44,850; REF 56,682; REF-ALL 52,992; the rest are state UNKNOWN with null witnesses (permitted local absence). Declared capability: R0 true, REF true, RALL true. Not checked here (needs value rows): `value_contract`, left null with status DEFERRED.

## D02 guard status (file-specific owner exception)
Registered path `conditions.PRIMARY_1.00.comparisons.C1.six_clock.calibration.<model>.90`; source `evaluation/559d1fe1...` verified against the sealed IR010 inventory; read inside the confinement over the staged pair only, status strings only.
- R0: aggregate ADEQUATE; PCS and CCS at H15, H30, H60, H120: ADEQUATE (8 of 8).
- REF: aggregate ADEQUATE; the eight cells all read ADEQUATE. **Finding:** this differs from the inherited "REF per-cell UNRESOLVED". The register itself says the status stays UNRESOLVED "until the structural preflight reads the cells", and the cells are now read from the registered sealed source. I report what was read and have changed no census rule; the owner should confirm that the REF cells count as qualifying evidence before the census uses them. The guard speaks only to the C1 six-clock population, not the 24-clock policy population.
- REF-ALL: no entry in the source, so NOT_RECORDED for the aggregate and all eight cells. Affected comparisons stay INCONCLUSIVE `GUARD`.
- Nothing recomputed; nothing transferred between predictors.

## Real-manifest isolation (WSL2)
Kernel 6.6.87.2-microsoft-standard-WSL2, Python 3.10.12, x86-64, Landlock ABI 3, seccomp via libseccomp denying socket, socketpair, io_uring_setup, ptrace, process_vm_readv, process_vm_writev, pidfd_getfd; filesystem ext4 (reported `ext2/ext3`). Decoys at the real manifest's relative placement, 1,927 files granted read, 6 decoy classes denied. All 23 expectations met: listed forecast, support, geometry, control and guard files readable; value manifest and records, another evaluation file, a sibling of the D02 pair, DELAY5, an unauthorized root, the evaluation directory listing, the D02 directory listing, reads outside every root, a symlink to a denied file, writes outside the output root and into the authorized roots, and inet and unix sockets all denied; writing the output root allowed; the broker refuses a manifest that lists value files.
Limitations: decoys stand in for real files (enforcement is by path and inode); Landlock does not mediate `stat`, so existence and size of denied paths stay observable; Landlock file grants did not authorize reads on the 9p/drvfs mount of NTFS (fail-closed), so the trusted launcher stages the listed files onto ext4 before confinement and runs unconfined while copying and hashing; no Windows ACL changed.

## Deferred value-content checks (census stage)
`value_contract` and the row-level `contract` equality; value-row `source` against the support inputDigest and the registered joint relation; PCS and CCS agreement on anchor, source and joint; MAE monotonicity; m_h, J and Q derivation; the sealed-selection membership of paths; the value file hashes (D10: not hashed here).

## Remaining census prerequisites
1. Census normalization adapters: integer minute to the S3 clock text, limit `1.0`, model REF-ALL for RALL.
2. A census manifest with per-date value files, its real-manifest isolation test (value files granted by date, chronologically), and `value_contract` from the authorized schema evidence.
3. Owner confirmation of the REF guard cells and of the release-availability rule used in the manifest (a date's values are available from the next calendar date, mirroring the synthetic design).
4. Census receipt with a passed preflight hash and its own owner authorization; enabling census execution is a separate code change.
5. S4: traceability matrix regenerated for the amended core and the final implementation at full coverage; independent verification completeness (blocker B6); a separate scoring receipt.

## Protocol deviations and honest notes
1. The preparation schema probes read forecast, support and geometry records on Windows (outside the sandbox) and emitted names, types and closed vocabularies only; this is wider than the single `exact_quantile_capability` question but within "narrowly authorized structural metadata inspection". Evidence: `schema-probe-names-only.json`, `quantile-capability-counts.json`.
2. D02 discovery: before the restricted reader existed I parsed the registered D02 file in-process on Windows (no OS confinement) and printed key names and type names, including the names of the DELAY5 condition subtree, never values. A first guard projection (`d02-guard-status-projection.json`) was produced on Windows; the formal run repeated it inside the confinement with the same result.
3. One value `manifest.json` (2026-04-01) was opened to learn its lineage structure, and one date's IR010 OPEN, RELEASE and IR009 RELEASE control records were printed. Value `records.jsonl` files were never opened or hashed.
4. Geometry has no published inventory for 35 original-run dates (no commit marker); handled by an explicit, separately counted layout rule rather than loosening the rule for every date.
5. The final manifest is a superset of the accepted candidate (adds geometry, control and guard); its identity differs from `76fbd80a...`.
6. One S3-B1 test message was updated (`historical census execution is not enabled`) because the refusal wording changed; behavior is unchanged.

## Tests
Targeted: `test_ir011_s3b2` 10, `test_ir011_s3b2_structural` 16 (per-kind roots, absolute and traversal and symlink refusal, duplicate roles, unauthorized kinds, projection leakage, value kinds, receipts, guard reader, inspection and lineage). Complete S3 run: 101 tests (S3-B1, amended, amendment 001, S3-B2) OK in one run (`test-output.txt`). The S2 suites and the full S2 experiment were not rerun; no S2 code changed.
