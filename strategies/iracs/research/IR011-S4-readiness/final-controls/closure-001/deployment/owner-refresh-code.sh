#!/bin/bash
# Owner-side refresh of the immutable deployed checkout /srv/iracs-s4/code to a published descendant commit. Dry run is the default.
#   sudo bash owner-refresh-code.sh OUTPUT_FILE COMMIT SOURCE_REPO            dry run: checks and reports, changes nothing
#   sudo APPLY=1 bash owner-refresh-code.sh OUTPUT_FILE COMMIT SOURCE_REPO    fast-forward the checkout to COMMIT, re-check it, run the self-test
# COMMIT is the 40-hex commit to deploy; SOURCE_REPO is a local clone that holds it (read, never modified). The checkout only moves forward
# (the current commit must be an ancestor of COMMIT). It never touches inputs/, runs/, work/ or home/, and refuses to run while a run is
# reserved or the work area is not empty. It reports whether the implementation paths (src, tools, tests, config) change: if they do, the package
# identity changes and every preflight, matrix and receipt bound to the old one must be redone.
# OUTPUT_FILE is created exclusively (noclobber / O_EXCL). Exit status: 0 success; 2 usage/refusal; 3 a check failed (APPLY: the checkout may have
# been touched: preserve the report, do not rerun); 4 the report could not be written; otherwise the failing step's status.
set -u
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
OUT=${1:?usage: sudo [APPLY=1] bash owner-refresh-code.sh OUTPUT_FILE COMMIT SOURCE_REPO}
COMMIT=${2:?usage: sudo [APPLY=1] bash owner-refresh-code.sh OUTPUT_FILE COMMIT SOURCE_REPO}
SOURCE=${3:?usage: sudo [APPLY=1] bash owner-refresh-code.sh OUTPUT_FILE COMMIT SOURCE_REPO}
R=/srv/iracs-s4
CODE=$R/code
IMPL="strategies/iracs/src strategies/iracs/tools strategies/iracs/tests strategies/iracs/config"
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
echo "# deployed checkout refresh, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), APPLY=${APPLY:-0}"
fail() { echo "ABORT: $1"; exit 3; }
echo "== preconditions"
printf '%s' "$COMMIT" | grep -qE '^[0-9a-f]{40}$' || fail "COMMIT is not a 40-hex commit id"
[ -d "$SOURCE/.git" ] || fail "SOURCE_REPO is not a git clone: $SOURCE"
git -C "$SOURCE" cat-file -e "$COMMIT^{commit}" || fail "commit $COMMIT is not in $SOURCE"
CURRENT=$(git -C $CODE rev-parse HEAD) || fail "the deployed checkout is unreadable"
echo "deployed checkout now at $CURRENT; target $COMMIT"
git -C "$SOURCE" cat-file -e "$CURRENT^{commit}" || fail "the current commit is not in $SOURCE"
git -C "$SOURCE" merge-base --is-ancestor "$CURRENT" "$COMMIT" || fail "the current commit is not an ancestor of the target (the checkout only moves forward)"
[ "$CURRENT" != "$COMMIT" ] || fail "the deployed checkout is already at $COMMIT"
[ -z "$(git -C $CODE status --porcelain)" ] || fail "the deployed checkout is not clean"
[ "$(find $R/work -mindepth 1 | wc -l)" = 0 ] || fail "the work area is not empty (an interrupted run needs recovery first)"
[ "$(find $R/runs -maxdepth 1 -name '.reserved-*' | wc -l)" = 0 ] || fail "a run is reserved: refresh never happens during or between unfinished runs"
echo "work area empty; no reserved run"
echo "== what changes (paths relative to the repository root; names only)"
echo "files changed between the two commits: $(git -C "$SOURCE" diff --name-only "$CURRENT" "$COMMIT" | wc -l)"
IMPL_CHANGED=$(git -C "$SOURCE" diff --name-only "$CURRENT" "$COMMIT" -- $IMPL | wc -l)
if [ "$IMPL_CHANGED" = 0 ]; then echo "IMPLEMENTATION PATHS CHANGED: no (documents only; execution package identity unchanged)"
else echo "IMPLEMENTATION PATHS CHANGED: yes, $IMPL_CHANGED file(s) (execution package identity changes: any preflight, matrix or receipt bound to the old one must be redone)"; git -C "$SOURCE" diff --name-only "$CURRENT" "$COMMIT" -- $IMPL; fi
if [ "${APPLY:-0}" != 1 ]; then echo "RESULT: dry run passed; nothing changed"; exit 0; fi
echo "== refresh (fast-forward in place; as root)"
git -C $CODE fetch --quiet --no-tags "$SOURCE" "$COMMIT" || { echo "RESULT: FETCH FAILED"; exit 3; }
git -C $CODE -c advice.detachedHead=false checkout --quiet --detach "$COMMIT" || { echo "RESULT: CHECKOUT FAILED; the checkout may be inconsistent: preserve this report, do not rerun"; exit 3; }
chown -R root:root $CODE
chmod -R go-w $CODE
echo "== re-check against the registered conditions"
BAD=0
check() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; BAD=1; fi; }
check "HEAD is the target" '[ "$(git -C $CODE rev-parse HEAD)" = "$COMMIT" ]'
check "working tree clean" '[ -z "$(git -C $CODE status --porcelain)" ]'
check "tree equals the source commit's tree" '[ "$(git -C $CODE ls-tree -r HEAD | sha256sum)" = "$(git -C "$SOURCE" ls-tree -r "$COMMIT" | sha256sum)" ]'
check "every entry root-owned" '[ -z "$(find $CODE -not -user root -print -quit)" ]'
check "no group/other-writable entry" '[ -z "$(find $CODE -perm /022 -not -type l -print -quit)" ]'
check "no symlink" '[ -z "$(find $CODE -type l -print -quit)" ]'
check "no hard-linked file" '[ -z "$(find $CODE -type f -links +1 -print -quit)" ]'
check "code root is root:root 0755" '[ "$(stat -c %U:%G:%a $CODE)" = "root:root:755" ]'
check "service account can read HEAD" '[ "$(runuser -u iracs-s4 -- git -C $CODE rev-parse HEAD)" = "$COMMIT" ]'
check "service account sees a clean tree" '[ -z "$(runuser -u iracs-s4 -- git -C $CODE status --porcelain)" ]'
[ "$BAD" = 0 ] || { echo "RESULT: RE-CHECK FAILED; preserve this report, do not rerun"; exit 3; }
echo "== service-account self-test (as iracs-s4)"
runuser -u iracs-s4 -- bash $CODE/strategies/iracs/tools/deploy/s4-service-selftest.sh
SELFTEST_RC=$?
echo "self-test exit: $SELFTEST_RC"
echo "inputs: values $(find $R/inputs/values -type f | wc -l) files, run006 $(find $R/inputs/run006 -type f | wc -l) files; runs $(find $R/runs -mindepth 1 | wc -l), work $(find $R/work -mindepth 1 | wc -l) entries"
if [ "$SELFTEST_RC" -eq 0 ]; then echo "RESULT: deployed checkout refreshed to $COMMIT and verified; self-test passed"; else echo "RESULT: SELF-TEST FAILED (exit $SELFTEST_RC)"; fi
exit "$SELFTEST_RC"
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
