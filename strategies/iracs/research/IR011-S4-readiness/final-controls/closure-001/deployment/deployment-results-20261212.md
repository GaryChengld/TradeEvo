# IR011-S4 deployment results (account and fixed-root layout) — 2026-12-12

Baseline `4cf0847c6cc73cc7684f9a3cfdb5443e35c36640`. Status: **DEPLOYMENT_PROVISIONED_AND_VERIFIED_EMPTY_INPUTS**. Historical outcome values were not provisioned, read or scored; scientific scoring is not enabled; no scientific implementation or protocol changed; nothing was merged into main.

## What the owner executed

The owner ran the dry run of `tools/deploy/provision-s4-account.sh`, reviewed it, then ran `sudo APPLY=1 … provision-s4-account.sh 4cf0847… /home/gary/s4fc/verify-closure` themself. The agent never used sudo and never bypassed the sudo password gate. The agent has no copy of the dry-run or apply console output (the owner pasted only that it passed); the evidence below is the actual measured state afterwards.

## Measured result

| Item | Actual |
|---|---|
| Account | `iracs-s4`, uid 62411, gid 62411, home `/srv/iracs-s4/home`, shell `/usr/sbin/nologin`; password locked (`!`, `passwd -S` status `L`); group has no members besides the account |
| Layout | `/`, `/srv`, `/srv/iracs-s4`, `code`: root:root 0755; `inputs`, `inputs/run006`, `inputs/values`: root:iracs-s4 0750; `runs`, `work`, `home`: iracs-s4:iracs-s4 0700 |
| Filesystem | ext4 on `/dev/sdd` (`rw,relatime,discard,errors=remount-ro,data=ordered`); about 1.0 TB free (minimum 4 GiB); no mount under `/srv/iracs-s4` |
| ACLs / xattrs | none on any of the ten registered paths (checked as root) |
| Code checkout | HEAD `4cf0847c6cc73cc7684f9a3cfdb5443e35c36640`, clean, tree listing identical to the reviewed clone; all root-owned, none group/other-writable, no symlink, no hard link; `ir011-s4-reviewed-evidence.json` = `df3f7210…20d` (the pin) |
| Git | `/etc/gitconfig`: `safe.directory = /srv/iracs-s4/code` only |
| Inputs | `run006` 0 entries, `values` 0 entries, `runs`/`work`/`home` 0 entries |
| Deployment identity | `1f13835128e6d987c80e5cb0da2f9d7da7fce3d3a24bf1ac2d80bf2f9ede1130` (measured by `measure_deployment` under the service account; same in both owner runs) |
| Service self-test | `SELFTEST PASS`: service writes `runs` and `work`; cannot write `code`, `inputs`, `run006`, `values` or the deployment root; probe files removed |
| Operator denial probe | 23 of 23 pass, 0 failures (interactive operator `gary`, uid 1000): list, enter and create denied on `runs`, `work`, `inputs`, `inputs/run006`, `inputs/values`, `home`; writes to `code` and the root denied; read of `code` allowed by design |

## Evidence files and digests (`closure-001/deployment/`)

| File | SHA-256 |
|---|---|
| `provisioning-precheck-nonroot-20261212.txt` | `05186e191d0473390b630f8d181839d6354389e2ab99eecb1cf0098295a1bb33` |
| `operator-denial-probe-gary-20261212.json` | `ec339d7089dff6b541cb5c12843806cf610310b556995ae6b253ab2c44b457e0` |
| `post-provisioning-operator-view-20261212.txt` | `eec60273ff64748ebec06dd687a547319f5762e233e54f94893988a7d6e1207f` |
| `post-provisioning-operator-checks-20261212.txt` | `3bdf0fc2d6ee0fbe79554b2c2bdc0a3faf1e3178b9f2683b8e39343e0e1fcea8` |
| `owner-verification-20261212.txt` (first run, original script) | `0a020e97399fe6203015a9466d7dda2c99af2c6dc6b8206015e714d95d47478d` |
| `owner-verification-20261212-002.txt` (rerun, corrected script) | `cf1d3d3d34039ef500b2327e990791069e37293c7f41cf611e4e227d2dfb06bd` |
| `owner-verify-provisioning.sh` (corrected script) | `caae32eea7e19d055b9c1eb52d151f3bd2959abb73ca61580eacc0f95aaadc51` |
| `staging-plan-inventory.json` | `e10ea3b25c358d501826cf13501b6192a3b0b9162f99f6ec7450e6fcd43d4cf7` |
| `stage_inputs.py` / `build_staging_plan.py` | `367583f7…cb4e` / `89991283…40c9` |

The first owner run (14:01 local) used the original script. When the owner ran the corrected script into the same file name, its create-only protection refused to overwrite, so the owner reran it into `-002`. The original is preserved unchanged. Both reports are consistent (same identity, same measured state). The original script text was edited in place before it was ever committed, so only its output, not its bytes, is preserved.

## Remaining limitations (unchanged or newly stated)

- Root and the owner's sudo are trusted; the control is operator-versus-service separation, and `gary` is in the `sudo` and `docker` groups (root-equivalent by design of the host).
- The deployed checkout is at `4cf0847`. It does not contain this deployment evidence commit; the launcher reads its evidence files from the deployed checkout, so the checkout must be refreshed to the final evidence commit before the FIXED_ROOTS preflight (and again after the activation change).
- `getfacl` is not installed; ACLs are checked through extended attributes (`system.posix_acl_*` would appear there). All were empty.
- The exit status of the second owner run is not itself recorded in the file; the final line `RESULT: self-test passed` is emitted only on exit 0.
- The agent could not run the real verification as root, only its output and exit-handling skeleton as an ordinary user.

## Remaining steps (in order)

1. **Stage RUN-006 (outcome-free)**: `owner-stage-run006.sh` (dry run, then `APPLY=1`). It checks the plan digest, the deployed commit and that `values` is empty, stages exactly 151 files, re-hashes them, and runs the service self-test.
2. **Owner decision: historical value provisioning** (148 files, 7,614,421 bytes, `PROTECTED_HISTORICAL_OUTCOME_VALUES`). Not authorized. `stage_inputs.py --kind values` refuses without `IRACS_VALUE_PROVISIONING_AUTHORIZATION`.
3. Refresh `/srv/iracs-s4/code` to a root-owned clone of the final evidence commit.
4. FIXED_ROOTS preflight under `iracs-s4` with `IRACS_OPERATOR` (needs values staged), written to the registered preflight path.
5. Receipt v9 and the matrix real-artifact reference; owner scoring authorization record.
6. Activation change (`SCORING_EXECUTION_ENABLED`, S3 scoring-class validator); all test records must then be retaken.
