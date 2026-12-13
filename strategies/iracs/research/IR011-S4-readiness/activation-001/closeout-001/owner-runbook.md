# IR011-S4 consolidated owner-side deployment runbook (closeout 001)

Status: **prepared, not executed.** This package authorizes nothing about scientific scoring. Nothing below reads a historical value file except the one
final `launch` step, which exists only after your separate written scoring decision. Run every script as a **dry run first** (the default); each one
prints what it checked and changes nothing until you add `APPLY=1`.

`<E>` is the evidence commit named in the closeout report (the commit that carries this file). Replace it everywhere. `<F>` is the documents-only commit
that publishes the preflight (step 4). `<A>` is the approval commit that introduces your scoring record (step 6, your separate decision).

## 0. The files and their identities

Run all of this from a Linux clone on WSL ext4, never from `/mnt/c`. The scripts are stored with LF line endings.

| File (in `strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment/`) | SHA-256 (LF) | Replaces |
|---|---|---|
| `owner-refresh-code-r2.sh` | `362f90825330f3c8d3d3a9021d20b4509f15edba1a0f3925abb4df45bf13f530` | `owner-refresh-code.sh` (r1, **withdrawn, do not use**) |
| `owner-run-fixed-roots-preflight-r2.sh` | `281978fab3ffcd776bdef5060b4b919f28f709bf1ae551ed4d5bdcd88d5220bc` | `owner-run-fixed-roots-preflight.sh` (r1, **withdrawn, do not use**) |
| `owner-launch-s4.sh` | `cc0bac304d00c087bd2570c5f1da46473db11749a83da7722404c76f6c37f3ef` | new |

Check them before you run anything: `sha256sum owner-refresh-code-r2.sh owner-run-fixed-roots-preflight-r2.sh owner-launch-s4.sh`. Read each script in
full. They run as root; a script that differs from the table must not be run.

What every script does for safety (and what the rehearsal tests proved on an invented tree): it re-executes itself under a minimal environment (no
inherited Git, Python, loader or locale variables, no user or system Git configuration); it refuses `IRACS_REHEARSAL_*` settings when run as root; it
creates its report exclusively (an existing report is never overwritten); every command status is checked and no success line is printed after a
failed command or postcondition; and the service-account steps run with `env -i`, `python3 -I -B`, no terminal and a fixed argument list.

## 1. One-time preparation

```
git clone --no-hardlinks <your remote or local source> ~/iracs-owner-clone     # on WSL ext4; mode 0755 or tighter, owned by you
git -C ~/iracs-owner-clone fetch origin strategy/iracs
git -C ~/iracs-owner-clone checkout --detach <E>
git -C ~/iracs-owner-clone rev-parse HEAD                                       # must print <E>
```

The refresh script reads this clone only through a fresh root-owned staging repository. It must be owned by you or root and not writable by group or
others. Pick a folder for the reports (any folder; the scripts create each report exclusively), for example `~/s4-reports/`.

## 2. Refresh the deployed checkout to `<E>`

```
cd ~/iracs-owner-clone/strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment
sudo bash owner-refresh-code-r2.sh ~/s4-reports/refresh-dryrun-1.txt <E> ~/iracs-owner-clone
```

Read the report. It lists every invariant of the live checkout, whether the **implementation paths change** (they do: this is the activation repair, so
the package identity changes and every earlier preflight, matrix and receipt is superseded), and `RESULT: dry run passed; nothing changed`. Then:

```
sudo APPLY=1 bash owner-refresh-code-r2.sh ~/s4-reports/refresh-apply-1.txt <E> ~/iracs-owner-clone
```

It stages the new tree beside the live one (the live checkout is untouched), verifies the staged tree before the swap, swaps with two renames under the
shared lock, re-verifies the live tree, runs the service self-test, and keeps the previous tree at `/srv/iracs-s4.previous-<12 hex of the old commit>`.
Success ends with `DEPLOYMENT STATE: REFRESHED to <E> and verified`.

**If it does not succeed**, the last line says `DEPLOYMENT STATE: ...`. Do not rerun blindly. Send the report back.

| State | Meaning | What to do |
|---|---|---|
| `UNCHANGED` | a precondition failed before anything changed | fix what the report names, rerun the dry run |
| `UNCHANGED (a partial .code-new may remain ...)` | staging failed; the live checkout was never touched | remove `/srv/iracs-s4/.code-new`, then rerun |
| `ROLLED BACK ... and verified` | the new tree failed its post-checks; the old tree is back and verified; the failed tree is at `/srv/iracs-s4.failed-refresh-<12 hex>` | send the report; do not delete the failed tree |
| `NO CHECKOUT IN PLACE (the live tree is at ...)` | the swap was interrupted between its two renames | the report names the previous tree; the launcher refuses until it is restored; send the report |
| `QUARANTINED` | even the rollback failed. No usable checkout may be in place, and the launcher refuses a deployment without one | send the report; do nothing else; restore by hand only after review |
| `another operation ... holds the operations lock` | a preflight, launch or recovery is running (or was killed and left its process) | wait for it to finish; never delete the lock file |

