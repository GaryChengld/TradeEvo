#!/bin/bash
# DRAFT, NOT AUTHORIZED, NOT RUN. Owner-side provisioning of the PROTECTED historical outcome values into /srv/iracs-s4/inputs/values (148 files,
# 7,614,421 bytes). It is usable only with an owner-executed authorization record (see value-provisioning-authorization-instructions.md); the tool
# refuses a draft, an unbound, an expired or an altered record. This script never parses, prints or classifies any value file.
#   sudo bash owner-stage-values.sh OUTPUT_FILE RECORD_FILE            dry run: reports the binding and authorization checks, copies nothing
#   sudo APPLY=1 bash owner-stage-values.sh OUTPUT_FILE RECORD_FILE    copy, re-verify, then run the service-account self-test
# OUTPUT_FILE is created exclusively (noclobber / O_EXCL). Exit status: 0 success (dry run: also when the record is not yet authorized, see RESULT);
# 2 usage/refusal; 3 a precondition failed (nothing copied); 4 the report could not be written; otherwise the failing step's status.
set -u
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
OUT=${1:?usage: sudo [APPLY=1] bash owner-stage-values.sh OUTPUT_FILE RECORD_FILE}
RECORD=${2:?usage: sudo [APPLY=1] bash owner-stage-values.sh OUTPUT_FILE RECORD_FILE}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
R=/srv/iracs-s4
SOURCE=/mnt/c/Workspaces/sharedData/IRACS/inputs/IR010-001
PLAN=$HERE/staging-plan-inventory.json
PLAN_SHA=e10ea3b25c358d501826cf13501b6192a3b0b9162f99f6ec7450e6fcd43d4cf7
COMMIT=4cf0847c6cc73cc7684f9a3cfdb5443e35c36640
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
export IRACS_VALUE_PROVISIONING_AUTHORIZATION=$RECORD
{
echo "# historical value provisioning, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), APPLY=${APPLY:-0}"
fail() { echo "ABORT: $1 (nothing was copied)"; exit 3; }
echo "== preconditions"
[ -f "$RECORD" ] || fail "the authorization record $RECORD does not exist"
echo "authorization record: $RECORD sha256 $(sha256sum "$RECORD" | cut -d' ' -f1)"
[ "$(sha256sum "$PLAN" | cut -d' ' -f1)" = "$PLAN_SHA" ] || fail "staging-plan-inventory.json is not the reviewed plan $PLAN_SHA"
echo "plan sha256 ok: $PLAN_SHA"
[ "$(git -C $R/code rev-parse HEAD)" = "$COMMIT" ] || fail "the deployed checkout is not at $COMMIT"
echo "deployed checkout at $COMMIT"
[ -d "$SOURCE" ] || fail "the value source directory is missing"
echo "source directory present: $SOURCE   (no value file is stat-ed or opened by this script)"
[ "$(stat -c '%U:%G %a' $R/inputs/values)" = "root:iracs-s4 750" ] || fail "inputs/values is not root:iracs-s4 750"
VALUES_LISTING=$(find $R/inputs/values -mindepth 1 2>&1); VALUES_RC=$?
echo "values entries before: $(printf '%s' "$VALUES_LISTING" | grep -c .)   (must be 0; staging never merges into an existing tree)"
if [ "$VALUES_RC" -ne 0 ] || [ -n "$VALUES_LISTING" ]; then fail "inputs/values is not an empty directory"; fi
echo "run006 entries: $(find $R/inputs/run006 -mindepth 1 | wc -l) (expected 300: 151 files and 149 subdirectories)"
echo "== stage_inputs.py --kind values ($([ "${APPLY:-0}" = 1 ] && echo APPLY || echo DRY RUN))"
if [ "${APPLY:-0}" = 1 ]; then APPLY_FLAG=--apply; else APPLY_FLAG=; fi
STAGE_OUT=$(python3 -B "$HERE/stage_inputs.py" --kind values --source "$SOURCE" --dest $R/inputs/values --plan "$PLAN" $APPLY_FLAG 2>&1); STAGE_RC=$?
printf '%s\n' "$STAGE_OUT"
echo "stage_inputs exit: $STAGE_RC"
if [ "${APPLY:-0}" != 1 ]; then
  if [ "$STAGE_RC" -ne 0 ]; then echo "RESULT: dry run failed (exit $STAGE_RC); nothing copied"; exit "$STAGE_RC"; fi
  if printf '%s' "$STAGE_OUT" | grep -q '"authorized": true'; then echo "RESULT: dry run passed; the record is bound and AUTHORIZED; nothing copied"
  else echo "RESULT: dry run passed; the record is NOT authorized, so APPLY=1 would be refused; nothing copied"; fi
  exit 0
fi
[ "$STAGE_RC" -eq 0 ] || { echo "RESULT: STAGING FAILED (exit $STAGE_RC); the tool removes anything it created"; exit "$STAGE_RC"; }
echo "== independent re-verification of the staged tree (re-hashes all 148 files; reads them only to compare length and sha256)"
python3 -B "$HERE/stage_inputs.py" --kind values --source "$SOURCE" --dest $R/inputs/values --plan "$PLAN" --verify-only
VERIFY_RC=$?
echo "verify exit: $VERIFY_RC"
[ "$VERIFY_RC" -eq 0 ] || { echo "RESULT: VERIFICATION FAILED (exit $VERIFY_RC)"; exit "$VERIFY_RC"; }
echo "values entries after: $(find $R/inputs/values -type f | wc -l) files, $(find $R/inputs/values -type d | wc -l) directories"
echo "== service-account self-test with the staged values (as iracs-s4)"
runuser -u iracs-s4 -- bash $R/code/strategies/iracs/tools/deploy/s4-service-selftest.sh
SELFTEST_RC=$?
echo "self-test exit: $SELFTEST_RC"
if [ "$SELFTEST_RC" -eq 0 ]; then echo "RESULT: values staged and verified; self-test passed; scoring remains NOT enabled"; else echo "RESULT: SELF-TEST FAILED (exit $SELFTEST_RC)"; fi
exit "$SELFTEST_RC"
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
