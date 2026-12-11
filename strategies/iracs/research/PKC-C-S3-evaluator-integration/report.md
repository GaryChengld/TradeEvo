# C-S3 evaluator integration and C-S4 readiness

**C-S3:** OPEN. **C-S4:** not authorized and not executed.

## Frozen inputs and adapters

The shared evaluator consumes two condition bundles (PRIMARY and DELAY5), authenticated IR010 forecast/value/support artifacts, and verified C-S2 geometry. The IR010 adapter requires the prediction seal and completion inventory, checks inventory hashes and exact 148-date coverage, validates support/value/prediction lineage, and joins selected support digests to exact joint value paths and quantile witnesses. The D02 adapter reads only the sealed report and exports the frozen per-side P90 dispositions.

The C-S2 adapter calls the existing read-only C-S2 seal verifier and frozen geometry validator. Its final seal is `131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9`.

## Evaluator scope

One evaluator handles synthetic and future historical bundles. It reports ADR relative pinball for PC1/PC2, exact joint-path NSLR with selected-path provenance for PC3/PC4, G0-G5 populations, outcome completeness and partial bounds, per-side support floors, P90 coverage and guards, reliability, calibration-in-large, AUC discrimination, period/G5/all-date/block-10/DELAY5 sensitivities, frozen verdicts, and paired cross-side 10,000-draw date-block inference. No threshold, feature, or model rule was added.

## Synthetic verification

The production-format invented fixture is under `fixtures/synthetic/package_c_s3_inputs.py`. The corrected shared evaluator was run with all 10,000 frozen draws through the C-S4 publication helper in synthetic-only mode. NTFS result publication and final sealing passed; a separate Python process verified the result, seals, and full publication inventory. Synthetic result identity: `5a545b1b99b48943490744dbe444dadac436ac7e8d341f3d63ba17975654eabb`; synthetic final seal: `daf5f1b677b28411f40377167d1fd2f67ee0f8ef690b067cd28582a2021b1738`. Evidence is under `evidence/synthetic-c-s4`. No historical artifact was used in this synthetic test.

The `synthetic-001` and `synthetic-002` records are retained as earlier C-S3 evidence; `synthetic-c-s4` is the corrected full-path proof for these readiness changes.

## C-S4 preparation and authorization

Frozen configuration: `strategies/iracs/config/package-c-s4.json`. It verifies the specification, both amendments, geometry/pricing design, validation design, C-S2 config, authorized calendar, sealed artifact IDs, and the exact Python venv `C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2`. The authorized calendar is explicitly LF in `.gitattributes`. Configuration SHA-256: `52e214cbf704166d7d623d40ca4860b82a1b99d692673bb8020dc895847b58c7`.

The authorized archive was verified at SHA-256 `3bf12dceff42e2116dcf97c0bf5c6d3c3b93c380b87c6e5cb4ea869543db7aac`, passed ZIP CRC checks, and was restored without modification to `C:\Workspaces\sharedData\IRACS\inputs\IR010-001`. All 4,167 run files (2,798,719,873 bytes) matched the sealed completion inventory `71971ce39c92a4f8f8a5ef70cb3f8985e16d7ef3dcf8d86c24fbac3b9e2c7c8f` byte-for-byte. The exact manifest is saved at the configured input root and copied to `evidence/package-c-s4-input-manifest.json`; its SHA-256 is `3345df6f9769376418042bac14872b3a6f203a340ed1ffea9a027bf4ec853518`.

The archive contains 296 forecast and 296 value artifacts for the authorized calendar, but no `IRACS-FEATURES-0.4` feature/support artifacts. Therefore the manifest status is `BLOCKED_MISSING_SUPPORT_ARTIFACTS`, and the C-S4 runner rejects it before evaluation. The archive-only authorization did not include sourcing or synthesizing missing production support artifacts. No historical outcome interpretation or scoring occurred. C-S4 remains unexecuted and requires a complete sealed support-artifact source plus an owner authorization receipt.

Regression results: 38 C-S3/C-S4/Package C tests and 24 C-S2 synthetic/marker/seal tests passed. The invented C-S4-path run and separate-process seal verifier passed with 10,000 draws.

