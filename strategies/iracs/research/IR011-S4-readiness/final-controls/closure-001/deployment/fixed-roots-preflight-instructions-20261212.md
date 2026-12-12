# FIXED_ROOTS preflight: findings, exact remaining requirements and the authorization decision — 2026-12-12

Status: **PREPARED. NOTHING RUN. THE DECISION IS THE OWNER'S.** Baseline: provisioning evidence published at `30bf63e` (deployment identity `04e79d99…57df`, values and RUN-006 staged and verified, `SCORING_EXECUTION_ENABLED` False). Nothing here reads or interprets a value, classifies an outcome, scores, changes the implementation or protocol, or merges into main.

## 1. Two findings that decide the order (both verified in code)

**F1. As built, a FIXED_ROOTS preflight cannot save its result.** `tools/s4_final_controls.py` (`preflight`, line 170) writes the fixed-roots report to `L.REPO_PATHS["preflight"]` inside the running checkout, which must be the deployed `/srv/iracs-s4/code` (the launcher refuses any other). That tree is root-owned and the service account cannot write it (the self-test proves it). The tool would pass every check and then fail at the write. A small `tools/` change is needed: write the report to the service account's `home` (`/srv/iracs-s4/home/fixed-roots-preflight.json`), from which the owner copies it into the repository.

**F2. A preflight taken before the activation change is invalid for the activated code, and one taken after is refused.** The preflight binds `execution_package_sha256`, which covers every `src/python/iracs/*.py`, the verifier, the reference resampler, the S4 configuration and the S1 protocol documents. The activation change edits `s4_launcher.py` (the flag) and the S3/S4 receipt validators, so the package identity changes. But `s4_trust.validate_preflight` requires `scoring_execution_enabled is False`, which an activated build records as True. So the preflight must be produced once, from the final activated code, and `validate_preflight` must stop requiring a disabled flag (keeping `value_files_read == 0`, the property that matters). A rehearsal preflight taken now on `4cf0847` code would be superseded and is not a step toward the receipt.

Evidence commits do not disturb the package: implementation paths (`src`, `tools`, `tests`, `config`) are unchanged between `4cf0847` and `30bf63e` (checked: empty diff), and the launcher accepts a bound commit that is an ancestor with those paths unchanged.

## 2. Exact remaining requirements

