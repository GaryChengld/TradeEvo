#!/bin/bash
# Owner-side staging of the OUTCOME-FREE RUN-006 sealed decisions into /srv/iracs-s4/inputs/run006 (151 files, 379,006,034 bytes).
# It never touches inputs/values and opens no historical value file. Dry run is the default; nothing is copied unless APPLY=1.
#   sudo bash owner-stage-run006.sh OUTPUT_FILE            dry run (checks every precondition, copies nothing)
#   sudo APPLY=1 bash owner-stage-run006.sh OUTPUT_FILE    stage, re-verify every file, then run the service-account self-test
# OUTPUT_FILE is created exclusively (noclobber / O_EXCL); an existing file or symlink is never overwritten.
# Exit status: 0 success; 2 usage/refusal; 3 a precondition failed (nothing copied); 4 the report could not be written; otherwise the failing step's status.
set -u
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
OUT=${1:?usage: sudo [APPLY=1] bash owner-stage-run006.sh OUTPUT_FILE}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
R=/srv/iracs-s4
SOURCE=/mnt/c/Workspaces/sharedData/IRACS/runs/IR011-S3-C-CENSUS-RUN-006
PLAN=$HERE/staging-plan-inventory.json
PLAN_SHA=e10ea3b25c358d501826cf13501b6192a3b0b9162f99f6ec7450e6fcd43d4cf7
COMMIT=4cf0847c6cc73cc7684f9a3cfdb5443e35c36640
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
echo "# RUN-006 outcome-free staging, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), APPLY=${APPLY:-0}"
fail() { echo "ABORT: $1 (nothing was copied)"; exit 3; }
echo "== preconditions"
[ "$(sha256sum "$PLAN" | cut -d' ' -f1)" = "$PLAN_SHA" ] || fail "staging-plan-inventory.json is not the reviewed plan $PLAN_SHA"
echo "plan sha256 ok: $PLAN_SHA"
[ "$(git -C $R/code rev-parse HEAD)" = "$COMMIT" ] || fail "the deployed checkout is not at $COMMIT"
echo "deployed checkout at $COMMIT"
[ -d "$SOURCE" ] || fail "RUN-006 source directory is missing"
echo "source present: $SOURCE"
[ "$(stat -c '%U:%G %a' $R/inputs/run006)" = "root:iracs-s4 750" ] || fail "inputs/run006 is not root:iracs-s4 750"
RUN006_LISTING=$(find $R/inputs/run006 -mindepth 1 2>&1); RUN006_RC=$?
if [ "$RUN006_RC" -ne 0 ] || [ -n "$RUN006_LISTING" ]; then
  echo "run006 listing rc=$RUN006_RC entries=$(printf '%s' "$RUN006_LISTING" | grep -c .)"
  if [ "${APPLY:-0}" = 1 ]; then fail "inputs/run006 is not empty (staging never merges into an existing tree)"; fi
fi
VALUES_LISTING=$(find $R/inputs/values -mindepth 1 2>&1); VALUES_RC=$?
echo "values entries: $(printf '%s' "$VALUES_LISTING" | grep -c .)   (must be 0: historical values are not provisioned here)"
if [ "$VALUES_RC" -ne 0 ] || [ -n "$VALUES_LISTING" ]; then fail "inputs/values is not an empty directory"; fi
echo "== stage_inputs.py ($([ "${APPLY:-0}" = 1 ] && echo APPLY || echo DRY RUN))"
if [ "${APPLY:-0}" = 1 ]; then APPLY_FLAG=--apply; else APPLY_FLAG=; fi
python3 "$HERE/stage_inputs.py" --kind run006 --source "$SOURCE" --dest $R/inputs/run006 --plan "$PLAN" $APPLY_FLAG
STAGE_RC=$?
echo "stage_inputs exit: $STAGE_RC"
[ "$STAGE_RC" -eq 0 ] || { echo "RESULT: STAGING STEP FAILED (exit $STAGE_RC)"; exit "$STAGE_RC"; }
if [ "${APPLY:-0}" != 1 ]; then echo "RESULT: dry run passed; nothing copied"; exit 0; fi
echo "== independent re-verification of the staged tree (re-hashes all 151 files)"
python3 "$HERE/stage_inputs.py" --kind run006 --dest $R/inputs/run006 --plan "$PLAN" --verify-only
VERIFY_RC=$?
echo "verify exit: $VERIFY_RC"
[ "$VERIFY_RC" -eq 0 ] || { echo "RESULT: VERIFICATION FAILED (exit $VERIFY_RC)"; exit "$VERIFY_RC"; }
echo "== values still empty after staging: $(find $R/inputs/values -mindepth 1 | wc -l)"
echo "== service-account self-test with the staged run006 (as iracs-s4)"
runuser -u iracs-s4 -- bash $R/code/strategies/iracs/tools/deploy/s4-service-selftest.sh
SELFTEST_RC=$?
echo "self-test exit: $SELFTEST_RC"
if [ "$SELFTEST_RC" -eq 0 ]; then echo "RESULT: run006 staged and verified; self-test passed"; else echo "RESULT: SELF-TEST FAILED (exit $SELFTEST_RC)"; fi
exit "$SELFTEST_RC"
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
