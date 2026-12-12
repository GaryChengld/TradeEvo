#!/bin/bash
# Owner-side verification of the provisioned IR011-S4 deployment. Run with sudo. Read-only except that the service self-test creates and removes its own
# probe files inside runs/ and work/. It opens no historical value file (inputs/values is verified empty, by name count only).
#   sudo bash owner-verify-provisioning.sh OUTPUT_FILE
# OUTPUT_FILE is created atomically and exclusively (noclobber: open with O_EXCL), so an existing file or symlink is never overwritten.
# Exit status: 0 only if the self-test passed; 2 usage/refusal; 3 inputs/values was not empty (self-test NOT run); 4 the report could not be written;
# otherwise the self-test's own non-zero status. The report is complete in every case up to the point of an abort.
set -u
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
OUT=${1:?usage: sudo bash owner-verify-provisioning.sh OUTPUT_FILE}
R=/srv/iracs-s4
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
echo "# owner-side verification, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname)"
echo "== account"; getent passwd iracs-s4; getent group iracs-s4; id iracs-s4
echo "shadow: $(getent shadow iracs-s4 | cut -d: -f1,2 | sed -E 's/^(iracs-s4:)(.).*/\1\2.../')"; passwd -S iracs-s4
echo "members of group iracs-s4 (field 4): $(getent group iracs-s4 | cut -d: -f4)"
echo "== layout (owner:group mode type name)"
stat -c '%U:%G %a %F %n' / /srv $R $R/code $R/inputs $R/inputs/run006 $R/inputs/values $R/runs $R/work $R/home
echo "== entries inside the staged-input directories (names counted only)"
echo "run006 entries: $(find $R/inputs/run006 -mindepth 1 | wc -l)"
VALUES_LISTING=$(find $R/inputs/values -mindepth 1 2>&1); VALUES_RC=$?
echo "values entries: $(printf '%s' "$VALUES_LISTING" | grep -c .)   (must be 0: historical values are not provisioned)"
echo "runs entries: $(find $R/runs -mindepth 1 | wc -l)   work entries: $(find $R/work -mindepth 1 | wc -l)   home entries: $(find $R/home -mindepth 1 | wc -l)"
echo "== filesystem"; findmnt -T $R -o TARGET,SOURCE,FSTYPE,OPTIONS; df -B1 --output=avail,fstype $R | tail -1
echo "mountinfo lines mentioning $R: $(grep -c "$R" /proc/self/mountinfo)"
echo "== ACL / extended attributes as root (python listxattr; getfacl is not installed)"
python3 - <<'PY'
import os
for p in ["/", "/srv", "/srv/iracs-s4", "/srv/iracs-s4/code", "/srv/iracs-s4/inputs", "/srv/iracs-s4/inputs/run006", "/srv/iracs-s4/inputs/values",
          "/srv/iracs-s4/runs", "/srv/iracs-s4/work", "/srv/iracs-s4/home"]:
    print(p, "xattrs:", os.listxattr(p, follow_symlinks=False))
PY
echo "== system git config"; cat /etc/gitconfig
echo "== precondition: inputs/values must be empty before the service self-test"
if [ "$VALUES_RC" -ne 0 ] || [ -n "$VALUES_LISTING" ]; then
  echo "ABORT: inputs/values is not an empty directory (listing rc=$VALUES_RC); the service-account self-test was NOT run"
  exit 3
fi
echo "inputs/values is empty: self-test may run"
echo "== service-account self-test (as iracs-s4, no shell: runuser -u)"
runuser -u iracs-s4 -- bash $R/code/strategies/iracs/tools/deploy/s4-service-selftest.sh
SELFTEST_RC=$?
echo "self-test exit: $SELFTEST_RC"
echo "== state after self-test (probe files must be gone)"
echo "runs entries: $(find $R/runs -mindepth 1 | wc -l)   work entries: $(find $R/work -mindepth 1 | wc -l)"
if [ "$SELFTEST_RC" -eq 0 ]; then echo "RESULT: self-test passed"; else echo "RESULT: SELF-TEST FAILED (exit $SELFTEST_RC)"; fi
exit "$SELFTEST_RC"
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
