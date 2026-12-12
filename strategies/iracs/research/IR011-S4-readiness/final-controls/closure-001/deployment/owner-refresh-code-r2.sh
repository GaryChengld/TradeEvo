#!/bin/bash
# Owner-side refresh of the immutable deployed checkout /srv/iracs-s4/code to one exact reviewed commit (closeout AC-A3). Dry run is the default.
# Supersedes owner-refresh-code.sh (r1), which must not be used.
#   sudo bash owner-refresh-code-r2.sh OUTPUT_FILE COMMIT SOURCE_REPO            dry run: every check, nothing in the deployment changes
#   sudo APPLY=1 bash owner-refresh-code-r2.sh OUTPUT_FILE COMMIT SOURCE_REPO    stage, verify, swap, re-verify, self-test; roll back on any failure
# COMMIT       the exact 40-hex reviewed commit to deploy (the checkout only moves forward).
# SOURCE_REPO  the owner's own local clone that holds COMMIT. It must be an absolute, non-symlink directory owned by root or by the invoking owner
#              and closed to group and other writers. It is only READ, through a fresh root-owned staging repository: the deployed checkout never
#              fetches from it and never records it.
# OUTPUT_FILE  this report, created exclusively (never overwritten). Exit: 0 success; 2 refusal before anything changed; 3 a check or step failed
#              (the report says whether the deployment is UNCHANGED, ROLLED BACK or QUARANTINED; preserve it, do not rerun blindly); 4 the report
#              could not be written completely.
# How it stays safe: it re-executes itself under a minimal environment (no inherited Git, Python, loader or locale variables, no user or system
# Git configuration); it takes the shared operations lock (the same kernel lock the service account's preflight, launch and recovery take) and
# refuses when another operation holds it; every command status is checked (a failing command is a failure, never "empty output, so fine"); every
# deployment invariant is verified BEFORE anything is mutated; the new tree is built and verified beside the live one and only then swapped in
# with two renames; the previous tree is kept; a failed post-check rolls back and re-verifies the old tree, and if even that fails the checkout is
# left absent (the launcher refuses a deployment without its checkout), which is the fail-closed quarantine.
# Rehearsal (invented tree, never a real deployment): as a NON-root user, IRACS_REHEARSAL_ROOT=<empty dir> places everything under it and runs
# the service-account steps as the current user; IRACS_REHEARSAL_TOOL=<script> replaces the service self-test. Both are REFUSED as root.
set -u
set -o pipefail
umask 022
if [ -z "${IRACS_SANITIZED:-}" ]; then
  exec /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/nonexistent LANG=C LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    GIT_TERMINAL_PROMPT=0 GIT_OPTIONAL_LOCKS=0 IRACS_SANITIZED=1 APPLY="${APPLY:-0}" SUDO_UID="${SUDO_UID:-}" \
    ${IRACS_REHEARSAL_ROOT:+"IRACS_REHEARSAL_ROOT=$IRACS_REHEARSAL_ROOT"} ${IRACS_REHEARSAL_TOOL:+"IRACS_REHEARSAL_TOOL=$IRACS_REHEARSAL_TOOL"} \
    /bin/bash "$0" "$@"
fi
if [ "$(id -u)" = 0 ]; then
  [ -z "${IRACS_REHEARSAL_ROOT:-}${IRACS_REHEARSAL_TOOL:-}" ] || { echo "STOP: rehearsal settings are refused as root"; exit 2; }
  R=/srv/iracs-s4; LOCK=/run/lock/iracs-s4-operations.lock; SVC_USER=iracs-s4; ROOT_UG=root:root; OWNER_OK="0 ${SUDO_UID:-0}"; TMPBASE=/var/tmp
  SVC=(runuser -u iracs-s4 --); PURPOSE=PRODUCTION
else
  [ -n "${IRACS_REHEARSAL_ROOT:-}" ] || { echo "STOP: run with sudo"; exit 2; }
  R=$IRACS_REHEARSAL_ROOT/srv; LOCK=$IRACS_REHEARSAL_ROOT/operations.lock; SVC_USER=$(id -un); ROOT_UG="$(id -un):$(id -gn)"; OWNER_OK="$(id -u)"
  TMPBASE=$IRACS_REHEARSAL_ROOT/tmp; SVC=(); PURPOSE=REHEARSAL