## 3. The FIXED_ROOTS preflight (outcome-free)

```
cd ~/iracs-owner-clone/strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment
DEST=~/iracs-owner-clone/strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment/fixed-roots-preflight.json
sudo bash owner-run-fixed-roots-preflight-r2.sh ~/s4-reports/preflight-dryrun-1.txt gary <E> "$DEST"
sudo APPLY=1 bash owner-run-fixed-roots-preflight-r2.sh ~/s4-reports/preflight-apply-1.txt gary <E> "$DEST"
```

`gary` is the interactive account whose denial is recorded. The preflight runs as `iracs-s4`, takes the shared lock itself, opens no value file, scores
nothing and classifies nothing. Its report travels by **service authority**: a second `iracs-s4` command opens the report without following links,
checks that it is a private regular file `iracs-s4` owns with the digest the preflight printed, and streams the bytes to root. Root never opens the
service-writable path. Root then validates the document strictly as admission evidence and checks that `runs/` and `work/` are still empty, the probe
scratch is gone and the checkout is unchanged, and only then publishes the verified bytes to `$DEST` (create-only). The tool itself already refuses
to publish a report that the launcher's own admission predicate would refuse (wrong run, bootstrap or census rerun recorded, no operator denial,
inconsistent deployment identity); such a report is kept in the service home as `fixed-roots-preflight-NOT-ADMISSION-*.json` and is never evidence.

Success ends with `RESULT: FIXED_ROOTS preflight produced, validated and published`. Any other `RESULT:` line is a failure; nothing was published to `$DEST`.

## 4. Return the outputs; documents-only publication and refresh

Send me the reports from steps 2 and 3 (and `$DEST`). I verify them, publish the preflight and the reports in a documents-only commit `<F>` (no
implementation path changes, so the package identity does not move) and tell you to refresh to `<F>`: run step 2 again with `<F>` (the report will say
`IMPLEMENTATION PATHS CHANGED: no`). The deployed checkout must contain the preflight, because the launcher reads it from the deployed tree.

## 5. The bindings your record must name

```
sudo bash owner-launch-s4.sh ~/s4-reports/bindings-dryrun-1.txt bindings <F>
sudo APPLY=1 bash owner-launch-s4.sh ~/s4-reports/bindings-1.txt bindings <F>
```

The service entry prints, as outcome-free JSON, the expectations the launcher derived on its own (29 binding keys; your record names all but its own hash) (implementation commit, package, environment,
matrix, preflight, manifest, inventory, projection and the rest), the registered grant, and the status of each evidence item (the matrix and the
preflight must read `VALID`; the owner record reads `ABSENT` until you write it). Nothing is written and no value file is opened.

## 6. Your separate scoring decision (not part of this package)

Nothing in steps 1 to 5 authorizes scoring. If you decide to authorize **the one frozen run `S4-RUN-001`**:

1. Write the record at its fixed path `strategies/iracs/research/IR011-S4-readiness/scoring-authorization/owner-scoring-authorization.md`: one fenced JSON
   object with `schema` (the owner record schema), `authority: PROJECT_OWNER`, `approval: EXPLICIT_OWNER_WRITTEN_APPROVAL`, `run_id: S4-RUN-001`,
   `single_run: true`, the registered `grants`, the registered `field_scope_sha256`, and every binding from step 5 **except**
   `owner_authorization_record_sha256`. I do not create or sign this record.
2. Commit it as **its own approval commit `<A>`**: the commit must add only this record (and documents), change no file under `src/`, `tools/`,
   `tests/` or `config/`, and descend from the implementation commit the record names. The record must never be edited afterwards (a second commit that
   touches it makes the launcher refuse it). After review, refresh the deployed checkout to `<A>` (step 2 with `<A>`).
3. `sudo APPLY=1 bash owner-launch-s4.sh ~/s4-reports/assemble-1.txt assemble <A>`: the service entry re-derives every expectation, requires your record
   (exact authenticated bytes, bound to the approval commit), authenticates the canonical receipt and writes it create-only into the service home.
4. `sudo APPLY=1 CONFIRM=S4-RUN-001 bash owner-launch-s4.sh ~/s4-reports/launch-1.txt launch <A>`: the production launch. This is the first step that
   opens a value file.

## 7. What stays your responsibility (limitations)

* Root and your escalation are trusted. The shared lock excludes the registered operations from one another; it is not a defence against a hostile root.
* The restricted entry narrows the intended invocation; it is not a boundary against code that already runs as `iracs-s4`. The OS ownership of the
  layout and your control of `sudo` are the boundary.
* I could not run any of these scripts as root or on `/srv/iracs-s4`. They were rehearsed as written on invented trees by a non-root user (see the
  closeout results). The first real run is yours; read each dry-run report before you apply.
* The scientific implementation, the protocol, thresholds, estimators, gates and verdict rules are unchanged by this package.
