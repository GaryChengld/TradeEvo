# Exact staging plan for the fixed-root inputs (RUN-006 and the 148 value files)

Status: PLAN ONLY. Nothing here was executed against `/srv/iracs-s4`. No historical outcome value was opened, read, hashed or stat-ed in preparing it.

The exact inventory is `staging-plan-inventory.json` (SHA-256 `e10ea3b25c358d501826cf13501b6192a3b0b9162f99f6ec7450e6fcd43d4cf7`), built by `build_staging_plan.py`. The staging tool is `stage_inputs.py`. Both live under the documents path, so the reviewed implementation is unchanged. Test output: `stage-inputs-nonroot-test-output.txt`.

## Two different things

| | RUN-006 | Values |
|---|---|---|
| Class | `OUTCOME_FREE_SEALED_DECISIONS` | `PROTECTED_HISTORICAL_OUTCOME_VALUES` |
| Destination | `/srv/iracs-s4/inputs/run006` | `/srv/iracs-s4/inputs/values` |
| Files | 151 (379,006,034 bytes): `inventory.sha256`, `decision-seal.json`, `census-result.json`, 148 `workers/worker-<day>/day-<day>.json` | 148 (7,614,421 bytes): the `VALUE_RECORDS` entries of the scoring manifest, one per calendar day |
| Identity | `inventory.sha256` equals the pinned `run006_inventory_sha256` (`0820f12c…87f0`); each file's digest comes from it | `value_inventory_sha256` pinned in `s4_launcher.PRODUCTION_PINS`; path, length and digest per file from the committed scoring manifest |
| Authorization | Outcome-free; may be staged once the account and layout exist | **Not granted.** Needs the owner's explicit provisioning authorization, separate from scoring authorization |
| Tool guard | none beyond the exact-set checks | refuses unless `IRACS_VALUE_PROVISIONING_AUTHORIZATION` names an existing owner record; its dry run never opens or stats a source file |

Only the 151 required RUN-006 files are staged (not the 681 MB directory): the launcher authenticates exactly these.

## Attributes (both kinds)

Owner `root`, group `iracs-s4`; files 0440, directories 0550, destination root 0750; one name per file, no symbolic link, no extra file, no ACL. `measure_deployment` re-checks all of this under the service account.

## Procedure

1. After `provision-s4-account.sh` APPLY and the self-test and denial probe: dry run, then apply RUN-006 as root:
   `sudo python3 stage_inputs.py --kind run006 --source /mnt/c/Workspaces/sharedData/IRACS/runs/IR011-S3-C-CENSUS-RUN-006 --dest /srv/iracs-s4/inputs/run006 --plan staging-plan-inventory.json [--apply]`
   Then `--verify-only` (re-hashes everything) and `sudo -u iracs-s4 …/s4-service-selftest.sh` (the layout now measures with 151 run006 files).
2. Values: **stop here until the owner authorizes provisioning.** Then, with the record named in `IRACS_VALUE_PROVISIONING_AUTHORIZATION`:
   `sudo --preserve-env=IRACS_VALUE_PROVISIONING_AUTHORIZATION python3 stage_inputs.py --kind values --source /mnt/c/Workspaces/sharedData/IRACS/inputs/IR010-001 --dest /srv/iracs-s4/inputs/values --plan staging-plan-inventory.json --apply`
   The tool hashes each source file while copying and compares it with the manifest before keeping it; any mismatch stops it with nothing further copied. It copies only the 148 planned files.
3. FIXED_ROOTS preflight as `iracs-s4` with `IRACS_OPERATOR=gary` (it stats the 148 files through the pinned root descriptor; it never opens them), written to the registered path; refresh the deployed checkout to a root-owned clone of the final evidence commit first, because the launcher reads its evidence files from the deployed checkout.

## Tested without root

`stage_inputs.py` was run as an ordinary user on invented data and, for RUN-006 only (outcome-free), on the real directory into a throwaway ext4 directory: 151 files, 379,006,034 bytes, digests verified, tree deleted. Refused in tests: a non-empty destination, an extra file, a writable file, a second hard link, a symbolic link, changed content, a source whose digest differs from the plan, and any values operation without the authorization record.
