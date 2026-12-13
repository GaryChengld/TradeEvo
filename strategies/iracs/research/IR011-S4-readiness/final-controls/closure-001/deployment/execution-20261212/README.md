# IR011-S4 owner deployment: refresh to 620609c and FIXED_ROOTS preflight, results (2026-12-12 / 2026-12-13 UTC)

Status: **DEPLOYED_AND_PREFLIGHT_PUBLISHED. Scoring is NOT authorized.** Executed by the owner with the r2 scripts of `activation-001/closeout-001/owner-runbook.md`.
The agent ran no privileged command, opened no value file, created no owner record, authorized receipt or launch.

## Target and inputs (confirmed before the owner ran anything)

* Deployment target `620609ca4833a2e7943599d00cb0365d4bad7d2a` = implementation `cc8d40c` plus two documents-only commits (`5f1a6de` evidence, `620609c`
  targeted verification note). The implementation paths (`src`, `tools`, `tests`, `config`) are identical to `cc8d40c`; the execution package
  (92 files) has the same per-file hashes at `cc8d40c`, `5f1a6de` and `620609c`.
* Protected historical value provisioning (`30bf63e`, `values-provisioning-results-20261212.md`, `values-staging-verification-20261212.txt`): 148 files,
  7,614,421 bytes, 448 of 448 directories, `problem_count` 0, pinned inventory equals the inventory recomputed from the census manifest; all files
  `root:iracs-s4 0440`; RUN-006 151 files. The inventory pin `298e98aa…c98b` is unchanged in the code since the deployed `4cf0847`.
* Scripts: owner clone `/home/gary/iracs-owner-clone` on ext4 at `620609c`; LF digests `362f9082…13f530`, `281978fa…5220bc`, `cc0bac30…c37f3ef`
  equal the runbook.

## Step A: refresh (reports `refresh-dryrun-1.txt`, `refresh-apply-1.txt`)

Dry run: all 16 invariants PASS, 221 files changed, `IMPLEMENTATION PATHS CHANGED: yes, 11 file(s)` (s4_authorize, s4_launcher, s4_locked, s4_oplock,
s4_receipts, s4_trust, three test modules, s4_final_controls, s4_service_entry: the activation, closeout and AC-A5 implementation), `UNCHANGED`.
Apply: staged tree verified before the swap (10/10), swapped under the lock, live tree re-verified (11/11), service self-test PASS (writes to runs
and work allowed; code, inputs, run006, values and the deployment root denied), work and runs empty, 148 values and 151 run006 files.
`DEPLOYMENT STATE: REFRESHED to 620609ca… and verified (previous tree kept at /srv/iracs-s4.previous-4cf0847c6cc7)`. The agent's read-only check
afterwards: live HEAD `620609c`, 0 uncommitted entries, `/srv/iracs-s4/code` `root:root 755`, lock file `root:root 644`, layout exactly
`code home inputs runs work`, `s4_service_entry.py` and `s4_authorize.py` byte-identical to the `620609c` blobs.

## Step B: FIXED_ROOTS preflight (reports `preflight-dryrun-1.txt`, `preflight-apply-1.txt`; evidence `../fixed-roots-preflight.json`)

Run as `iracs-s4`, outcome-free, operator `gary`, under the shared lock; transferred by service authority and validated strictly as admission evidence
before publication: `PASS, FIXED_ROOTS, 0 values read or opened, run S4-RUN-001, operator denied for 4 roots, commit 620609ca4833`. Postconditions PASS
(probe scratch removed, runs and work empty, inputs unchanged, deployed checkout unchanged and clean). Preflight sha256
`e8f42c505714e65c8620fb6ea704a196f376ca9e8a0bfe9e5c9e2320ecbb13f9` (14,263 bytes; the published file has the same digest).

Reviewed fields of the report: `status PASS`, `admission FIXED_ROOTS`, `mode PRODUCTION`, `scoring_execution_enabled true`, `run_id_checked S4-RUN-001`,
`value_files_read 0`, boundary `value_files_opened 0`, `bootstrap_run false`, `census_rerun false`, `outcomes_classified false`, `scoring_started false`;
`value_manifest` 148 entries and 0 bytes read; `package` 92 files, identity `a16f254d…56e3`; `deployment.denial.all_denied true` for operator uid 1000;
`g1_lineage` 13 checks, 0 findings; `confinement_probes` 60 denied, 0 failed, decoy only; bound implementation commit `620609ca…`; bound matrix
`568422ff…81aa` (r9); `evidence_status_at_generation` preflight and owner record ABSENT, as expected.

| File | SHA-256 |
|---|---|
| `fixed-roots-preflight.json` | `e8f42c505714e65c8620fb6ea704a196f376ca9e8a0bfe9e5c9e2320ecbb13f9` |
| `refresh-dryrun-1.txt` | `1d998580e7c74e5b8af34541fbeb22046e3b7bd7940ec506cfcf7651808c7dfa` |
| `refresh-apply-1.txt` | `e7503fdcb5f5857fc6423eafa08881b44018ed52be3ea3bef460a3ddac8a2c1e` |
| `preflight-dryrun-1.txt` | `cf291771206e0b1c6c283e1b689de8e58ac5832b2dc832efad3d2cfcf230ab0b` |
| `preflight-apply-1.txt` | `ce2a7bd6fb87dacd5bf9372d05002100d1acddbd016f5d22c53caf7fc7b19d7e` |

## Observation (not a defect of the deployment)

`s4_trust.package_files` orders the protocol documents with `sorted(rglob)`, which sorts differently on Windows than on Linux, so the package identity
computed on Windows (`25126205…89cf`) differs from the Linux value (`a16f254d…56e3`) although all 92 per-file hashes are identical. Production
always measures on Linux, and the preflight's value equals an independent Linux computation at `620609c`. No change was made.

## Next

This publication is a documents-only commit F. The deployed checkout is refreshed to F with the same script (expect `IMPLEMENTATION PATHS CHANGED: no`),
then `owner-launch-s4.sh … bindings F` reports the bindings and the evidence status as the launcher derives them. The owner's scoring decision and its
approval commit A remain separate and are withheld.
