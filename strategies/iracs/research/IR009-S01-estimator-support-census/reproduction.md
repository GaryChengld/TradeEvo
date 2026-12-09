# IR009-S01 reproduction record

This approval permits one logical historical run, `IR009-S01-001`. Verification may re-read its published artifacts. A separate historical execution, including an independent reproduction on raw files, needs new authorization.

The unchanged reviewed runner at `661ec64a1f6824edb919eedbe5e44dbeaa895343` called the pinned [run configuration](../../config/ir009-s01-support.json). The owner receipt binds the exact run ID, frozen configuration, readiness specification, source-manifest identity and approved source/storage/workspace roots. See the [evidence register](evidence-register.md) for pins. Authenticate the exact source list and verify the runtime and confinement before invoking the runner. Keep the verified receipt in private Linux staging and verify its SHA-256 immediately before launching. No settings or dates may be added in a restart.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/ir009_s01.py \
  --config strategies/iracs/config/ir009-s01-support.json \
  --authorization /tmp/iracs-ir009-s01-approved/ir009-s01-authorization.json \
  --authorization-sha256 5e6f81bc0ab3346e53bfedf5465f5fdb1fea1bb00062603a3a1e94e8be4bdf87 \
  --run-id IR009-S01-001
```

The first launcher check found the Linux staging receipt absent and stopped before invoking the runner. The launcher authenticated the byte-identical archived receipt and recreated only its private Linux staging copy. The run ID, receipt authority, historical source verification and approved executable were unchanged. Resource accounting and progress monitoring are external to the frozen runner.

## Recorded restart and final stop

The first actual invocation failed closed at the 2026-04-17 L2-SUPPORT publication. The external supervisor did not serialize its elapsed duration because it passed a binary64 value to an audit writer that requires a decimal string. Its empty finish file, original runner stderr and GNU time receipt remain as evidence. The continuation supervisor serialized elapsed duration as a string. This audit-only correction did not modify the reviewed runner, configuration or source contract.

After verifying the first quarantine, its intended destination's absence, the published phase chain and same-volume atomic probe, the second invocation reused the same receipt, run ID and committed DECIDE states. The 2026-04-17 availability artifact and DECIDE identity are identical to their pre-restart values. The second denial stopped 2026-04-28 during OPEN. There were no phase locks to remove and neither quarantine was moved or replaced.

Re-verify the recorded prefix using the archived journal manifests and file digests, and validate the chain through the last RELEASE. This artifact-only verification was performed after the stop and consumed no raw files. Present the prefix reports as incomplete. Further historical execution is blocked pending separate storage correction review.

## Owner-authorized native attempt

The owner approved recovery commit f75e850edcb185e0921da7c596b28f8b86d5911f. The unchanged reviewed runner executed the [native command](storage-recovery.md), using supplemental receipt SHA-256 78a7354c3b406ac6eea6cb909991fc56445df2652352c80a72f2c4a6b56dadc1. No repository files changed before execution. The original 16 RELEASE receipts and 2026-04-28 DECIDE and support were reused. An external supervisor recorded the command, process results and audited DECIDE statuses.

The run stopped at 2026-05-05 on KeyError for market_data.other_indexes_history. The terminal prefix can be reverified from the native journal and resume receipts. No second native execution, source substitution or decoder change was attempted. Any bounded correction and further historical resume require separate owner approval.

## Completed decoder resume

The owner approved 682f0468 and pinned the mode-0600 canonical decoder receipt to SHA-256 9239668f3144da5b8f5c145035f597600953f0e9f53ca7ea3e31e3b9b347335a. The approved command in [decoder correction](decoder-correction.md) resumed once, at 2026-05-05. An external launcher check initially found an inventory-count formatting error before invoking the runner. The corrected check retained the exact same authorization and checkpoint. During execution, the external monitor encountered a staging-directory rename race. A replacement monitor attached to the same live runner and read only published artifacts. The runner and journal were untouched. The external `decoder-monitor-recovery.json` records the incident.

For artifact-only reproduction, authenticate the sealed relative-path inventory. Follow the parent links from the first SEAL through each RELEASE. Verify each L1 artifact bound by SEAL/RELEASE, each availability artifact bound by DECIDE, and each L2-SUPPORT artifact bound by OPEN/RELEASE. Check the exact 24 clock marks and 90 frozen decisions per mark. Rebuild Census from the authenticated availability and support rows in date order and compare to the canonical summary using its manifest ID. This procedure does not run matching or read historical source files.
