# IR009-S01 storage recovery

**READY_FOR_RESUME_AUTHORIZATION.** IR009-S01 remains BLOCKED and estimator feasibility remains NOT ASSESSED. The owner accepted the [blocked report](report.md) at `4987ff10725225e37078e8ec1dac2bc2380742ac`. IR008-A remains ACCEPTED / CLOSED. This preparation opened no historical raw files and did not execute a historical phase. The original execution commit was `661ec64a1f6824edb919eedbe5e44dbeaa895343`.

## Verified migration

| Item | Result |
|---|---|
| Original evidence | `C:/Workspaces/sharedData/IRACS/runs/IR009-S01-001` |
| Native active copy | `/home/gary/iracs-data/runs/IR009-S01-001` |
| Filesystem and permissions | Native WSL2 ext4, owned by UID 1000, storage root and copied run mode 0700, copied files mode 0600 |
| Capacity at migration | 1,023,104,163,840 bytes free on the Linux filesystem |
| Complete inventory | 260 files, 261 descendant directories and 9,420,128 bytes. Every file hash matched. Empty directories, both quarantines, failure reports and authorization receipts retained |
| Complete inventory SHA-256 | `442480174629948aeba1727fdd8df16e3186dd44d4319fa97e33170f4ab12cb6` |
| Published journal inventory SHA-256 | `ed944d46e0c589821100bd200485434ebade2355c40dfff28a7f89eaea98a945` (234 files) |
| Original and migrated journal lineage | `4d80ae6234f93ce94dd342bf9893d34c3e03e4a0187e8c92b1a15929e93f1f28` |
| Verified migration manifest ID | `20c99d103f5e612c25a6134e0c15ba9d8ff3c28a04e9279af5221b720dd280c5` |
| Migration receipt SHA-256 | `b172d126d90569fc04b61b443642fc77254138373f510356d7dd7ee6d0fd9067` |

The migration tool verifies the reviewed inventory and hashes, copies into same-filesystem quarantine, verifies both trees before publication, then uses native atomic no-replace rename and verifies the result. The original Windows tree was left intact. The Linux receipt and full per-file inventory are under `/home/gary/iracs-data/recovery/IR009-S01-001/20c99d103f5e612c25a6134e0c15ba9d8ff3c28a04e9279af5221b720dd280c5/`. Authoritative active artifacts are on persistent Linux storage.

## Preserved checkpoint

| Phase or artifact | Verified identity |
|---|---|
| RELEASE through 2026-04-27 | `c3d18584a8c981a08101182edb1d0bc449f1d81d2c3e7c5008a3b7245ad4480c` |
| 2026-04-28 DECIDE | `e6ca59454a430e9c523e19cb8374852c2eeeec1d1ca541ddc363feeee4d0e424` |
| 2026-04-28 availability | `d835317dba715ed4f27a5a21957291354698ecd1a6eccbf1bed3ecae0a6eb177` |
| 2026-04-28 published L2-SUPPORT | `9f29da39bc0f5890c90e76ce3b762eb06543bbeef06d43501c536d469618d3f2` |

The 2026-04-28 OPEN and RELEASE remain uncommitted in both trees. After authorization, the recovery entry uses the verified support artifact through the reviewed OPEN publisher and expects that exact artifact identity. It reuses committed DECIDE and all eligible released receipts. Matching, features, support contracts, the 148-date calendar, source hashes and frozen configuration retain their original scientific identities.

## Synthetic evidence and code

29 synthetic checks passed on non-root Ubuntu 22.04.3 in WSL2, with Landlock ABI 3 and seccomp. They covered 256 verified native directory publications, interrupted copy publication and retained quarantine, byte-verified migration, and an injected OPEN denial after DECIDE and support publication. The recovered synthetic OPEN matched the staged receipt hash and reused its DECIDE and support identities. Negative cases rejected an altered migrated file, altered configuration or commit, unauthorized storage and a symbolic link. Existing isolation tests also passed.

`storage_recovery.py` adds the inventory, no-replace publication, checkpoint and supplemental authorization gate. `migrate_ir009_s01.py` copies the blocked run's evidence only. The optional native-storage route in `ir009_s01.py` validates the extra owner receipt before inspecting raw inputs or advancing a phase. No matcher, feature or support rule changed.

## Proposed supplemental owner receipt

The original authorization remained pinned to the Windows artifact root. The Linux copy of that receipt is byte-identical. The separate `IRACS-OWNER-STORAGE-RESUME-AUTHORIZATION-0.1` receipt must be issued by the owner, with `status=OWNER_AUTHORIZED`, `task=IR009-S01`, `run_id=IR009-S01-001`, and the following bindings.

| Field | Expected value |
|---|---|
| `original_authorization_sha256` | `5e6f81bc0ab3346e53bfedf5465f5fdb1fea1bb00062603a3a1e94e8be4bdf87` |
| `configuration_sha256` | `79b657c582e1ddcee398892908778229ce4651af92d87489acc0038c517a88d9` |
| `effective_configuration_sha256` | `6aec66148abcd58f07b3e292a19348ae64252cfa5020c29b6215a979f277571f` |
| `source_manifest_sha256` | `519b556a5a65d2d13bbbb901865d4a84902c479cd9e4e6355d65efb234535fe8` |
| `journal_lineage`, `published_inventory_sha256`, `complete_inventory_sha256` | Exact identities in the verified migration table |
| `new_storage_root` | `/home/gary/iracs-data` |
| `recovery_implementation_commit` | Exact accepted recovery checkout commit on `strategy/iracs` |
| `verified_migration_id`, `migration_receipt_sha256` | Exact migration manifest and receipt identities above |

Keep the owner-issued receipt at `/home/gary/iracs-data/authorization/IR009-S01-001-resume.json` with mode 0600. The owner supplies its expected SHA-256 separately. No supplemental authorization was provisioned during this task. The resume gate checks the WSL view of the Windows checkout using the same CRLF conversion as Windows Git. No repository Git settings were changed.

## Exact command after separate authorization

From the repository root on the approved clean WSL checkout, set `IRACS_OWNER_RESUME_SHA256` to the owner-supplied hash and use the original run ID:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/ir009_s01.py \
  --config strategies/iracs/config/ir009-s01-support.json \
  --authorization /home/gary/iracs-data/authorization/ir009-s01-authorization.json \
  --authorization-sha256 5e6f81bc0ab3346e53bfedf5465f5fdb1fea1bb00062603a3a1e94e8be4bdf87 \
  --storage-resume /home/gary/iracs-data/authorization/IR009-S01-001-resume.json \
  --storage-resume-sha256 "${IRACS_OWNER_RESUME_SHA256:?owner receipt hash required}" \
  --run-id IR009-S01-001
```

## Archival contract after a future successful census

Seal the completed Linux run and create its final relative-path and file-hash inventory. Copy to new archival staging on Windows, leaving the blocked Windows evidence path untouched. Verify the complete copied inventory against the Linux seal, then atomically publish its separate archival receipt. A failed copy, failed publication or missing receipt leaves the Linux run authoritative and the Windows stage incomplete. Keep the Linux original. No archive promotion ran here.
