#!/bin/bash
# Owner-side FIXED_ROOTS preflight (outcome-free). PREPARED, NOT EXECUTED by the agent. Dry run is the default.
#   sudo bash owner-run-fixed-roots-preflight.sh OUTPUT_FILE OPERATOR COMMIT DEST_FILE            dry run: checks only, runs nothing as the service account
#   sudo APPLY=1 bash owner-run-fixed-roots-preflight.sh OUTPUT_FILE OPERATOR COMMIT DEST_FILE    run the preflight as iracs-s4, then copy its report to DEST_FILE
# OUTPUT_FILE  this script's report (created exclusively, never overwritten).
# OPERATOR     the interactive account whose denial the preflight records (for example gary): an existing, non-root account other than iracs-s4.
# COMMIT       the commit the deployed checkout must be at (from owner-refresh-code.sh).
# DEST_FILE    the registered repository path of the preflight (closure-001/deployment/fixed-roots-preflight.json) in the owner's worktree; created
#              exclusively. The service account cannot write the read-only deployed checkout, so its report is written to its own home first.
# What runs: tools/s4_final_controls.py ... preflight as iracs-s4 (dry launch: authenticates every outcome-free input, stats the 148 value files
# by metadata through the pinned root descriptor, opens none, probes the confinement on invented decoys, measures the environment and the
# deployment, records the denial of OPERATOR). It reads no value, classifies no outcome and scores nothing.
# Exit status: 0 success; 2 usage/refusal before anything ran; 3 a check failed or the preflight failed (preserve the report, do not rerun into
# the same home file); 4 the report could not be written; otherwise the failing step's status.
set -u
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
OUT=${1:?usage: sudo [APPLY=1] bash owner-run-fixed-roots-preflight.sh OUTPUT_FILE OPERATOR COMMIT DEST_FILE}
OPERATOR=${2:?usage: ... OPERATOR}
COMMIT=${3:?usage: ... COMMIT}
DEST=${4:?usage: ... DEST_FILE}
R=/srv/iracs-s4
CODE=$R/code
HOMEDIR=$R/home
PRE=$HOMEDIR/fixed-roots-preflight.json
TOOL=$CODE/strategies/iracs/tools/s4_final_controls.py
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
echo "# FIXED_ROOTS preflight, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), APPLY=${APPLY:-0}, operator $OPERATOR"
fail() { echo "ABORT: $1"; exit 3; }
echo "== preconditions"
printf '%s' "$COMMIT" | grep -qE '^[0-9a-f]{40}$' || fail "COMMIT is not a 40-hex commit id"
[ "$OPERATOR" != root ] && [ "$OPERATOR" != iracs-s4 ] && id "$OPERATOR" >/dev/null 2>&1 || fail "OPERATOR must be an existing account other than root and iracs-s4"
[ "$(git -C $CODE rev-parse HEAD)" = "$COMMIT" ] || fail "the deployed checkout is not at $COMMIT"
[ -z "$(git -C $CODE status --porcelain)" ] || fail "the deployed checkout is not clean"
[ -f "$TOOL" ] || fail "the preflight tool is missing from the deployed checkout"
grep -q "service_home()" "$TOOL" || fail "the deployed tool does not write to the service home (deployed checkout is not the activated implementation)"
[ "$(find $R/inputs/run006 -type f | wc -l)" = 151 ] || fail "inputs/run006 does not hold 151 files"
[ "$(find $R/inputs/values -type f | wc -l)" = 148 ] || fail "inputs/values does not hold 148 files"
[ "$(find $R/work -mindepth 1 | wc -l)" = 0 ] || fail "the work area is not empty"
[ "$(find $R/runs -mindepth 1 | wc -l)" = 0 ] || fail "the runs area is not empty (no run may exist or be reserved)"
[ ! -e "$PRE" ] || fail "$PRE already exists (the service report is create-only; preserve it and decide deliberately)"
[ ! -e "$DEST" ] || fail "$DEST already exists (evidence is never overwritten)"
[ -d "$(dirname "$DEST")" ] || fail "the destination folder does not exist"
echo "deployed checkout at $COMMIT, clean; run006 151 files; values 148 files; runs and work empty; no earlier preflight in the service home"
if [ "${APPLY:-0}" != 1 ]; then echo "RESULT: dry run passed; nothing was run as the service account"; exit 0; fi
echo "== preflight as iracs-s4 (HOME and the probe scratch directory are the service home; bytecode is not written)"
runuser -u iracs-s4 -- env HOME=$HOMEDIR IRACS_LOCKED_TEST_DIR=$HOMEDIR/preflight-probes PYTHONDONTWRITEBYTECODE=1 IRACS_OPERATOR="$OPERATOR" \
    bash -c "cd $HOMEDIR && python3 -B $TOOL $R/inputs/run006 $R/inputs/values $R/runs $R/work preflight"
RC=$?
echo "preflight exit: $RC"
[ "$RC" = 0 ] || { echo "RESULT: PREFLIGHT FAILED (exit $RC); nothing was copied; preserve this report"; exit 3; }
[ -f "$PRE" ] || { echo "RESULT: the preflight reported success but wrote no report"; exit 3; }
echo "== the report and its copy"
SHA=$(sha256sum "$PRE" | cut -d' ' -f1)
echo "service report $PRE: $(stat -c %s "$PRE") bytes, sha256 $SHA, owner $(stat -c %U:%G "$PRE")"
set -C
cat "$PRE" > "$DEST" || { set +C; echo "RESULT: could not create $DEST exclusively"; exit 3; }
set +C
[ "$(sha256sum "$DEST" | cut -d' ' -f1)" = "$SHA" ] || { echo "RESULT: the copy differs from the service report"; exit 3; }
echo "copied to $DEST (sha256 $SHA)"
echo "== summary of the report (outcome-free document)"
python3 -B - "$DEST" <<'PY'
import json, sys
r = json.load(open(sys.argv[1], encoding="utf-8"))
print("status", r["status"], "| mode", r["mode"], "| admission", r["admission"], "| value_files_read", r["value_files_read"],
      "| scoring_execution_enabled", r["scoring_execution_enabled"])
print("boundary", json.dumps(r["boundary"], sort_keys=True)[:400])
print("checks", {k: v.get("passed") for k, v in r["checks"].items()})
b = r["bindings"]
for k in ("implementation_commit", "execution_package_sha256", "execution_environment_sha256", "execution_roots_sha256", "value_inventory_sha256",
          "traceability_matrix_sha256", "scoring_manifest_sha256", "preflight_sha256", "owner_authorization_record_sha256"):
    print(" ", k, b.get(k))
PY
echo "== after"
echo "values $(find $R/inputs/values -type f | wc -l) files, run006 $(find $R/inputs/run006 -type f | wc -l) files; runs $(find $R/runs -mindepth 1 | wc -l), work $(find $R/work -mindepth 1 | wc -l) entries"
[ -d "$HOMEDIR/preflight-probes" ] && echo "probe scratch left in the service home: $(find $HOMEDIR/preflight-probes | wc -l) entries" || echo "probe scratch directory removed"
echo "RESULT: FIXED_ROOTS preflight written and copied; no value file was opened; scoring not started"
exit 0
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
