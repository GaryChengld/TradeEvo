#!/bin/bash
# Owner-side, READ-ONLY closure checks for the sealed S4-RUN-001 (the two remaining basic execution checks).
#   sudo bash owner-s4-closure-checks.sh OUTPUT_FILE
# 1. Published-run authentication AS THE SERVICE ACCOUNT: the launcher's own verify_published_run (PRODUCTION, expectations derived independently of the
#    run, the owner-recorded seal digest, reverify OFF). It does not re-run the verifier, scoring, bootstrap or census, and opens no value file.
#    (The earlier release script ran this as root, which the launcher refuses by design.)
# 2. Work directory emptiness: the work area and its siblings are listed by name and counted; no content is read.
# Nothing under /srv is written. The operations lock is held (shared, non-blocking) while the check runs.
set -u
set -o pipefail
umask 022
if [ -z "${IRACS_SANITIZED:-}" ]; then
  exec /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/nonexistent LANG=C LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    GIT_TERMINAL_PROMPT=0 GIT_OPTIONAL_LOCKS=0 IRACS_SANITIZED=1 /bin/bash "$0" "$@"
fi
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
OUT=${1:?usage: sudo bash owner-s4-closure-checks.sh OUTPUT_FILE}
RUN=S4-RUN-001
SEAL=0f7c2010062b54f6ea94ecc9b4f67c7f36697c447c1ce0b03faaaa23068b4cb3
R=/srv/iracs-s4; CODE=$R/code; HOMEDIR=$R/home; LOCK=/run/lock/iracs-s4-operations.lock
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable)"; exit 2; }
set +C
{
echo "# S4 closure checks, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), run $RUN"
echo "deployed checkout: $(git -c core.fsmonitor=false -C $CODE rev-parse HEAD) (status entries: $(git -c core.fsmonitor=false -C $CODE status --porcelain | wc -l))"
RC1=9; RC2=9
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || { echo "STOP: operations lock missing or not a regular file"; exit 3; }
exec 8<"$LOCK"
flock -s -n 8 || { echo "STOP: the operations lock is held by another process; nothing was checked"; exit 3; }

echo "== 1. published-run authentication as the service account (verify_published_run, PRODUCTION, expected seal $SEAL, reverify off)"
PY='
import json, sys
sys.path.insert(0, "/srv/iracs-s4/code/strategies/iracs/src/python")
try:
    from iracs import s4_launcher as L
    got = L.verify_published_run("PRODUCTION", L.production_roots(), "S4-RUN-001", expected_seal_sha256=sys.argv[1], reverify=False)
    print(json.dumps({"verify_published_run": "PASS", "seal_identity_sha256": got["seal_identity_sha256"], "verification_status": got.get("verification_status"),
                      "run_id": got.get("run_id"), "mode": got.get("mode"), "confinement": got.get("confinement")}, sort_keys=True))
except BaseException as exc:
    print("verify_published_run: FAIL", type(exc).__name__, str(exc)[:400])
    raise SystemExit(3)
'
runuser -u iracs-s4 -- bash -c 'cd "$1" && shift && exec "$@"' _ "$HOMEDIR" env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=$HOMEDIR LANG=C LC_ALL=C \
  PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 python3 -I -B -c "$PY" "$SEAL" </dev/null 2>&1 | head -c 4000
RC1=${PIPESTATUS[0]}
echo "service-account verification exit: $RC1"

echo "== 2. work directory and run area (names and counts only; no content is read)"
# entries DIR: prints the number of entries under DIR. Prints "UNCHECKED" (and returns 1) when DIR is missing, is a symlink, is not a directory,
# or cannot be listed, so a failed check can never read as "empty".
entries() {
  local d=$1 out
  { [ -d "$d" ] && [ ! -L "$d" ]; } || { echo UNCHECKED; return 1; }
  out=$(find "$d" -mindepth 1 -print 2>&1 >/dev/null) ; [ -z "$out" ] || { echo UNCHECKED; return 1; }
  find "$d" -mindepth 1 -print0 | tr -cd '\0' | wc -c
}
WORKN=$(entries $R/work); WORKRC=$?
echo "work entries (expected 0): $WORKN"
ls -la $R/work | cut -c1-120
echo "-- runs/ (names only)"
ls -la $R/runs | cut -c1-120
LEFT=$(find $R/runs -maxdepth 1 \( -name '*.FAILED' -o -name '.diagnostics-*' -o -name '.post-seal-note-*' \) | wc -l)
echo "-- failed or diagnostic leftovers in runs/ (expected none): $LEFT"
echo "-- private staging leftovers in /var/tmp (expected none): $(find /var/tmp -maxdepth 1 -name 'iracs-s4-*' 2>/dev/null | wc -l)"
VALN=$(find $R/inputs/values -type f 2>/dev/null | wc -l); RUNN=$(find $R/inputs/run006 -type f 2>/dev/null | wc -l)
echo "-- input roots (informational; registered production roots; file counts, expected values 148, run006 151): values $VALN files, run006 $RUNN files"
{ [ "$WORKRC" = 0 ] && [ "$WORKN" = 0 ]; } && RC2=0 || RC2=1
echo "work-directory check exit: $RC2 (0 only when the directory was listed successfully and has no entries)"

flock -u 8
if [ "$RC1" = 0 ] && [ "$RC2" = 0 ]; then echo "RESULT: both closure checks PASSED"; exit 0; fi
echo "RESULT: NOT all closure checks passed (authentication exit $RC1, work directory exit $RC2). Preserve this report; nothing was changed."
exit 3
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely"; exit 4; }
exit "${RCS[0]}"
