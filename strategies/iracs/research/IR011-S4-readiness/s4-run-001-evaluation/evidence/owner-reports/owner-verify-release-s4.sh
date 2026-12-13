#!/bin/bash
# Owner-side, READ-ONLY verification and release of the sealed S4-RUN-001 (IR011-S4 scientific result verification).
#   sudo bash owner-verify-release-s4.sh OUTPUT_FILE
# What it does (nothing is written under /srv; no scoring, bootstrap, census or verifier is re-run; no value file is opened):
#   1. authenticates the sealed run with the launcher's own verify_published_run against expectations derived independently of the run and the seal
#      digest the owner recorded (0f7c2010...4cb3), with reverify off;
#   2. lists the run directory (names, owner, mode, size) and the SHA-256 of every file, including the protected and restricted ones (hash only);
#   3. copies ONLY the review-publishable files (class OWNER_REVIEW_PUBLISHABLE) to ~/s4-release/S4-RUN-001, create-only, owned by the invoking user.
# It never copies verifier-outcomes.json or verifier-inputs.json.
set -u
set -o pipefail
umask 022
if [ -z "${IRACS_SANITIZED:-}" ]; then
  exec /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/nonexistent LANG=C LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    GIT_TERMINAL_PROMPT=0 GIT_OPTIONAL_LOCKS=0 IRACS_SANITIZED=1 SUDO_UID="${SUDO_UID:-}" /bin/bash "$0" "$@"
fi
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
[ -n "${SUDO_UID:-}" ] && [ "$SUDO_UID" != 0 ] || { echo "STOP: run through sudo from your own account (SUDO_UID is needed to name the owner of the copies)"; exit 2; }
OUT=${1:?usage: sudo bash owner-verify-release-s4.sh OUTPUT_FILE}
RUN=S4-RUN-001
SEAL=0f7c2010062b54f6ea94ecc9b4f67c7f36697c447c1ce0b03faaaa23068b4cb3
R=/srv/iracs-s4; RD=$R/runs/$RUN; CODE=$R/code
OWNER_NAME=$(getent passwd "$SUDO_UID" | cut -d: -f1); OWNER_HOME=$(getent passwd "$SUDO_UID" | cut -d: -f6)
DEST=$OWNER_HOME/s4-release/$RUN
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable)"; exit 2; }
set +C
{
echo "# S4 sealed-run verification and release, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname), run $RUN"
echo "deployed checkout: $(git -C $CODE rev-parse HEAD) (status entries: $(git -C $CODE status --porcelain | wc -l))"
echo "== 1. authenticate the sealed run (verify_published_run, PRODUCTION, expected seal $SEAL, reverify off)"
python3 -I -B - "$SEAL" "$CODE" <<'PYEOF'
import json, sys
seal, code = sys.argv[1], sys.argv[2]
sys.path.insert(0, code + "/strategies/iracs/src/python")
try:
    from iracs import s4_launcher as L
    got = L.verify_published_run("PRODUCTION", L.production_roots(), "S4-RUN-001", expected_seal_sha256=seal, reverify=False)
    print(json.dumps({"verify_published_run": "PASS", "seal_identity_sha256": got["seal_identity_sha256"], "verification_status": got.get("verification_status"),
                      "run_id": got.get("run_id"), "mode": got.get("mode")}, sort_keys=True))
except BaseException as exc:
    print("verify_published_run: FAIL", type(exc).__name__, str(exc)[:400])
    raise SystemExit(3)
PYEOF
VRC=$?
echo "verify exit: $VRC"
echo "== 2. run directory (stat only; protected contents are not shown)"
ls -la "$R/runs" | cut -c1-140
find "$RD" -maxdepth 1 -mindepth 1 -printf '%f\t%u:%g\t%m\t%s bytes\n' | sort
echo "-- SHA-256 of every file in the run directory (hash only)"
( cd "$RD" && sha256sum -- * )
for f in "$R"/runs/.completion-$RUN.json "$R"/runs/.post-seal-note-$RUN.json "$R"/runs/.reserved-$RUN; do [ -e "$f" ] && { echo "-- $(basename $f): $(stat -c '%U:%a %s bytes' "$f")  sha256 $(sha256sum "$f" | cut -c1-64)"; }; done
echo "== 3. copy the review-publishable files only"
mkdir -p "$OWNER_HOME/s4-release" && chown "$SUDO_UID" "$OWNER_HOME/s4-release" && chmod 755 "$OWNER_HOME/s4-release"
if [ -e "$DEST" ]; then echo "STOP: $DEST already exists; releases are never overwritten"; exit 3; fi
mkdir "$DEST" && chown "$SUDO_UID" "$DEST" && chmod 755 "$DEST" || { echo "STOP: cannot create $DEST"; exit 3; }
for f in COMPLETION-SEAL.json launch-manifest.json receipt.json result.json verification-report.json; do
  [ -f "$RD/$f" ] && [ ! -L "$RD/$f" ] || { echo "STOP: $f is not a regular file"; exit 3; }
  install -m 0644 -o "$SUDO_UID" "$RD/$f" "$DEST/$f" || { echo "STOP: cannot copy $f"; exit 3; }
done
for f in .completion-$RUN.json .post-seal-note-$RUN.json; do [ -f "$R/runs/$f" ] && install -m 0644 -o "$SUDO_UID" "$R/runs/$f" "$DEST/${f#.}"; done
( cd "$DEST" && sha256sum -- * | tee SHA256SUMS >/dev/null; chown "$SUDO_UID" SHA256SUMS; echo "copied to $DEST (owner $OWNER_NAME):"; ls -la | cut -c1-120; echo "-- copies compared with the sealed originals"; for f in COMPLETION-SEAL.json launch-manifest.json receipt.json result.json verification-report.json; do cmp -s "$f" "$RD/$f" && echo "IDENTICAL $f" || echo "DIFFERS $f"; done )
if [ "$VRC" = 0 ]; then echo "RESULT: sealed run authenticated; publishable files released to $DEST"; else echo "RESULT: verification did NOT pass (exit $VRC); publishable files were still copied for diagnosis, treat them as unverified"; fi
exit "$VRC"
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely"; exit 4; }
exit "${RCS[0]}"
