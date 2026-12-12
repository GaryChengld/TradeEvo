# Activation change 001: owner-side deployment refresh and FIXED_ROOTS preflight commands — PREPARED, NOT EXECUTED

Status: **prepared only. The agent did not run, and cannot run, any command below** (it has no sudo and the owner reviews every privileged script in full first). Nothing here authorizes the preflight, a receipt, the owner scoring record or scientific scoring: `SCORING_EXECUTION_ENABLED` is True in code, and a production launch is still refused until the owner's record and an AUTHORIZED receipt exist.

`<E>` below is the **published evidence commit** named in `activation-results.md` (the commit that carries the activated implementation, matrix r7 and the regression records). Both scripts are reviewed, tested on scratch trees as an ordinary user, and create their reports exclusively (an existing output name is refused, evidence is never overwritten).

## 0. Review first (both scripts, in full)

```
D=/mnt/c/Workspaces/TradeEvo/strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment
less $D/owner-refresh-code.sh
less $D/owner-run-fixed-roots-preflight.sh
sha256sum $D/owner-refresh-code.sh $D/owner-run-fixed-roots-preflight.sh     # compare with activation-results.md
```

## 1. Refresh the deployed checkout to `<E>` (root-owned, fast-forward, re-checked, self-tested)

Make `<E>` available in the WSL source clone, then dry run, review its output, then apply:

```
git -C /home/gary/s4fc/verify-closure fetch origin strategy/iracs
sudo bash $D/owner-refresh-code.sh $D/code-refresh-dryrun-<yyyymmdd>.txt <E> /home/gary/s4fc/verify-closure
#   expect: IMPLEMENTATION PATHS CHANGED: yes (the activation change). That is the intended change of the execution package identity.
sudo APPLY=1 bash $D/owner-refresh-code.sh $D/code-refresh-apply-<yyyymmdd>.txt <E> /home/gary/s4fc/verify-closure
#   expect: every re-check PASS, "self-test exit: 0", values 148 files, run006 151 files, runs 0, work 0
```

## 2. FIXED_ROOTS preflight (as `iracs-s4`, outcome-free), then copy its report into the repository path

The preflight writes its report into the service account's own home (the deployed checkout is read-only to it) and the script copies it, create-only, to the registered repository path. Dry run first:

```
P=$D/fixed-roots-preflight.json
sudo bash $D/owner-run-fixed-roots-preflight.sh $D/fixed-roots-preflight-dryrun-<yyyymmdd>.txt gary <E> $P
#   expect: RESULT: dry run passed
sudo APPLY=1 bash $D/owner-run-fixed-roots-preflight.sh $D/fixed-roots-preflight-apply-<yyyymmdd>.txt gary <E> $P
#   expect: preflight exit 0; status PASS, admission FIXED_ROOTS, value_files_read 0, scoring_execution_enabled True, boundary
#           value_files_opened 0 and scoring_started false; copy identical; values 148, runs 0, work 0
```

If any command fails: stop, preserve the output, do not rerun into the same home file. Send the report files back; the agent verifies them (digests, bindings, no value read) and publishes the evidence.

## 3. What happens after the owner returns the outputs (agent, outcome-free)

1. Verify the refresh and preflight reports and the preflight's bindings against the activated implementation and the published matrix r7.
2. Publish them (new files, append-only indexes). A docs-only commit does not change the package identity; the deployed checkout is refreshed again to it with the same script (dry run reports `IMPLEMENTATION PATHS CHANGED: no`).
3. **Stop** at the receipt and owner-authorization decision: the draft receipt v9 builder is run only after that (`s4_final_controls.py ... receipt`, as `iracs-s4`, writes an UNAUTHORIZED draft to the service home). The owner scoring authorization record (R6) and the authorized receipt are separate owner decisions; neither exists.
