#!/usr/bin/env bash
# IR011-S4 interactive-operator denial probe (run as the INTERACTIVE operator account, never as root or the service account).
# Closure audit FC-A5. Outcome-free: it only tries to list, read and write the registered roots, on decoys and metadata; a successful access
# is a failure of the deployment boundary. The result is a JSON document printed to stdout; save it as evidence with a new file name.
#
#   bash s4-operator-denial-probe.sh [ROOT]        (ROOT defaults to /srv/iracs-s4)
set -uo pipefail

ROOT="${1:-/srv/iracs-s4}"
ACCOUNT=iracs-s4
[ "$(id -u)" != "0" ] || { echo "refuses to run unless it is an interactive, non-root account (this is root)"; exit 2; }
[ "$(id -un)" != "$ACCOUNT" ] || { echo "refuses to run as the service account itself"; exit 2; }

results=()
failures=0
record() {   # name expected(DENIED|ALLOWED) actual
  local ok=true
  [ "$2" = "$3" ] || { ok=false; failures=$((failures + 1)); }
  results+=("{\"probe\":\"$1\",\"expected\":\"$2\",\"actual\":\"$3\",\"pass\":$ok}")
}
attempt() {  # name expected command...
  local name="$1" expected="$2"; shift 2
  if "$@" >/dev/null 2>&1; then record "$name" "$expected" ALLOWED; else record "$name" "$expected" DENIED; fi
}

groups=" $(id -nG) "
if [[ "$groups" == *" $ACCOUNT "* ]]; then record "operator-not-in-service-group" DENIED ALLOWED; else record "operator-not-in-service-group" DENIED DENIED; fi

for dir in runs work inputs inputs/run006 inputs/values home; do
  attempt "list-$dir"   DENIED ls "$ROOT/$dir"
  attempt "enter-$dir"  DENIED test -x "$ROOT/$dir"
  attempt "create-in-$dir" DENIED touch "$ROOT/$dir/operator-probe"
done
# the directory-level denials above also cover every file below them: a listing or entry is denied before any file can be named
attempt "write-code"  DENIED touch "$ROOT/code/operator-probe"
attempt "write-root"  DENIED touch "$ROOT/operator-probe"
attempt "read-code (public by design)" ALLOWED ls "$ROOT/code"

cleanup=0
for stray in "$ROOT"/operator-probe "$ROOT"/code/operator-probe; do [ ! -e "$stray" ] || cleanup=$((cleanup + 1)); done
record "no-probe-file-was-created" DENIED "$([ "$cleanup" = 0 ] && echo DENIED || echo ALLOWED)"

printf '{"schema":"IRACS-IR011-S4-OPERATOR-DENIAL-PROBE-1","operator":"%s","uid":%s,"root":"%s","failures":%s,"results":[' "$(id -un)" "$(id -u)" "$ROOT" "$failures"
(IFS=,; printf '%s' "${results[*]}")
printf ']}\n'
[ "$failures" = 0 ]
