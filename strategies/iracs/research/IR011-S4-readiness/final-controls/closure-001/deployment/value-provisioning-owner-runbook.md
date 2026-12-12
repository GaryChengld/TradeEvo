# Owner runbook: protected historical value provisioning (IR011-S4)

Owner decision recorded in the task: **approve protected historical value provisioning only, subject to the owner's execution of the bound authorization record.** Scope: exactly the 148 inventoried files (7,614,421 bytes), the registered source and destination, byte copying, length and sha256 verification and the registered ownership and permissions. No parsing, classification, scoring or content export. `SCORING_EXECUTION_ENABLED` remains `False`. No scientific implementation or protocol change. Nothing merged into main.

This runbook supersedes the procedure in `value-provisioning-authorization-instructions.md` (steps 2 to 4 there; the file is preserved unchanged). Everything below is run by the owner; the agent runs no sudo, signs nothing and reads no value file.

## 0. Review before anything runs

Review in full, and compare the digests (`sha256sum`) of the files in `closure-001/deployment/`:

| File | SHA-256 |
|---|---|
| `value-provisioning-authorization-DRAFT-unsigned.json` (stays unchanged) | `3a6ec6073dddf6c586da21b476280b400fe2183959defd53d3bdd0ea0ee56113` |
| `staging-plan-inventory.json` | `e10ea3b25c358d501826cf13501b6192a3b0b9162f99f6ec7450e6fcd43d4cf7` |
| `stage_inputs.py` (the record binds this digest) | `7d1049623d42f2fb5143a3513dfd5b23b22bc47f7e43bb0b2d1a75ca3e9e8f64` |
| `make_value_authorization_record.py` | `6173e589ed5db4720b9bfe4d9dd81cb6529e4037c592da17b4b6799659695450` |
| `owner-stage-values.sh` | `0162af046a7cbe99b09611dc1deaf3ab9ca53c2401c7c6eb9b0c170e1b187f64` |
| `owner-verify-values.sh` | `f3a009bffda6e927e65dffeccb0c8c77da5cdec0127f5a70e3c60dcf7886b817` |

Preconditions that the scripts check again: deployed checkout at `4cf0847`; `inputs/values` empty (`root:iracs-s4` 0750); `inputs/run006` holds the 151 staged files; the plan digest; the record.

All commands below assume (WSL, as `gary`):
```
D=/mnt/c/Workspaces/TradeEvo/strategies/iracs/research/IR011-S4-readiness/final-controls/closure-001/deployment
```

## 1. Create the authorization record from the draft (no sudo)

The owner supplies the **actual identity** and the **actual approval time (UTC)**. The helper changes exactly four fields (`status`, `owner`, `authorized_at_utc`, `valid_until_utc`; the last is the approval time plus 24 hours), refuses a future or stale time, an altered draft and an existing output name, and never writes the draft.
```
python3 -B $D/make_value_authorization_record.py --owner "<your name>" --approved-at-utc <YYYY-MM-DDTHH:MM:SSZ> --output $D/value-provisioning-authorization-20261212.json
sha256sum $D/value-provisioning-authorization-DRAFT-unsigned.json    # must still be 3a6ec607…6113
```
Keep the printed record sha256. If a record is wrong, make a new one under a new name; never edit one. The record must be used within its validity window (both the dry run and the apply).

## 2. Dry run: require authorized=true, not merely exit 0 (sudo)

```
sudo bash $D/owner-stage-values.sh $D/values-staging-dryrun-20261212.txt $D/value-provisioning-authorization-20261212.json
echo "exit=$?"
```
Proceed only if **all** hold: exit is 0 (5 means not bound or not authorized: stop); the report contains `"authorized": true` with `"binding_mismatches": []` and `"authorization_problems": []`; its last line is exactly
`RESULT: dry run passed; record is BOUND AND AUTHORIZED (authorized=true); nothing copied`;
and it shows `values entries before: 0`, the plan digest `e10ea3b2…4cf7`, the deployed commit `4cf0847…` and `planned_files: 148`, `planned_bytes: 7614421`. The dry run opens and stats no value file.

Paste the report to the agent for review if you want a second review before the apply.

## 3. APPLY after the dry run is reviewed (sudo)

The apply refuses unless it is given the report of a passed dry run made with this exact record and plan.
```
sudo APPLY=1 bash $D/owner-stage-values.sh $D/values-staging-apply-20261212.txt $D/value-provisioning-authorization-20261212.json $D/values-staging-dryrun-20261212.txt
echo "exit=$?"
```
Success is exit 0 and the last line `RESULT: values staged and verified; self-test passed; scoring remains NOT enabled`, preceded by `{"staged": {"files": 148, "bytes": 7614421}}`, `{"verified": …}` and `SELFTEST PASS`.

**If anything fails: stop, keep every report, do not rerun, and report to the agent.** The tool removes what that run created; the script prints the entry count of `inputs/values` and refuses any non-empty destination, so a partially populated destination is never retried into.

## 4. Independent verification (sudo)

```
sudo bash $D/owner-verify-values.sh $D/values-staging-verification-20261212.txt
echo "exit=$?"
```
Expected: `VALUES VERIFICATION PASS` with `files 148`, `bytes 7614421`, `directories 448` = `expected_directories 448`, `problem_count 0`, `inventory_pin_equals_recomputed_census_inventory true`, `scoring_manifest_equals_inventory true`, `SCORING_EXECUTION_ENABLED false`; the census shows 148 files `root:iracs-s4` 0440 links=1, 447 directories 0550 and 1 directory 0750; run006 300 entries; `SELFTEST PASS` with `inputs: run006 151, values 148`; last line `RESULT: staged values verified; self-test passed; SCORING_EXECUTION_ENABLED remains False`. It reads each file only for length and sha256 and prints file names only for failures.

## 5. Publish the evidence (agent, after the owner reports success)

Tell the agent the three reports are in place. The agent reviews them, writes the provisioning results record, appends the indexes, commits the **authorization record** and the reports to `strategy/iracs` (never main), pushes, and verifies the remote HEAD against the local HEAD. The record carries the owner's name and times by design.

## Stop point

After a successful provisioning the work stops. The FIXED_ROOTS preflight instructions are prepared next; they are not part of this authorization. Scoring, receipt v9, the owner scoring record and the activation change remain separate owner decisions.
