# Historical runtime and source authorization

IR009-S01 remains **NOT AUTHORIZED FOR EXECUTION**. The accepted Package A implementation and original tests are in [the prior report](report.md) and [test report](test-report.md). This contract defines the execution gate for a future task.

## Metadata and source boundary

[The source manifest](../../config/ir009-s01-source-manifest.json) has 148 date/file/digest rows and the original research schedule. It derives from the pinned published MR001 manifest `6491eb354e241985b325a95670c94a7c597dd47ace8b393f2c72d521bb668a6a`. The date keys agree with the authorized calendar and the published digest for 2026-11-02 agrees with the IR001 receipt. The exact cohort contains only regular 09:30–16:00 sessions under that source schedule. No raw files or archive values were opened or rehashed for this follow-up. Expected source hashes are complete. Actual file identity at the approved location awaits separate authorization and byte verification. The command refuses missing or changed files. A mismatch requires a new source reconciliation and owner review.

The future operator verifies the configured source root and output ACLs and provisions an owner-approved execution receipt on the Linux filesystem. The receipt and its expected SHA-256 come from the authorization channel, and must bind the frozen config, source manifest, scope document, run ID, source root, artifact root, and Linux role workspace. The program validates those fields before resolving source or artifact paths. Its trusted coordinator opens only the authorized exact filenames under a directory handle and checks their bytes against the corresponding published hash before using them. It does not enumerate raw data. Do not substitute a newly calculated hash for a mismatch.

[The frozen run config](../../config/ir009-s01-support.json) specifies all nine settings, all five models, both pool policies and all four comparison families. SHARED requires R2 feature support for the historical candidate pool in **each** family, including R0–REF, R1–R0 and R2–R1. The aggregation does not pick a winner. B / 1.00 is still preferred and the 30-date floor is only technical feasibility.

## Runtime and retained outputs

Use non-root Ubuntu on WSL2 x86-64. Preflight requires IANA America/New_York support, Landlock ABI ≥3 and libseccomp. The full sandbox is applied before any worker reads its staged envelope. Each worker can read its one provisioned input and create/write the designated private output. The matching envelope contains only current L1 and earlier released L1/L2-SUPPORT plus authenticated metadata. Confinement tests exercise file-content access, symlink, subprocess and socket denials. They do not establish security properties for untested mechanisms or native Windows. A failure to provision or apply isolation is fatal.

Published outputs go only to the approved external root, proposed as `C:/Workspaces/sharedData/IRACS/`. Restricted input and intermediate execution remain in private Linux scratch. Manifests and phase receipts are immutable. Inputs, failed-stage outputs and denied-operation evidence are retained. No historical deletion is automated. A clean interruption restarts by reusing committed receipts. If an interrupted phase leaves a writer lock or corrupt artifact, investigate the lock/evidence before authorizing recovery. Do not silently overwrite a committed result.

## Future command, after separate human authorization only

From the repository root in verified WSL, use the active reviewed checkout and the owner-provisioned Linux receipt:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/ir009_s01.py \
  --config strategies/iracs/config/ir009-s01-support.json \
  --authorization /tmp/iracs-ir009-s01-approved/ir009-s01-authorization.json \
  --authorization-sha256 OWNER_APPROVED_SHA256 --run-id OWNER_APPROVED_RUN_ID
```

Use the approved run ID verbatim. The authorization receipt schema is `IRACS-OWNER-EXECUTION-AUTHORIZATION-0.1` with status `OWNER_AUTHORIZED`, task `IR009-S01`, and fields `run_id`, `configuration_sha256`, `specification_sha256`, `source_manifest_sha256`, `source_root`, `artifact_root`, `role_workspace_linux`. Use LF canonical metadata for hashing. No such receipt was generated for historical execution here. Return the published support summary for human review. Prediction accuracy, prices and trading results are outside this command.
