# IR011-S4 deployment runbook (closure-001): dedicated service account on WSL2 native ext4

Status: PREPARED, NOT PROVISIONED. Scientific scoring authorization is WITHHELD. Nothing in this runbook reads, stages or opens a historical outcome value. Every command marked OWNER-SIDE changes system accounts or system files and needs the owner's explicit approval; this task did not run any of them.

## Why a dedicated account

The locked children confine the code. They do not confine the account that owns the launching process, the staged copies and the run directories: an interactive operator who shares that account can read every protected byte. The only control that holds against the operator is the kernel's file ownership: a different uid with no membership in the service group. The launcher therefore admits a production launch only when the process **is** the service account and the measured layout is exactly the registered one.

## The registered deployment (`config/ir011-s4-production-roots.json`, schema ROOTS-2)

| Item | Value |
|---|---|
| Service account | `iracs-s4`, uid and gid 62411, no interactive shell (`/usr/sbin/nologin`), password locked, home `/srv/iracs-s4/home`, no other member in its group |
| Deployment root | `/srv/iracs-s4`, root:root 0755, every ancestor root-owned and not group or world writable, native ext4, no ACL, no alias, no bind mount |
| `code` | root:root 0755; a clean checkout of exactly the implementation commit; the service account cannot write it |
| `inputs/run006` | root:`iracs-s4` 0750; sealed outcome-free RUN-006 decisions; files root-owned 0440, one name each |
| `inputs/values` | root:`iracs-s4` 0750; authorized value files, root-owned 0440. **Not provisioned**: real outcome provisioning is unauthorized |
| `runs` | `iracs-s4` 0700; reservations, staging, published runs, failures, diagnostics (the protected exports) |
| `work` | `iracs-s4` 0700; private staging of the confined children; must be empty before a launch |

`s4_deploy.measure_deployment` raises unless every row holds. Its measurement (account, ownership, modes, mounts, input counts) becomes part of the execution-environment identity that the preflight, the matrix, the receipt and the owner's authorization bind, so a later change of any of it refuses the launch. A preflight run from any other roots is a DIAGNOSTIC_OVERRIDE and is refused as admission evidence.

## OWNER-SIDE commands

All run in WSL2 (Ubuntu) from a clone at the implementation commit (`COMMIT`), as the owner. `SOURCE` is that clone.

1. Review and dry-run (changes nothing):
   `sudo bash SOURCE/strategies/iracs/tools/deploy/provision-s4-account.sh COMMIT SOURCE`
2. Apply (creates the group and the account with no interactive shell, the layout and the immutable code checkout; configures `git safe.directory` for the root-owned checkout):
   `sudo APPLY=1 bash SOURCE/strategies/iracs/tools/deploy/provision-s4-account.sh COMMIT SOURCE [RUN006_SOURCE]`
3. Service-account self-test (measures the deployment as the account itself):
   `sudo -u iracs-s4 bash /srv/iracs-s4/code/strategies/iracs/tools/deploy/s4-service-selftest.sh`
4. Operator denial probe, run as the interactive operator (not root, not the service account), saved as new evidence:
   `bash /srv/iracs-s4/code/strategies/iracs/tools/deploy/s4-operator-denial-probe.sh > denial-probe-<date>.json`
   Every probe on `runs`, `work`, `inputs`, `inputs/run006`, `inputs/values` and `home` must show a denied principal; the code tree may be listed but not written.
5. Diagnostic and admission preflights, as the service account (outcome-free: metadata only):
   `sudo -u iracs-s4 env IRACS_OPERATOR=<interactive account> python3 /srv/iracs-s4/code/strategies/iracs/tools/s4_final_controls.py /srv/iracs-s4/inputs/run006 /srv/iracs-s4/inputs/values /srv/iracs-s4/runs /srv/iracs-s4/work preflight`
   This writes the FIXED_ROOTS preflight to the registered path **only** when the deployment admits and the values directory holds the inventoried files. Staging the value files is a separate owner decision (see below).

## Not done here, and why

* **Real value staging.** The fixed-roots preflight stats every inventoried value file through the pinned root descriptor, so it cannot pass until the value files are provisioned under `inputs/values`. That is real outcome provisioning, which is unauthorized. This runbook gives no command for it. When the owner authorizes it, the owner provisions root-owned 0440 copies of exactly the inventoried files and re-runs step 5.
* **Scoring authorization**, the activation change (`SCORING_EXECUTION_ENABLED`), and the S3 scoring-class validator.
* **Root and the owner's sudo** are trusted. A process that can become root, or a hypervisor-level reader of the WSL disk, is outside the threat model; the control is operator-versus-service separation.

## Recovery after an interruption

Never start another launch while `work/` is non-empty. Run `recover_interrupted` as the service account (it takes the run's liveness lock, stops and proves gone both child processes, preserves the reservation, the staged protected export and the failure evidence, removes only the staged value copies and writes `<run>.FAILED/FAILURE.json`). A sealed run is finished only after independent verification, otherwise it is quarantined. There is no automatic retry; the run id stays spent.

## What was demonstrated without owner-side changes

On native ext4, with the current account standing in for root and the service account, the stand-in layout in `tests/s4_deploy_fixtures.py` exercises every ownership, mode, ancestor, alias, mount, ACL, input and work-area rule of `measure_deployment`, the mode analysis of a denied principal, and the supervised interruption and recovery states with real confined children. That is evidence for the rules, not for the separation of two real accounts; separation is demonstrated only by steps 3 and 4 after provisioning.
