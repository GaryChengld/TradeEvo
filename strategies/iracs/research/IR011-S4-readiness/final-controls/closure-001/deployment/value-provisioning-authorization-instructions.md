# Historical value provisioning: the owner's authorization record

Status: **NOT AUTHORIZED. Nothing in this folder provisions, reads or scores historical outcome values.** This file prepares the decision; the owner takes it.

## What the owner is deciding

Whether to let the 148 protected historical value-record files be **copied byte for byte** into the root-owned, service-readable directory `/srv/iracs-s4/inputs/values`, and nothing else. It is not scoring authorization, and not authorization of the FIXED_ROOTS preflight, receipt v9, the owner scoring record or the activation change; each of those stays a separate decision.

| Bound item | Value |
|---|---|
| Plan | `staging-plan-inventory.json`, sha256 `e10ea3b25c358d501826cf13501b6192a3b0b9162f99f6ec7450e6fcd43d4cf7` |
| Files | 148 (one per registered calendar day), 7,614,421 bytes; listing digest `916c420ea55d7f0f49c43a4532296dab25330ea34b621fed42fca752c18fbb8a` (canonical JSON of the plan's 148 entries: path, day, sha256, bytes) |
| Origin of the inventory | the committed scoring manifest, whose value inventory the launcher pins (`value_inventory_sha256` `298e98aa…c98b`, contract `IRACS-DATA-0.2`); no value file was opened to build it |
| Source | `/mnt/c/Workspaces/sharedData/IRACS/inputs/IR010-001` (paths in the plan are relative to it) |
| Destination | `/srv/iracs-s4/inputs/values` (root:iracs-s4 0750, empty, verified empty after the RUN-006 staging) |
| Result attributes | files root:iracs-s4 0440 one name each; directories 0550; destination 0750; no link, no extra file |
| Tool | `stage_inputs.py`, sha256 `7d1049623d42f2fb5143a3513dfd5b23b22bc47f7e43bb0b2d1a75ca3e9e8f64` (the record is bound to this digest) |
| Draft record | `value-provisioning-authorization-DRAFT-unsigned.json`, sha256 `3a6ec6073dddf6c586da21b476280b400fe2183959defd53d3bdd0ea0ee56113` |

Permitted operations (exact text, checked by the tool): copy the planned files from the recorded source into the empty recorded destination; hash and measure each file while copying and compare with the plan, stopping at the first difference; set owner, group and modes; re-read the staged files only to verify length and sha256.

Not authorized (exact text, checked by the tool): parse, decode, classify, summarize, score or otherwise interpret any value record; copy any file not in the plan or from any other source; enable scientific scoring or run the launcher in production mode; change the scientific implementation, protocol, matrix or receipt; export, print or log the content of any value file.

## What the tool enforces

`stage_inputs.py --kind values` refuses unless `IRACS_VALUE_PROVISIONING_AUTHORIZATION` names a record that (1) has the schema and the bound fields above, equal to values it recomputes from the plan, the tool file, the `--source` and the `--dest` actually given; (2) lists exactly the permitted and not-authorized operations; (3) has `status` `AUTHORIZED`, a non-empty `owner`, `authorized_at_utc` not in the future and `valid_until_utc` not past. A dry run opens and stats no source file and reports each check. A failed copy removes everything that run created. The `--verify-only` re-read needs the same authorization.

Tested on invented data: 12 defective records (draft, no owner, expired, not yet valid, wrong plan, listing, source, destination, tool, an added permission, a removed prohibition, a wrong count) were each refused by dry run and apply; a good record staged and verified; a source digest mismatch removed the partial copy. With the real plan the unsigned draft shows no binding mismatch and is refused only because it is unsigned.

## How the owner makes the record effective (if and when they decide to)

1. Review this file, the draft, `stage_inputs.py` and `owner-stage-values.sh` in full.
2. Copy the draft to a **new** file, e.g. `value-provisioning-authorization-<date>.json`; change only `status` (`AUTHORIZED`), `owner` (the authorizing person's name), `authorized_at_utc` and `valid_until_utc` (a short window, e.g. the same day). Any other change makes the tool refuse it.
3. Dry run (reports `authorized: true` and copies nothing):
   `sudo bash …/owner-stage-values.sh …/values-staging-dryrun-<date>.txt …/value-provisioning-authorization-<date>.json`
4. Only after reviewing the dry run: the same command with `sudo APPLY=1`. It copies, re-verifies, confirms the self-test and prints `scoring remains NOT enabled`.

An unsigned or edited record, a second apply into a non-empty destination, or any other source is refused. The agent does not sign the record, does not run the script and does not read any value file.

## After provisioning (not part of this decision)

Refresh `/srv/iracs-s4/code` to the final evidence commit; FIXED_ROOTS preflight under `iracs-s4` with `IRACS_OPERATOR`; receipt v9 and matrix real-artifact reference; owner scoring authorization record; activation change, after which all test records are retaken.
