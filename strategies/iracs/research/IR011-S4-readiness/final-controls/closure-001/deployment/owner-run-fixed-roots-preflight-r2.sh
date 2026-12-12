#!/bin/bash
# Owner-side FIXED_ROOTS preflight (outcome-free) and its publication (closeout AC-A4). Dry run is the default.
# Supersedes owner-run-fixed-roots-preflight.sh (r1), which must not be used.
#   sudo bash owner-run-fixed-roots-preflight-r2.sh OUTPUT_FILE OPERATOR COMMIT DEST_FILE            dry run: every precondition, runs nothing as the service account
#   sudo APPLY=1 bash owner-run-fixed-roots-preflight-r2.sh OUTPUT_FILE OPERATOR COMMIT DEST_FILE    run the preflight, transfer and validate the report, publish it
# OUTPUT_FILE  this script's report (created exclusively). OPERATOR the interactive account whose denial is recorded (an existing account other
# than root and iracs-s4). COMMIT the commit the deployed checkout must be at. DEST_FILE the registered repository path of the preflight, created
# exclusively and only after every check passed.
# How the report travels: the service account writes it into its own home (create-only). Root NEVER opens that service-writable path. A second
# service-account command opens it without following links, checks it is a private regular file the service account owns, checks its SHA-256
# against the digest the preflight printed, and streams the bytes to this script's standard output (a root-owned temporary file). Root then
# re-checks the digest, validates the document strictly as admission evidence (schema, PASS, FIXED_ROOTS, zero value reads and opens, the
# registered run, no bootstrap or census rerun, the operator denial, the bound commit), verifies the postconditions, and only then publishes the
# verified bytes to DEST_FILE exclusively. The preflight tool itself already refused to publish a report that its own admission predicate rejects.
# Any failure stops the script with a non-zero status and a RESULT line that says what failed; a failed or refused report is kept (never treated
# as admission evidence, never published to DEST_FILE). Success is printed only after every command and postcondition succeeded.
# Exit: 0 success; 2 refusal before anything ran; 3 a step or check failed; 4 the report could not be written completely.
# Rehearsal (invented tree, as a NON-root user only): IRACS_REHEARSAL_ROOT=<dir> and IRACS_REHEARSAL_TOOL=<stub tool>. Refused as root.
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
  R=/srv/iracs-s4; LOCK=/run/lock/iracs-s4-operations.lock; SVC_USER=iracs-s4; ROOT_USER=root; TMPBASE=/var/tmp; SVC=(runuser -u iracs-s4 --); PURPOSE=PRODUCTION
else
  [ -n "${IRACS_REHEARSAL_ROOT:-}" ] || { echo "STOP: run with sudo"; exit 2; }
  R=$IRACS_REHEARSAL_ROOT/srv; LOCK=$IRACS_REHEARSAL_ROOT/operations.lock; SVC_USER=$(id -un); ROOT_USER=$(id -un); TMPBASE=$IRACS_REHEARSAL_ROOT/tmp
  SVC=(); PURPOSE=REHEARSAL
fi
OUT=${1:?usage: sudo [APPLY=1] bash owner-run-fixed-roots-preflight-r2.sh OUTPUT_FILE OPERATOR COMMIT DEST_FILE}
OPERATOR=${2:?usage: ... OPERATOR}
COMMIT=${3:?usage: ... COMMIT}
DEST=${4:?usage: ... DEST_FILE}
CODE=$R/code
HOMEDIR=$R/home
PRE=$HOMEDIR/fixed-roots-preflight.json
TOOL=$CODE/strategies/iracs/tools/s4_final_controls.py
[ "$PURPOSE" = REHEARSAL ] && [ -n "${IRACS_REHEARSAL_TOOL:-}" ] && TOOL=$IRACS_REHEARSAL_TOOL
SVC_ENV=(env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=$HOMEDIR LANG=C LC_ALL=C PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1)
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
echo "# FIXED_ROOTS preflight r2, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), APPLY=${APPLY:-0}, operator $OPERATOR, mode $PURPOSE"
fail() { echo "RESULT: FAILED: $1"; exit 3; }
mkdir -p "$TMPBASE" || fail "cannot create $TMPBASE"
STAGE=$(mktemp -d "$TMPBASE/iracs-s4-preflight.XXXXXX") || fail "cannot create a private staging directory"
trap 'rm -rf "$STAGE"' EXIT
chmod 700 "$STAGE" || fail "cannot close the staging directory"
g() { git -c core.fsmonitor=false -c core.hooksPath=/dev/null "$@"; }
count_of() { find "$@" | wc -l; }
none_found() { local o; o=$(find "$@" -print -quit) || return 1; [ -z "$o" ]; }
clean_tree() { local o; o=$(g -C "$1" status --porcelain) || return 1; [ -z "$o" ]; }
head_is() { local h; h=$(g -C "$1" rev-parse HEAD) || return 1; [ "$h" = "$2" ]; }
BAD=0
check() { local name=$1; shift; if "$@"; then echo "PASS $name"; else echo "FAIL $name"; BAD=1; fi; }
inputs_ok() { [ "$(count_of "$R/inputs/run006" -type f)" = 151 ] && [ "$(count_of "$R/inputs/values" -type f)" = 148 ]; }
areas_empty() { [ "$(count_of "$R/work" -mindepth 1)" = 0 ] && [ "$(count_of "$R/runs" -mindepth 1)" = 0 ]; }