| # | Requirement | Who | Exact content | Notes |
|---|---|---|---|---|
| R1 | **Activation change set** (one change, one retake) | owner decides; agent implements | `s4_launcher.py`: `SCORING_EXECUTION_ENABLED = True` and `REPO_PATHS["traceability_matrix"]` to the new matrix file; `s3_receipts.validate_receipt`: stop refusing the SCORING class unconditionally (the S3 validator) and validate the owner-authorized scoring receipt; `s4_receipts.require_scoring_authority` accordingly; `s4_trust.validate_preflight`: drop the disabled-flag clause; `tools/s4_final_controls.py`: fixed preflight written to the service `home`, receipt v9 builder; update the tests that assert the disabled state (`test_ir011_s3b1_amended`, `test_ir011_s4_repair001`, `test_ir011_s4_runner`) | With the flag True and no owner record, the launcher still stops at the receipt gate (`validate_owner_authorization`), so activation alone starts nothing |
| R2 | **Matrix acceptance** | agent | New matrix revision (r7, a new file; r6 is preserved): the 23 reviewed test records retaken after R1 (17 win32 modules, 6 linux modules on a clean ext4 clone), `completeness_blockers == []`, evidence binding by ancestry with unchanged implementation paths | The README step "updated matrix real-artifact reference" is **not required**: `validate_matrix` does not consume the preflight, r6 already has 0 blockers and its three real-artifact units already carry evidence. Skipping it avoids an intermediate stage |
| R3 | **Refresh of the deployed checkout** (three times: after the R1/R2 commit; after the preflight is committed; after the owner record is committed) | owner runs `owner-refresh-code.sh` | Fast-forward in place, re-check every registered condition, service self-test; reports whether implementation paths changed | The launcher reads the matrix, preflight and owner record from the deployed checkout |
| R4 | **FIXED_ROOTS preflight** | owner runs as `iracs-s4` | `sudo -u iracs-s4 env IRACS_OPERATOR=gary python3 /srv/iracs-s4/code/strategies/iracs/tools/s4_final_controls.py /srv/iracs-s4/inputs/run006 /srv/iracs-s4/inputs/values /srv/iracs-s4/runs /srv/iracs-s4/work preflight`, then the owner copies the report from `/srv/iracs-s4/home` into `closure-001/deployment/fixed-roots-preflight.json` in the worktree; agent verifies, commits | Dry launch only: 0 value files read, the pinned root descriptor stats the 148 files by metadata; records the operator denial for `gary` and the deployment admission |
| R5 | **Receipt v9** | agent builds, owner reviews | Class `SCIENTIFIC_SCORING_RECEIPT`, schema `IRACS-IR011-S4-SCORING-RECEIPT-1`, run `S4-RUN-001`, grants `["OUTCOME_VALUE_READ_FOR_THE_REGISTERED_S4_SCORING_RUN"]`, field scope, and the 29 launcher binding keys (protocol, registration, calendar, registry, census seal, RUN-006 and value inventories, guard projection, G1 receipt, config, verifier, resampler, implementation commit, matrix, preflight, scoring manifest, owner record, package, environment, roots, field scope) | Environment identity depends on the kernel, Python and the measured deployment: a WSL kernel or Python update, or any change to the layout, invalidates it |
| R6 | **Owner scoring authorization record** | owner | Markdown with exactly one fenced JSON object at `research/IR011-S4-readiness/scoring-authorization/owner-scoring-authorization.md`: `authority` `PROJECT_OWNER`, `approval` `EXPLICIT_OWNER_WRITTEN_APPROVAL`, `run_id` `S4-RUN-001`, `single_run` true, the one grant, the field-scope digest, and every binding above except its own hash, each equal to what the launcher derives itself | Separate owner decision; not granted by anything in this folder. Made from a draft the agent prepares, as with the value record |
| R7 | **Launch invocation** | owner decides | `launch()` is a Python call (no command-line entry point exists). A short invocation as `iracs-s4` is needed at that time | Outside this decision; not built now |

Order: R1 → R2 → commit → R3 → R4 → commit → R3 → R5 → R6 → commit → R3 → R7. Two owner approvals gate real use: the activation change set (R1), and the scoring authorization record (R6).

## 3. The decision requested now: FIXED_ROOTS preflight authorization

* **Option A (recommended): authorize the activation change set (R1, R2) now**, then run the single FIXED_ROOTS preflight (R3, R4) from the activated commit. One implementation change, one retake of the test records, one preflight; no stale rehearsal. The flag becomes True in code, but nothing can launch without R5 and R6.
* **Option B: a rehearsal preflight on the current code.** Needs the F1 `tools/` change anyway, and its result is superseded by R1. Not recommended.
* **Option C: withhold.** Everything stays as published.

## 4. Refresh procedure (when a target commit exists)

`owner-refresh-code.sh` (new, tested on a scratch tree as an ordinary user; sha256 recorded in the results of its first use). It fast-forwards `/srv/iracs-s4/code` in place and re-checks the registered conditions; it never touches `inputs`, `runs`, `work` or `home`, and refuses while a run is reserved or `work` is not empty.
```
D=/mnt/c/Workspaces/TradeEvo/strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment
git -C /home/gary/s4fc/verify-closure fetch origin strategy/iracs          # makes the target commit available as the source
sudo bash $D/owner-refresh-code.sh $D/code-refresh-dryrun-<date>.txt <COMMIT> /home/gary/s4fc/verify-closure
sudo APPLY=1 bash $D/owner-refresh-code.sh $D/code-refresh-apply-<date>.txt <COMMIT> /home/gary/s4fc/verify-closure
```
The dry run states whether implementation paths change. For a documents-only target (for example `30bf63e`) the package identity is unchanged.

## 5. Limitations

Root and the owner's sudo are trusted. The provisioning evidence and this document do not authorize the preflight, the receipt, the matrix, the scoring record or the activation. The refresh script and the preflight path have not run as root or as the service account; the preflight tool change (F1) does not exist yet. The source value ledgers on the Windows volume remain readable to the interactive operator.