Exact prepared Windows command (to be run only after owner authorization and input staging):

```powershell
$env:PYTHONPATH = 'strategies/iracs/src/python;strategies/iracs/tools'
$env:IRACS_PKC_C_S4_AUTH_SHA256 = '<owner-supplied SHA-256 of the completed authorization receipt>'
& 'C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2\Scripts\python.exe' 'strategies/iracs/tools/package_c_s4_windows.py' --config 'strategies/iracs/config/package-c-s4.json' --authorization 'C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S4-001.json' --input-manifest 'C:\Workspaces\sharedData\IRACS\inputs\IR010-001\package-c-s4-input-manifest.json' --authorization-sha256 $env:IRACS_PKC_C_S4_AUTH_SHA256
```

The command is prepared but is currently fail-closed because the exact manifest reports missing support artifacts. After the support artifacts are supplied, the manifest, configuration hash, and receipt must be refreshed. The matching read-only seal verification command is:

```powershell
$env:PYTHONPATH = 'strategies/iracs/src/python;strategies/iracs/tools'
& 'C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2\Scripts\python.exe' 'strategies/iracs/tools/package_c_s4_windows.py' --config 'strategies/iracs/config/package-c-s4.json' --verify-only --seal-identity '<published C-S4 seal SHA-256>'
```

Neither command was used for historical evaluation. No matching rerun, repricing, model change, parameter tuning, or backtest occurred.

## PRIMARY-only Amendment 003 readiness

The owner selected Option C. The bounded [Amendment 003](../PKC-package-c-research-design/amendment-003-primary-only.md) retains the original PC1–PC4 science and all frozen inference and decision rules, keeps PRIMARY as the primary condition, and defers DELAY5 as `NOT_ASSESSABLE` because its original sealed census dependency is unavailable. Package C configuration robustness cannot be claimed without DELAY5 validation. IR011 may be considered only after PRIMARY evaluation and separate owner review.

The original PRIMARY archive `IR009-S01-001-completed.zip` was staged byte-for-byte under `C:\Workspaces\sharedData\IRACS\inputs\IR009-S01-001`; archive SHA-256 `feb03d91a530cd3c382844117a31e15274d26a99bcd800c71f4da66f5bdab123`, completion-inventory SHA-256 `97f87247b914bbfaabb77034ce369d896d4837a31be77199820c62e0455aed78`, 2,106 files / 1,050,551,476 bytes. ZIP CRC and every restored file hash passed; the source archive was not modified. The PRIMARY adapter verifies all 148 census release chains and feature/support artifacts against that inventory and links source DECIDE/OPEN/RELEASE identities to the existing IR010 PRIMARY value ledger. Forecast/value artifacts remain authenticated against the separate IR010 inventory. The complete PRIMARY-only manifest is `C:\Workspaces\sharedData\IRACS\inputs\PKC-C-S4-PRIMARY-001\input-manifest.json`, SHA-256 `15e7058748208e07783bf9e72a3da28d7b6408701763a4fa67eb011bd254b791`.

Frozen PRIMARY-only configuration: [package-c-s4-primary.json](../../config/package-c-s4-primary.json), SHA-256 `7e8a714ff0471ed8b6c8d1cee1531903b4233506ec383dc33cbe14bd12806139`. Amendment SHA-256 `14530a2fb447552cffd9f9fb05d8e12e63e0f68b939e363e101631b1dc874918`. Invented-only end-to-end evidence: 10,000 draws, PRIMARY-only output with DELAY5 `NOT_ASSESSABLE`, sealed publication and separate-process read-only verification. No historical scoring or C-S4 execution occurred.

The PRIMARY execution configuration, complete input manifest, canonical non-authorizing receipt, and exact Windows command are prepared. Execution remains gated on a separate valid owner authorization bound to the final implementation commit. C-S3 remains OPEN; DELAY5 validation and configuration robustness remain unassessed.

Exact future command after replacing the external receipt with an owner-authorized receipt bound to the final implementation commit, exact config, and exact input manifest:

```powershell
$env:PYTHONPATH = 'strategies/iracs/src/python;strategies/iracs/tools'
$env:IRACS_PKC_C_S4_PRIMARY_AUTH_SHA256 = '<owner-supplied SHA-256 of completed authorized receipt>'
& 'C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2\Scripts\python.exe' 'strategies/iracs/tools/package_c_s4_primary_windows.py' --config 'strategies/iracs/config/package-c-s4-primary.json' --authorization 'C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S4-PRIMARY-001.json' --input-manifest 'C:\Workspaces\sharedData\IRACS\inputs\PKC-C-S4-PRIMARY-001\input-manifest.json' --authorization-sha256 $env:IRACS_PKC_C_S4_PRIMARY_AUTH_SHA256
```

This command was prepared but not invoked.

Synthetic result identity: `ca8b416ee3a5d31023c3d7b72613481b0acc537c6761f7c6b6ecd91d62421671`; final synthetic seal: `b87b7d9c4255e87d5cf8ebed7756346762f2b2614d73855e0134eeb153d77a00`. Evidence is under `evidence/primary-only`.

## Final PRIMARY compatibility corrections

The production PRIMARY runner resolves its configured calendar from `REPO_ROOT`. The IR010 adapter authenticates the original five-horizon forecast and joint-value schemas, projects H15/H30/H60/H120 for the registered evaluator, and keeps UNTIL_1545 in separate diagnostic fields. UNTIL_1545 is schema- and witness-validated but excluded from all Package C scoring horizons. Targeted regressions and compilation passed; no historical records were scored or C-S4 run.

## C-S4 pre-scoring compatibility failure and bounded recovery

The owner accepted and closed C-S3. The first authorized C-S4 PRIMARY attempt on execution commit `4d32fba9333cac203e2e7506d6ad4af01ac32295` exited before evaluator invocation or output creation after 166.59 seconds. This was an implementation compatibility error, not a scientific result: `load_ir010_official_p90()` indexed `comparisons.C1.calibration`, while the original D02 report schema emitted by `verify_ir010_d02.py` places the calibration under each population, at `comparisons.C1.six_clock.calibration.R0.90`. No scoring or publication occurred and no retry was made. The original owner-authorized receipt is preserved byte-for-byte with the failure record under `evidence/primary-only/failed-execution/`.

The adapter now reads the original `six_clock` location and fails closed if its P90 summary or any of the eight PCS/CCS by H15/H30/H60/H120 cells is absent. Against the authenticated IR010 D02 report identity, all eight cells and the aggregate were present with the original published schema. The read-only result is saved in `evidence/primary-only/failed-execution/p90-loader-compatibility-verification.json`. The separate test fixture uses the same D02 `six_clock.calibration.R0.90` shape and verifies rejection of an incomplete eight-cell set.

Bounded compatibility review covered the remaining production input adapters: IR010 forecast and value rows are inventory-authenticated against the original five-horizon schemas; feature/support rows are authenticated against the original IR009 census inventory and release lineage; and C-S2 geometry is read through its seal verifier and exact frozen geometry schema. No further source/schema mismatch was found in this bounded review. This does not constitute a C-S4 retry or historical scoring.

The failure lesson is to validate every report adapter against the original sealed producer schema, including population nesting, before owner-authorized execution. C-S4 remains uncompleted after the failed pre-scoring attempt. A fresh canonical `NOT_AUTHORIZED` receipt is bound to the compatibility-fix commit; any future execution requires a separate explicit owner authorization.

## C-S4 PRIMARY production preflight recovery

Two exact calendar comparisons were corrected to compare tuples: the IR010 source-bundle loader now compares its ordered date input with the tuple returned by `authorized_calendar()`, and historical bundle validation compares the ordered bundle dates with the frozen tuple. Equality remains exact and order-sensitive. Tests use the actual 148-date authorized calendar and cover both exact-match acceptance and a same-size sorted calendar with a changed final date.

The first real-artifact preflight exposed an additional import-path error: `load_cs2_geometry()` imported `package_c_census` as a top-level module although it is part of `iracs`. It now uses the package-relative import. A targeted regression exercises the production loader while stubbing only the seal verifier and geometry validator, and confirms the package validator is reached.