fi
OUT=${1:?usage: sudo [APPLY=1] bash owner-refresh-code-r2.sh OUTPUT_FILE COMMIT SOURCE_REPO}
COMMIT=${2:?usage: sudo [APPLY=1] bash owner-refresh-code-r2.sh OUTPUT_FILE COMMIT SOURCE_REPO}
SOURCE=${3:?usage: sudo [APPLY=1] bash owner-refresh-code-r2.sh OUTPUT_FILE COMMIT SOURCE_REPO}
CODE=$R/code
IMPL="strategies/iracs/src strategies/iracs/tools strategies/iracs/tests strategies/iracs/config"
SVC_ENV=(env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=$R/home LANG=C LC_ALL=C)
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
STATE="UNCHANGED"
echo "# deployed checkout refresh r2, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), APPLY=${APPLY:-0}, mode $PURPOSE"
fail() { echo "ABORT: $1"; echo "DEPLOYMENT STATE: $STATE"; exit 3; }
mkdir -p "$TMPBASE" || fail "cannot create $TMPBASE"
STAGE=$(mktemp -d "$TMPBASE/iracs-s4-refresh.XXXXXX") || fail "cannot create a private staging directory"
trap 'rm -rf "$STAGE"' EXIT
chmod 700 "$STAGE" || fail "cannot close the staging directory"

g() { git -c core.fsmonitor=false -c core.hooksPath=/dev/null -c protocol.file.allow=always "$@"; }   # root-side Git: no hooks, no monitor
none_found() { local o; o=$(find "$@" -print -quit) || return 1; [ -z "$o" ]; }
clean_tree() { local o; o=$(g -C "$1" status --porcelain) || return 1; [ -z "$o" ]; }
same_tree() { local a b; a=$(g -C "$1" ls-tree -r HEAD) || return 1; b=$(g -C "$STAGE/src.git" ls-tree -r "$2") || return 1; [ -n "$a" ] && [ "$a" = "$b" ]; }
head_is() { local h; h=$(g -C "$1" rev-parse HEAD) || return 1; [ "$h" = "$2" ]; }
mode_is() { local m; m=$(stat -c %U:%G:%a "$1") || return 1; [ "$m" = "$2" ]; }
svc_head_is() { local h; h=$("${SVC[@]}" "${SVC_ENV[@]}" git -c safe.directory="$1" -C "$1" rev-parse HEAD) || return 1; [ "$h" = "$2" ]; }
svc_clean() { local o; o=$("${SVC[@]}" "${SVC_ENV[@]}" git -c safe.directory="$1" -C "$1" status --porcelain) || return 1; [ -z "$o" ]; }
count_is() { local n; n=$(find "$1" -mindepth "${3:-1}" "${@:4}" | wc -l) || return 1; [ "$n" = "$2" ]; }

BAD=0
check() { local name=$1; shift; if "$@"; then echo "PASS $name"; else echo "FAIL $name"; BAD=1; fi; }
verify_tree() {   # DIR COMMIT LABEL: the registered invariants of an immutable checkout
  local d=$1 c=$2 l=$3
  check "$l: HEAD is $c" head_is "$d" "$c"
  check "$l: working tree clean" clean_tree "$d"
  check "$l: tree equals the staged commit's tree" same_tree "$d" "$c"
  check "$l: every entry root-owned" none_found "$d" -not -user "${ROOT_UG%%:*}"
  check "$l: no group/other-writable entry" none_found "$d" -perm /022 -not -type l
  check "$l: no symlink" none_found "$d" -type l
  check "$l: no hard-linked file" none_found "$d" -type f -links +1
  check "$l: root is $ROOT_UG 0755" mode_is "$d" "$ROOT_UG:755"
  check "$l: the service account reads HEAD" svc_head_is "$d" "$c"
  check "$l: the service account sees a clean tree" svc_clean "$d"
}