echo "== preconditions"
printf '%s' "$COMMIT" | grep -qE '^[0-9a-f]{40}$' || fail "COMMIT is not a 40-hex commit id"
[ "$OPERATOR" != root ] && [ "$OPERATOR" != "$SVC_USER" ] && id "$OPERATOR" >/dev/null 2>&1 || fail "OPERATOR must be an existing account other than root and $SVC_USER"
case "$DEST" in /*) ;; *) fail "DEST_FILE is not an absolute path";; esac
DDIR=$(dirname "$DEST")
[ -d "$DDIR" ] && [ ! -L "$DDIR" ] && [ "$(realpath -e "$DDIR")" = "$DDIR" ] || fail "the destination folder does not exist or is reached through a link"
[ ! -e "$DEST" ] && [ ! -L "$DEST" ] || fail "$DEST already exists (evidence is never overwritten)"
[ ! -e "$PRE" ] && [ ! -L "$PRE" ] || fail "$PRE already exists (the service report is create-only; preserve it and decide deliberately)"
[ ! -L "$LOCK" ] || fail "the operations lock is a symbolic link"
if [ ! -e "$LOCK" ]; then ( set -C; : > "$LOCK" ) && chmod 0644 "$LOCK" || fail "cannot create the operations lock (it lives in /run and is recreated after a reboot)"; fi
[ -f "$LOCK" ] && [ "$(stat -c %U:%a "$LOCK")" = "$ROOT_USER:644" ] || fail "the operations lock is not a $ROOT_USER-owned 0644 regular file"
for tool in git find stat sha256sum python3; do command -v "$tool" >/dev/null || fail "$tool is not available"; done
BAD=0
check "deployed checkout at $COMMIT" head_is "$CODE" "$COMMIT"
check "deployed checkout clean" clean_tree "$CODE"
check "the preflight tool is present" test -f "$TOOL"
check "the deployed tool writes to the service home and validates before publishing" grep -q "admission_verdict" "$TOOL"
check "inputs hold 151 run006 files and 148 values files" inputs_ok
check "runs and work are empty (no run may exist or be reserved)" areas_empty
check "no stray link in the deployment layout" none_found "$R" -maxdepth 2 -type l
[ "$BAD" = 0 ] || fail "a precondition does not hold; nothing ran as the service account"
if [ "${APPLY:-0}" != 1 ]; then echo "RESULT: dry run passed; nothing was run as the service account"; exit 0; fi

echo "== preflight as $SVC_USER (the tool takes the shared operations lock itself and refuses when it is busy)"
mkdir -p "$STAGE" || fail "no staging directory"
"${SVC[@]}" bash -c 'cd "$1" && shift && exec "$@"' _ "$HOMEDIR" "${SVC_ENV[@]}" IRACS_LOCKED_TEST_DIR="$HOMEDIR/preflight-probes" IRACS_OPERATOR="$OPERATOR" \
    python3 -I -B "$TOOL" "$R/inputs/run006" "$R/inputs/values" "$R/runs" "$R/work" preflight </dev/null >"$STAGE/preflight-run.json" 2>"$STAGE/preflight-run.err"
RC=$?
echo "preflight exit: $RC"
if [ "$RC" != 0 ]; then
  echo "-- tool output (outcome-free):"; head -c 4000 "$STAGE/preflight-run.json"; head -c 4000 "$STAGE/preflight-run.err"; echo
  echo "service home entries: $(find "$HOMEDIR" -maxdepth 1 -name 'fixed-roots-preflight*' -printf '%f ' 2>/dev/null)"
  fail "the preflight failed (exit $RC); nothing was published; any NOT-ADMISSION report stays in the service home and is not admission evidence"
fi
SHA=$(python3 -I -B -c 'import json,sys,re; r=json.load(open(sys.argv[1],encoding="utf-8")); s=r["preflight_sha256"]; assert r["admission"]=="FIXED_ROOTS" and re.fullmatch("[0-9a-f]{64}",s); print(s)' "$STAGE/preflight-run.json") \
  || fail "the preflight printed no FIXED_ROOTS admission digest"
echo "preflight digest $SHA"

echo "== transfer (service authority, no-follow, owner and digest checked; root never opens the service path)"
"${SVC[@]}" bash -c 'cd "$1" && shift && exec "$@"' _ "$HOMEDIR" "${SVC_ENV[@]}" python3 -I -B "$TOOL" "$R/inputs/run006" "$R/inputs/values" "$R/runs" "$R/work" emit-preflight "$SHA" \
    </dev/null >"$STAGE/report.json" 2>"$STAGE/emit.err" || { head -c 2000 "$STAGE/emit.err"; fail "the service account could not hand over the report"; }
[ "$(sha256sum "$STAGE/report.json" | cut -d' ' -f1)" = "$SHA" ] || fail "the transferred bytes do not have the digest the preflight printed"
echo "transferred $(stat -c %s "$STAGE/report.json") bytes, sha256 $SHA"

echo "== strict validation of the completed report as admission evidence"
python3 -I -B - "$STAGE/report.json" "$COMMIT" <<'PY' || fail "the report is not valid admission evidence (see above)"
import json, re, sys
def refuse(value): raise ValueError(f"non-finite or non-exact number {value!r}")
raw = open(sys.argv[1], "rb").read()
r = json.loads(raw.decode("utf-8"), parse_constant=refuse)
commit = sys.argv[2]
def need(cond, why):
    if not cond:
        print("REFUSED:", why); sys.exit(1)
b = r.get("boundary") or {}
need(r.get("schema") == "IRACS-IR011-S4-LOCKED-PREFLIGHT-1" and r.get("status") == "PASS" and r.get("mode") == "PRODUCTION", "schema, status or mode")
need(r.get("admission") == "FIXED_ROOTS", "admission is not FIXED_ROOTS")
need(type(r.get("value_files_read")) is int and r["value_files_read"] == 0 and type(b.get("value_files_opened")) is int and b["value_files_opened"] == 0, "a value file was read or opened")
need(b.get("scoring_started") is False and b.get("outcomes_classified") is False and b.get("bootstrap_run") is False and b.get("census_rerun") is False, "activity inside the dry boundary")
need(r.get("run_id_checked") == "S4-RUN-001", "not the registered run")
need((r.get("bindings") or {}).get("implementation_commit") == commit, "bound to another commit")
d = (r.get("checks") or {}).get("deployment") or {}
den = d.get("denial") or {}
need(d.get("passed") is True and d.get("operator_denied") is True and den.get("all_denied") is True, "no recorded operator denial")
need(sorted(str(x.get("root")) for x in den.get("paths", [])) == ["run006", "runs", "values", "work"], "denial does not cover every protected root")
need(all((r.get("checks") or {}).get(k, {}).get("passed") is True for k in ("trusted_expectations","decision_inputs","value_manifest","guard_projection","g1_lineage","confinement_probes","environment","package","deployment")), "a check did not pass")
print("report is valid admission evidence: PASS, FIXED_ROOTS, 0 values read or opened, run S4-RUN-001, operator denied for 4 roots, commit", commit[:12])
PY

echo "== postconditions (before anything is published)"
BAD=0
if [ -d "$HOMEDIR/preflight-probes" ] && [ ! -L "$HOMEDIR/preflight-probes" ]; then
  "${SVC[@]}" "${SVC_ENV[@]}" rm -rf "$HOMEDIR/preflight-probes" || echo "could not remove the probe scratch"
fi
check "probe scratch removed" test ! -e "$HOMEDIR/preflight-probes"
check "runs and work are still empty" areas_empty
check "sealed inputs unchanged in count" inputs_ok
check "deployed checkout still at $COMMIT" head_is "$CODE" "$COMMIT"
check "deployed checkout still clean" clean_tree "$CODE"
[ "$BAD" = 0 ] || fail "a postcondition failed; the report was NOT published (the service report stays in the service home)"

echo "== publish (create-only, verified bytes only)"
( set -C; cat "$STAGE/report.json" > "$DEST" ) || fail "could not create $DEST exclusively"
sync "$DEST" || fail "could not flush $DEST"
if [ "$(sha256sum "$DEST" | cut -d' ' -f1)" != "$SHA" ]; then
  mv -n "$DEST" "$DEST.FAILED-COPY-${SHA:0:8}" && echo "the failed copy is preserved at $DEST.FAILED-COPY-${SHA:0:8}; it is not admission evidence"
  fail "the published copy differs from the verified report"
fi
echo "published $DEST (sha256 $SHA)"
echo "RESULT: FIXED_ROOTS preflight produced, validated and published; no value file was opened; scoring not started"
exit 0
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
