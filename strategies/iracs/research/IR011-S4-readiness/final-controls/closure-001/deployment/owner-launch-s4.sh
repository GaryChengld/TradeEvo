#!/bin/bash
# Owner-side restricted invocation of the S4 service entry (closeout AC-A5). PREPARED AND REHEARSED ON INVENTED DATA ONLY. Dry run is the default.
# It is run only after the owner's SEPARATE written scoring decision exists, is committed and is deployed. Until then `assemble` refuses (no owner
# record) and `launch` has no receipt. Nothing here authorizes scientific scoring.
#   sudo bash owner-launch-s4.sh OUTPUT_FILE COMMAND COMMIT                                dry run: preconditions only
#   sudo APPLY=1 [CONFIRM=S4-RUN-001] bash owner-launch-s4.sh OUTPUT_FILE COMMAND COMMIT   run the entry as the service account
# COMMAND  bindings : the entry prints the independently derived bindings (identities and hashes only) that the owner's record must name, and the
#                     status of each evidence item. Writes nothing, reads no value file. Safe before the owner's record exists.
#          assemble : the service entry derives the trusted expectations, requires the owner record bound to its approval commit, authenticates
#                     the canonical receipt and writes it create-only into the service home. Reads no value file.
#          launch   : the service entry loads that receipt and calls the production launch (the only path that reads values). Needs CONFIRM=S4-RUN-001.
# COMMIT   the commit the deployed checkout must be at (the commit that carries the owner's committed record).
# The entry accepts exactly "<command> S4-RUN-001" and nothing else; it is started with a minimal environment, isolated Python, no terminal and no
# caller-chosen code, roots or receipt. The operations lock is taken by the entry itself.
# Exit: 0 success; 2 refusal before anything ran; 3 the entry refused or a check failed; 4 the report could not be written completely.
# Rehearsal (invented tree, NON-root only): IRACS_REHEARSAL_ROOT and IRACS_REHEARSAL_TOOL (a stub entry). Refused as root.
set -u
set -o pipefail
umask 022
if [ -z "${IRACS_SANITIZED:-}" ]; then
  exec /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/nonexistent LANG=C LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    GIT_TERMINAL_PROMPT=0 GIT_OPTIONAL_LOCKS=0 IRACS_SANITIZED=1 APPLY="${APPLY:-0}" CONFIRM="${CONFIRM:-}" SUDO_UID="${SUDO_UID:-}" \
    ${IRACS_REHEARSAL_ROOT:+"IRACS_REHEARSAL_ROOT=$IRACS_REHEARSAL_ROOT"} ${IRACS_REHEARSAL_TOOL:+"IRACS_REHEARSAL_TOOL=$IRACS_REHEARSAL_TOOL"} \
    /bin/bash "$0" "$@"
fi
if [ "$(id -u)" = 0 ]; then
  [ -z "${IRACS_REHEARSAL_ROOT:-}${IRACS_REHEARSAL_TOOL:-}" ] || { echo "STOP: rehearsal settings are refused as root"; exit 2; }
  R=/srv/iracs-s4; LOCK=/run/lock/iracs-s4-operations.lock; ROOT_USER=root; TMPBASE=/var/tmp; SVC=(runuser -u iracs-s4 --); PURPOSE=PRODUCTION
else
  [ -n "${IRACS_REHEARSAL_ROOT:-}" ] || { echo "STOP: run with sudo"; exit 2; }
  R=$IRACS_REHEARSAL_ROOT/srv; LOCK=$IRACS_REHEARSAL_ROOT/operations.lock; ROOT_USER=$(id -un); TMPBASE=$IRACS_REHEARSAL_ROOT/tmp; SVC=(); PURPOSE=REHEARSAL
