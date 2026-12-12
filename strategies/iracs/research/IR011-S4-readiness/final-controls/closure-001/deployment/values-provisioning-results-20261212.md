# IR011-S4 protected historical value provisioning results — 2026-12-12

Baseline `4cf0847`; package published at `3721c2b`. Status: **VALUES_PROVISIONED_AND_VERIFIED**. Scope: byte copy of exactly the 148 inventoried value-record files, length and sha256 verification, registered ownership and permissions. No value was parsed, classified, summarized, scored or exported; the agent never opened, stat-ed or read a value file; scientific scoring is not enabled (`SCORING_EXECUTION_ENABLED` is `False`); no scientific implementation or protocol changed; nothing was merged into main. The agent used no sudo and did not create or sign the authorization record.

## What the owner executed

| Step | Time (UTC) | Command (sudo where stated) | Report |
|---|---|---|---|
| Record made from the unchanged draft | 20:05:58 (approval time supplied by the owner) | `make_value_authorization_record.py --owner "Gary Cheng" --approved-at-utc 2026-12-12T20:05:58Z` | `value-provisioning-authorization-20261212.json` |
| Dry run | 20:06:25 | `owner-stage-values.sh` | `values-staging-dryrun-20261212.txt` |
| APPLY | 20:07:15 | `APPLY=1 owner-stage-values.sh … DRYRUN_REPORT` | `values-staging-apply-20261212.txt` |
| Independent verification | 20:07:37 | `owner-verify-values.sh` | `values-staging-verification-20261212.txt` |

The owner reported exit status 0 for the verification. The reports record `RESULT:` lines that the scripts print only on success; they do not record numeric exit codes.

## Review: identities, digests, validity, consistency

| Check | Result |
|---|---|
| Unsigned draft | unchanged: `3a6ec6073dddf6c586da21b476280b400fe2183959defd53d3bdd0ea0ee56113` |
| Record vs draft | exactly four fields differ: `status` (`AUTHORIZED`), `owner` (`Gary Cheng`), `authorized_at_utc` (`2026-12-12T20:05:58Z`), `valid_until_utc` (`2026-12-13T20:05:58Z`, 24.0 h) |
| Record bindings | plan sha256 `e10ea3b2…4cf7`, value listing `916c420e…bb8a`, 148 files, 7,614,421 bytes, `stage_inputs.py` sha256 `7d104962…8f64`, source `/mnt/c/Workspaces/sharedData/IRACS/inputs/IR010-001`, destination `/srv/iracs-s4/inputs/values`: each equals the file or constant it binds (recomputed here) |
| Validity | dry run, apply and verification all fall inside the window; the record was issued before the dry run; it expires 2026-12-13T20:05:58Z and is spent (a second apply is refused by the non-empty destination) |
| Dry run | the report names the exact record digest and plan digest, `authorized: true`, no binding mismatch, no authorization problem, `values entries before: 0`, 148 files and 7,614,421 bytes planned, nothing copied |
| APPLY | accepted the exact dry-run report (digest `4eef9507…e7b1` equals the file); `{"staged": {"files": 148, "bytes": 7614421}}`, `{"verified": {"files": 148, "bytes": 7614421}}`, 148 files and 448 directories, `SELFTEST PASS` with `inputs: run006 151, values 148` |
| Independent verification | `VALUES VERIFICATION PASS`: 148 files, 7,614,421 bytes, 448 of 448 directories, `problem_count` 0; the pinned value inventory equals the one recomputed from the census manifest in the deployed checkout and equals the plan and the deployed scoring manifest entry for entry; `SCORING_EXECUTION_ENABLED` false; census 148 files `root:iracs-s4` 0440 links=1, 447 directories 0550, root 0750; run006 300 entries; runs and work 0 entries; `SELFTEST PASS` |
| Deployment identity | `04e79d996325a25dcb6d80ef5ac8f9923dcaa81af231945bbe96f292c3d257df` in the apply and the verification (history: empty inputs `1f138351…1130`, RUN-006 staged `bd886fdb…9b40`, values staged `04e79d99…57df`) |

## Evidence files and digests (`closure-001/deployment/`)

| File | SHA-256 |
|---|---|
| `value-provisioning-authorization-20261212.json` | `2d0b6f6b1be8c37678758da4563a0789e871c2d9ebb5078ff2648152c1a7b0ca` |
| `values-staging-dryrun-20261212.txt` | `4eef9507d5ea60b36c3743bd1c2789a39bb22a817ce8bf3f000f4f71f0c1e7b1` |
| `values-staging-apply-20261212.txt` | `5750a41b2693cf1be6032b0b3972f42927ab7fcbb364baefd0fd271e17542a07` |
| `values-staging-verification-20261212.txt` | `52e5c721d26dce6b7b31c404c51d40d9a07d84ccae165df767d55c2a5013199a` |
| `value-provisioning-authorization-DRAFT-unsigned.json` (unchanged) | `3a6ec6073dddf6c586da21b476280b400fe2183959defd53d3bdd0ea0ee56113` |

## Remaining limitations

- Root and the owner's sudo are trusted; the control is operator-versus-service separation. `gary` is in the `sudo` and `docker` groups.
- The owner identity and approval time in the record are the owner's own assertion; nothing independent attests them. The record's binding to the plan, tool and operations is mechanical.
- The staging tool necessarily read the value bytes to copy and hash them; it did not parse or print them. The agent did not read them.
- The original value ledgers under `IR010-001` on the Windows volume are unchanged and remain readable to the interactive operator. The protection boundary covers the staged copy under `/srv/iracs-s4`, not the source; changing the source's retention or permissions was outside this authorization.
- `/srv/iracs-s4/code` is still at `4cf0847`, before the provisioning evidence commits; it must be refreshed before the FIXED_ROOTS preflight (the refresh and the preflight instructions are prepared next, after this evidence is published).
- The agent could not run privileged scripts itself; the executed output is the owner's.

## Not authorized by this provisioning

The FIXED_ROOTS preflight, receipt v9, matrix real-artifact acceptance, the owner scoring authorization record and the activation change (`SCORING_EXECUTION_ENABLED`, S3 scoring-class validator) remain separate owner decisions and are not granted.
