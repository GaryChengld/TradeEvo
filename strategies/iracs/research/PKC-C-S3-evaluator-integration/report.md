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