fi
OUT=${1:?usage: sudo [APPLY=1] bash owner-launch-s4.sh OUTPUT_FILE assemble|launch COMMIT}
COMMAND=${2:?usage: ... assemble|launch}
COMMIT=${3:?usage: ... COMMIT}
RUN=S4-RUN-001
CODE=$R/code
HOMEDIR=$R/home
ENTRY=$CODE/strategies/iracs/tools/s4_service_entry.py
[ "$PURPOSE" = REHEARSAL ] && [ -n "${IRACS_REHEARSAL_TOOL:-}" ] && ENTRY=$IRACS_REHEARSAL_TOOL
RECEIPT=$HOMEDIR/authorized-receipt-$RUN.json
SVC_ENV=(env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=$HOMEDIR LANG=C LC_ALL=C PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1)
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
echo "# S4 service entry, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), command $COMMAND, APPLY=${APPLY:-0}, mode $PURPOSE"
fail() { echo "RESULT: FAILED: $1"; exit 3; }
mkdir -p "$TMPBASE" || fail "cannot create $TMPBASE"
STAGE=$(mktemp -d "$TMPBASE/iracs-s4-entry.XXXXXX") || fail "cannot create a private staging directory"
trap 'rm -rf "$STAGE"' EXIT
chmod 700 "$STAGE" || fail "cannot close the staging directory"
g() { git -c core.fsmonitor=false -c core.hooksPath=/dev/null "$@"; }
clean_tree() { local o; o=$(g -C "$1" status --porcelain) || return 1; [ -z "$o" ]; }
head_is() { local h; h=$(g -C "$1" rev-parse HEAD) || return 1; [ "$h" = "$2" ]; }
BAD=0
check() { local name=$1; shift; if "$@"; then echo "PASS $name"; else echo "FAIL $name"; BAD=1; fi; }
echo "== preconditions"
case "$COMMAND" in bindings|assemble|launch) ;; *) fail "COMMAND must be bindings, assemble or launch";; esac
printf '%s' "$COMMIT" | grep -qE '^[0-9a-f]{40}$' || fail "COMMIT is not a 40-hex commit id"
check "deployed checkout at $COMMIT" head_is "$CODE" "$COMMIT"
check "deployed checkout clean" clean_tree "$CODE"
check "the service entry is present" test -f "$ENTRY"
[ ! -L "$LOCK" ] || fail "the operations lock is a symbolic link"
if [ ! -e "$LOCK" ]; then ( set -C; : > "$LOCK" ) && chmod 0644 "$LOCK" || fail "cannot create the operations lock (it lives in /run and is recreated after a reboot)"; fi
check "the operations lock is a $ROOT_USER-owned 0644 regular file" test "$(stat -c %U:%a "$LOCK")" = "$ROOT_USER:644"
check "runs and work hold nothing before the run" test "$(find "$R/runs" "$R/work" -mindepth 1 | wc -l)" = 0
case "$COMMAND" in
  assemble) check "no receipt exists yet" test ! -e "$RECEIPT";;
  launch) check "the assembled receipt exists" test -f "$RECEIPT";;
esac
[ "$BAD" = 0 ] || fail "a precondition does not hold; the entry was not started"
if [ "${APPLY:-0}" != 1 ]; then echo "RESULT: dry run passed; the entry was not started"; exit 0; fi
if [ "$COMMAND" = launch ] && [ "${CONFIRM:-}" != "$RUN" ]; then fail "launch needs CONFIRM=$RUN (a second, deliberate confirmation)"; fi

echo "== service entry: $COMMAND $RUN (as the service account, no terminal)"
"${SVC[@]}" bash -c 'cd "$1" && shift && exec "$@"' _ "$HOMEDIR" "${SVC_ENV[@]}" python3 -I -B "$ENTRY" "$COMMAND" "$RUN" </dev/null >"$STAGE/entry.json" 2>"$STAGE/entry.err"
RC=$?
echo "entry exit: $RC"
head -c 20000 "$STAGE/entry.json"; head -c 2000 "$STAGE/entry.err"
[ "$RC" = 0 ] || fail "the service entry exited $RC"
python3 -I -B -c 'import json,sys; r=json.load(open(sys.argv[1],encoding="utf-8")); assert r.get("status")=="OK" and r.get("command")==sys.argv[2] and r.get("run_id")==sys.argv[3]' "$STAGE/entry.json" "$COMMAND" "$RUN" \
  || fail "the entry did not report OK for $COMMAND $RUN"
BAD=0
check "deployed checkout still at $COMMIT" head_is "$CODE" "$COMMIT"
if [ "$COMMAND" = assemble ]; then check "the receipt now exists" test -f "$RECEIPT"; fi
[ "$BAD" = 0 ] || fail "a postcondition failed"
echo "RESULT: $COMMAND completed under the restricted entry"
exit 0
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