The second real-artifact preflight passed the full read-only production input path: frozen config/runtime and manifest, PRIMARY census release lineage, sealed official P90 report, all authenticated IR010 forecast/value/support joins, C-S2 seal/geometry validation, historical bundle schema and provenance validation, and geometry grid, support-grid, and anchor consistency. It validated 148 dates, 35,520 forecast rows, 7,104 value rows, 3,552 support rows, and 7,104 geometry rows. It stopped before `evaluate_package_c()`; no new estimates, calibration estimates, bootstrap, result publication, or official output directory were created. Evidence is `evidence/primary-only/production-preflight/attempt-002-success.json`.

Lessons learned: synthetic tests did not catch three production integration mismatches across the P90 nesting, tuple calendar type, and package-relative C-S2 validator import. Each failure and receipt is retained under `evidence/primary-only/failed-execution/`; the first failed real-artifact preflight is retained under `evidence/primary-only/production-preflight/`. Production readiness requires walking the real sealed input path through every pre-scoring consistency check. This completed preflight does not execute or authorize the scoring engine. C-S3 remains ACCEPTED / CLOSED; C-S4 scoring remains unexecuted; DELAY5 and configuration robustness remain NOT_ASSESSABLE.

## C-S4 PRIMARY final execution

Following the successful real-artifact preflight, the owner authorized one execution on commit `9ffaab66f0a7013ddb9bd606a61e08f543642025`. The canonical receipt records Gary Cheng's authorization at `2026-12-10T21:55:04Z`; its SHA-256 is `670b78c68b809be7f4dce8b9b83dfa73c730265fcbf72325ba352597f536c9b5`. The frozen configuration and input manifest remained unchanged.

The one PRIMARY-only run completed in 819.884 seconds with the frozen 10,000-draw bootstrap. PC1 PASS; PC2, PC3, and PC4 INCONCLUSIVE. The result identity is `820019f2c2c6fd38626294e4fb658c7cc0c37df9b455858c9d16b769f161dbce`, and the final seal is `c00bf03e24b12b02387dd8b708fe5d54721907bff2c82340010e11a887a37850`. The runner's verification and a separate-process read-only verification both passed with `syntheticTest=false`.

The complete canonical result, seal and manifests, exact authorized receipt, verification record, and research summary are preserved under `evidence/primary-only/production-execution/`. The full result is retained without filtering; the research summary includes PC1-PC4 estimates, intervals and verdicts; NSLR calibration, discrimination and reliability; support populations; P90 guards; and PRIMARY sensitivities. C-S3 is ACCEPTED / CLOSED. C-S4 PRIMARY is completed pending owner review. DELAY5 and Package C configuration robustness remain NOT_ASSESSABLE; no IR011 work was started.

## C-S4 PRIMARY final closure — CLOSED WITH PROTOCOL DEVIATION

On reviewed HEAD `41b0d592704aafce531678d54195f466c4cab900`, the owner accepted the completed C-S4 PRIMARY research and sealed evidence and directed final closure as **CLOSED WITH PROTOCOL DEVIATION**, without rerunning Package C. All original estimates, verdicts, seals, receipts, and verification evidence remain preserved. The scientific conformance review at `evidence/primary-only/production-execution/scientific-conformance-review.md` records the shared union-date bootstrap as NONCONFORMANT with Amendment 002; no retroactive approval was given. The combined inference is not certified as conforming to Amendment 002. DELAY5 and configuration robustness remain `NOT_ASSESSABLE`.

Lessons learned: integration tests and the sealed run did not ensure that the combined bootstrap implementation matched the frozen independent-side stream rule. A future protocol must state the target resampling dependence and date-stream identities unambiguously, and implementation conformance must be checked before outcome execution. Cross-side paired date-block resampling is the preferred prospective research direction for IR011, but only under a separately registered and owner-approved statistical protocol. The sealed C-S4 result may inform descriptive and exploratory IR011 planning; no IR011 work has started.