echo "== preconditions (nothing is changed before all of them hold)"
printf '%s' "$COMMIT" | grep -qE '^[0-9a-f]{40}$' || fail "COMMIT is not a 40-hex commit id"
case "$SOURCE" in /*) ;; *) fail "SOURCE_REPO is not an absolute path";; esac
[ ! -L "$SOURCE" ] && [ -d "$SOURCE/.git" ] || fail "SOURCE_REPO is not a real git clone: $SOURCE"
SRC_OWNER=$(stat -c %u "$SOURCE") && SRC_MODE=$(stat -c %a "$SOURCE") || fail "cannot stat SOURCE_REPO"
case " $OWNER_OK " in *" $SRC_OWNER "*) ;; *) fail "SOURCE_REPO is not owned by root or the invoking owner (owner uid $SRC_OWNER)";; esac
[ $(( 0$SRC_MODE & 022 )) -eq 0 ] || fail "SOURCE_REPO is writable by group or others (mode $SRC_MODE)"
for tool in git flock find stat sha256sum; do command -v "$tool" >/dev/null || fail "$tool is not available"; done
[ ! -L "$LOCK" ] || fail "the operations lock is a symbolic link"
if [ ! -e "$LOCK" ]; then ( set -C; : > "$LOCK" ) && chmod 0644 "$LOCK" || fail "cannot create the operations lock"; fi
[ -f "$LOCK" ] && [ "$(stat -c %U:%a "$LOCK")" = "${ROOT_UG%%:*}:644" ] || fail "the operations lock is not a ${ROOT_UG%%:*}-owned 0644 regular file"
exec 9<"$LOCK" || fail "cannot open the operations lock"
flock -n 9 || fail "another operation (preflight, launch, recovery or refresh) holds the operations lock"
echo "operations lock held (exclusive, non-blocking)"
[ -d "$CODE/.git" ] || fail "the deployed checkout is missing"
CURRENT=$(g -C "$CODE" rev-parse HEAD) || fail "the deployed checkout is unreadable"
echo "deployed checkout now at $CURRENT; target $COMMIT"
[ "$CURRENT" != "$COMMIT" ] || fail "the deployed checkout is already at $COMMIT"
g init --quiet --bare "$STAGE/src.git" || fail "cannot create the staging repository"
g -C "$STAGE/src.git" fetch --quiet --no-tags "$SOURCE" "$COMMIT" || fail "COMMIT could not be fetched from SOURCE_REPO"
FETCHED=$(g -C "$STAGE/src.git" rev-parse --verify "$COMMIT^{commit}") || fail "COMMIT is not a commit in SOURCE_REPO"
[ "$FETCHED" = "$COMMIT" ] || fail "the fetched commit is not the requested commit"
g -C "$STAGE/src.git" update-ref refs/heads/target "$COMMIT" || fail "cannot name the staged commit"
g -C "$STAGE/src.git" cat-file -e "$CURRENT^{commit}" || fail "the current commit is not in the target's history"
g -C "$STAGE/src.git" merge-base --is-ancestor "$CURRENT" "$COMMIT" || fail "the current commit is not an ancestor of the target (the checkout only moves forward)"
echo "== deployment invariants BEFORE mutation"
BAD=0
verify_tree "$CODE" "$CURRENT" "current"
check "work area empty" count_is "$R/work" 0 1
check "no run reserved or present" count_is "$R/runs" 0 1
check "deployment root holds only its layout" test "$(ls -A "$R" | LC_ALL=C sort | tr '\n' ' ')" = "code home inputs runs work "
if [ "$PURPOSE" = PRODUCTION ]; then check "no process of the service account is running" test -z "$(pgrep -u "$SVC_USER" 2>/dev/null || true)"; fi
check "no earlier previous-code directory for $CURRENT" test ! -e "$R.previous-${CURRENT:0:12}"
check "no leftover staged tree" test ! -e "$R/.code-new"
[ "$BAD" = 0 ] || fail "a deployment invariant does not hold; nothing was changed"
echo "== what changes (names only)"
echo "files changed between the two commits: $(g -C "$STAGE/src.git" diff --name-only "$CURRENT" "$COMMIT" | wc -l)"
IMPL_CHANGED=$(g -C "$STAGE/src.git" diff --name-only "$CURRENT" "$COMMIT" -- $IMPL | wc -l) || fail "cannot compare the commits"
if [ "$IMPL_CHANGED" = 0 ]; then echo "IMPLEMENTATION PATHS CHANGED: no (documents only; execution package identity unchanged)"
else echo "IMPLEMENTATION PATHS CHANGED: yes, $IMPL_CHANGED file(s) (the package identity changes: every preflight, matrix and receipt bound to the old one must be redone)"; g -C "$STAGE/src.git" diff --name-only "$CURRENT" "$COMMIT" -- $IMPL; fi
if [ "${APPLY:-0}" != 1 ]; then echo "RESULT: dry run passed; nothing changed"; echo "DEPLOYMENT STATE: UNCHANGED"; exit 0; fi

echo "== stage the new tree beside the live one (the live checkout is untouched)"
NEW=$R/.code-new
PREV=$R.previous-${CURRENT:0:12}
STATE="UNCHANGED (a partial .code-new may remain: remove it before any operation; the launcher refuses a deployment root with extra entries)"
g clone --quiet --no-local --no-hardlinks --no-checkout "$STAGE/src.git" "$NEW" || fail "cannot clone the staged commit"
g -C "$NEW" -c advice.detachedHead=false checkout --quiet --detach "$COMMIT" || fail "cannot check out the commit"
g -C "$NEW" remote remove origin || fail "cannot drop the staging remote"
chown -R "$ROOT_UG" "$NEW" || fail "cannot give the new tree to $ROOT_UG"
chmod -R go-w "$NEW" || fail "cannot close the new tree to writers"
chmod 0755 "$NEW" || fail "cannot set the new tree mode"
echo "== verify the staged tree BEFORE the swap"
BAD=0
verify_tree "$NEW" "$COMMIT" "staged"
[ "$BAD" = 0 ] || { rm -rf "$NEW" && STATE="UNCHANGED (the staged tree was removed)"; fail "the staged tree does not satisfy the invariants; the live checkout was not touched"; }

echo "== swap (two renames under the lock)"
mv -T "$CODE" "$PREV" || fail "cannot move the live checkout aside; nothing moved"
STATE="NO CHECKOUT IN PLACE (the live tree is at $PREV); the launcher refuses until it is restored"
if ! mv -T "$NEW" "$CODE"; then
  if mv -T "$PREV" "$CODE"; then STATE="ROLLED BACK to $CURRENT (the new tree remains at $NEW)"; else STATE="QUARANTINED: no checkout at $CODE; previous tree at $PREV, new tree at $NEW"; fi
  fail "the swap failed"
fi
STATE="SWAPPED to $COMMIT (verifying; previous tree at $PREV)"
echo "== re-verify the live checkout"
BAD=0
verify_tree "$CODE" "$COMMIT" "live"
check "deployment root holds only its layout" test "$(ls -A "$R" | LC_ALL=C sort | tr '\n' ' ')" = "code home inputs runs work "
echo "== service-account self-test"
if [ -n "${IRACS_REHEARSAL_TOOL:-}" ] && [ "$PURPOSE" = REHEARSAL ]; then SELFTEST=("${SVC[@]}" "${SVC_ENV[@]}" bash "$IRACS_REHEARSAL_TOOL")
else SELFTEST=("${SVC[@]}" "${SVC_ENV[@]}" bash "$CODE/strategies/iracs/tools/deploy/s4-service-selftest.sh"); fi
"${SELFTEST[@]}"; SELFTEST_RC=$?
echo "self-test exit: $SELFTEST_RC"
[ "$SELFTEST_RC" -eq 0 ] || BAD=1
check "work area still empty" count_is "$R/work" 0 1
check "no run created" count_is "$R/runs" 0 1
if [ "$BAD" != 0 ]; then
  echo "== a post-check failed: rolling back to $CURRENT"
  BAD_DIR=$R.failed-refresh-${COMMIT:0:12}
  if mv -T "$CODE" "$BAD_DIR" && mv -T "$PREV" "$CODE"; then
    BAD=0
    verify_tree "$CODE" "$CURRENT" "restored"
    if [ "$BAD" = 0 ]; then STATE="ROLLED BACK to $CURRENT and verified (the failed tree is preserved at $BAD_DIR)"
    else STATE="QUARANTINED: the restored tree failed its checks; do not run anything; owner action required (failed tree at $BAD_DIR)"; fi
  else STATE="QUARANTINED: rollback failed; the checkout may be absent or inconsistent; failed tree at $BAD_DIR or $CODE, previous tree at $PREV"; fi
  echo "RESULT: REFRESH FAILED"
  fail "the refreshed checkout failed its post-checks"
fi
STATE="REFRESHED to $COMMIT and verified (previous tree kept at $PREV)"
echo "inputs: values $(find "$R/inputs/values" -type f | wc -l) files, run006 $(find "$R/inputs/run006" -type f | wc -l) files; runs $(find "$R/runs" -mindepth 1 | wc -l), work $(find "$R/work" -mindepth 1 | wc -l) entries"
echo "RESULT: deployed checkout refreshed to $COMMIT and verified; self-test passed"
echo "DEPLOYMENT STATE: $STATE"
exit 0
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
