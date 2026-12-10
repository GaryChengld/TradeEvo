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
