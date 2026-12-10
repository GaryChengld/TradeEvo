# C-S3 evaluator integration and C-S4 readiness

**C-S3 implementation:** complete for review. **C-S4:** prepared, not authorized or executed.

## Frozen inputs and adapters

The shared evaluator consumes two condition bundles (PRIMARY and DELAY5), authenticated IR010 forecast/value/support artifacts, and verified C-S2 geometry. The IR010 adapter requires the prediction seal and completion inventory, checks inventory hashes and exact 148-date coverage, validates support/value/prediction lineage, and joins selected support digests to exact joint value paths and quantile witnesses. The D02 adapter reads only the sealed report and exports the frozen per-side P90 dispositions.

The C-S2 adapter calls the existing read-only C-S2 seal verifier and frozen geometry validator. Its final seal is `131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9`.

## Evaluator scope

One evaluator handles synthetic and future historical bundles. It reports ADR relative pinball for PC1/PC2, exact joint-path NSLR with selected-path provenance for PC3/PC4, G0-G5 populations, outcome completeness and partial bounds, per-side support floors, P90 coverage and guards, reliability, calibration-in-large, AUC discrimination, period/G5/all-date/block-10/DELAY5 sensitivities, frozen verdicts, and paired cross-side 10,000-draw date-block inference. No threshold, feature, or model rule was added.

## Synthetic verification

The production-format invented fixture is under `fixtures/synthetic/package_c_s3_inputs.py`. `tools/package_c_s3_synthetic.py` runs the shared evaluator with all 10,000 frozen draws and publishes through native Windows NTFS commit markers. It records a final seal with publication inventory. `tools/verify_package_c_s3_synthetic.py` is a separate read-only verifier. Evidence is saved under `evidence/synthetic-002`. The result artifact is `e0eaa86f4fac5c4f9f1b7fdec4fdb2ec7eea38e4d45e787ea4b38fe00504ea39`; the final seal is `24d9a811240638030b1d717050e36edb0f13d1f684d9149f5c07bb90cd8667ab`. The separate-process verifier confirmed 10,000 draws and exact publication inventory. The committed evidence tree is about 20.2 MB.

The earlier `synthetic-001` artifact remains a focused primitive smoke test; synthetic-002 is the integrated execution proof.

## C-S4 preparation and authorization

Frozen configuration: `strategies/iracs/config/package-c-s4.json`. Owner receipt template: `authorization-template.json`. The receipt stays `NOT_AUTHORIZED` until the owner fills identity, time, full implementation commit, config digest, and sealed-input-manifest digest, changes the status to `OWNER_AUTHORIZED`, signs it, and supplies its SHA-256 on the command line.

After the authorized IR010 run, its sealed artifact tree and completion inventory must be staged under the configured Windows input root and represented by the input manifest. The historical IR010 root is not present in this Windows workspace, so the production adapter could only be fail-closed tested against pinned identity mutations; the end-to-end execution uses invented production-format artifacts. C-S4 is not executable here and has not been run. The C-S3 adapter tests and existing Package C tests pass (30 tests); existing C-S2 synthetic/marker/seal tests pass (24 tests); the end-to-end run and separate verifier pass. Owner-supplied historical input staging and an explicit receipt remain required before C-S4. No historical outcome access, scoring, matching, repricing, backtest, or parameter change occurred.

Exact prepared Windows command (to be run only after owner authorization and input staging):

```powershell
$env:PYTHONPATH = 'strategies/iracs/src/python;strategies/iracs/tools'
$env:IRACS_PKC_C_S4_AUTH_SHA256 = '<owner-supplied SHA-256 of the completed authorization receipt>'
& 'C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2-001\Scripts\python.exe' 'strategies/iracs/tools/package_c_s4_windows.py' --config 'strategies/iracs/config/package-c-s4.json' --authorization 'C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S4-001.json' --input-manifest 'C:\Workspaces\sharedData\IRACS\inputs\IR010-001\package-c-s4-input-manifest.json' --authorization-sha256 $env:IRACS_PKC_C_S4_AUTH_SHA256
```

This command is a readiness artifact only. It was not invoked.
