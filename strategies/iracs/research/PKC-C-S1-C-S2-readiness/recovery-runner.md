# PKC-C-S2-001 bounded recovery runner

Status: IMPLEMENTED; synthetic verification complete. This does not authorize or execute recovery. The original run and receipt were not opened by this implementation task.

## Recovery controls

`tools/package_c_s2_recovery_windows.py` has two modes. `--receipt-template` emits canonical `OWNER_AUTHORIZATION_REQUIRED` JSON from repository metadata only. Execution requires a separately owner-authorized receipt, its exact SHA-256, a clean `strategy/iracs` checkout at the receipt-bound commit, successful Windows runtime preflight, the original owner receipt, and the exact pinned pre-recovery run inventory.

Before payload reuse, the runner verifies the original receipt SHA and contents, the original partial inventory digest, the preserved failed May 29 manifest and row hashes, and a checkpoint binding the baseline inventory, implementation commit and recovery receipt. Subsequent invocation accepts only append-only recovery publications under `geometry/PRIMARY` (and `geometry/DELAY5` when the receipt explicitly authorizes it); baseline artifacts must remain byte-identical. Unknown additions or changed baseline files fail closed.

The original 35 PRIMARY partitions are read through the legacy-compatible marker reader and compared with the authenticated rows from the preserved PRIMARY Java output. The input/output hashes are pinned to `729fa37376eee5c2259763e65a9f30c2be0fe87da17c944a56ebfb226e5619b9` and `d5109f7103361599ccda2dd1fc5ab0112f2bf97633931a3761eaab2ac5a51222`. Only missing date partitions are published, using the original scientific lineage and Windows write-once markers. The runner contains no PRIMARY Java invocation.

DELAY5 source processing and Java pricing occur only when `delay5_authorization` in the canonical supplemental receipt is changed to `OWNER_AUTHORIZED`. Otherwise the runner completes the PRIMARY recovery phase and exits without reading raw source files. A complete seal is emitted only after both 7,104-row contracts, summaries, comparison, and full committed/uncommitted inventory reconcile to 14,208 geometry rows. Existing failure attempts are not deleted or overwritten.

## Receipt template fields

The non-authorizing receipt includes:

- `schema`, `status`, `task`, `run_id`;
- `recovery_implementation_commit`, `original_execution_commit`;
- `original_owner_authorization_sha256`, `original_partial_inventory_sha256`;
- `scientific_configuration_sha256`, `runtime_manifest_sha256`, `source_manifest_sha256`, `pricing_config_sha256`, `original_run_root`, `source_root`, `artifact_root`, `contracts`, `authorized_dates`;
- `original_preflight_artifact_identity`;
- `primary_java_input_sha256`, `primary_java_output_sha256`, `published_primary_dates`, `published_primary_rows`;
- `primary_java_input_records`, `primary_java_output_records`, `geometry_schema`;
- `failed_may29_manifest_sha256`, `failed_may29_artifact_identity`, `failed_may29_rows_sha256`;
- `primary_pricing`, `recovery_publication`, `delay5_authorization`, `scope`, `outcome_access`.

Canonical encoding is the established UTF-8, sorted-key, compact JSON representation with one terminal LF and no BOM. The emitted template SHA-256 must be independently recorded by the owner; the executable runner verifies that supplied digest and exact fields. To authorize DELAY5, the owner must explicitly set both the overall receipt status to `OWNER_AUTHORIZED` and `delay5_authorization` to `OWNER_AUTHORIZED`, then provide the hash of those exact bytes. Leaving the latter as `OWNER_AUTHORIZATION_REQUIRED` allows PRIMARY-only recovery.

## Commands (not run)

After this implementation is committed, generate the template:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
python strategies/iracs/tools/package_c_s2_recovery_windows.py `
  --receipt-template (git rev-parse HEAD) `
  > C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-recovery.template.json
Get-FileHash C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-recovery.template.json -Algorithm SHA256
```

After separate owner authorization and installation at `C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-recovery.json`:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
$env:IRACS_OWNER_PKC_C_S2_RECOVERY_SHA256='<owner-supplied-exact-receipt-sha256>'
python strategies/iracs/tools/package_c_s2_recovery_windows.py `
  --authorization C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-recovery.json `
  --authorization-sha256 $env:IRACS_OWNER_PKC_C_S2_RECOVERY_SHA256
```

The runner locates exactly one file with each pinned PRIMARY input/output digest inside the original run's quarantine tree; ambiguous, missing or changed files fail closed. It does not search the raw source directory. If DELAY5 is authorized, only then does it read the 148 allow-listed source files and invoke the existing Java CLI for DELAY5. No command above was executed in this task.

## Synthetic verification and limits

The Windows synthetic suite verifies date-partition reuse, missing-only marker publication, 7,104-row reconciliation on invented geometry, immutable checkpoint restart, corruption rejection, the existing marker conflict/interruption/idempotency behavior, and non-authorizing receipt content. A fixture now mirrors the failed legacy layout at `geometry/PRIMARY/<date>/.quarantine-<attempt>/`; such a date is treated as unpublished while the quarantine is retained. A marker-committed payload with a changed hash fails closed. PRIMARY VIX strata are reconstructed from the authenticated 7,104-row PRIMARY Java input projection, matching the original summary contract without reading raw sources. The recovery implementation has not been run against `PKC-C-S2-001`; historical integrity and the final 14,208-row seal remain pending a separately authorized execution.
