#!/usr/bin/env bash
# IR011-S4 deployment provisioning (OWNER-SIDE; needs root). Closure audit FC-A2 and FC-A5.
#
# Creates the dedicated unprivileged service account and the fixed root layout registered in config/ir011-s4-production-roots.json, and
# checks out the implementation commit as an immutable, root-owned code tree. It stages NO outcome value file: provisioning real values is a
# separate owner-authorized step that this script does not contain.
#
# Nothing changes unless APPLY=1 is set; without it every command is only printed (DRY_RUN). The script refuses to run unless it is root
# (use `sudo`), on native ext4, with the registered account name and ids. Review it before applying; it changes system accounts.
#
#   DRY_RUN:   sudo bash provision-s4-account.sh COMMIT SOURCE_REPO [RUN006_SOURCE]
#   APPLY:     sudo APPLY=1 bash provision-s4-account.sh COMMIT SOURCE_REPO [RUN006_SOURCE]
#
#   COMMIT         the implementation commit (40 hex) the evidence is bound to
#   SOURCE_REPO    a local clone of the repository that holds COMMIT (its .git is read, never modified)
#   RUN006_SOURCE  optional directory of the sealed, outcome-free RUN-006 decision files to copy into inputs/run006 (read-only, root-owned)
set -euo pipefail

ACCOUNT=iracs-s4
UID_GID=62411
SHELL_PATH=/usr/sbin/nologin
ROOT=/srv/iracs-s4
APPLY="${APPLY:-0}"

COMMIT="${1:-}"
SOURCE="${2:-}"
RUN006_SOURCE="${3:-}"

say() { printf '%s\n' "$*"; }
run() {
  if [ "$APPLY" = "1" ]; then say "+ $*"; "$@"; else say "[DRY_RUN] $*"; fi
}

[ "$(id -u)" = "0" ] || { say "refuses to run unless root: use sudo"; exit 2; }
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || { say "usage: provision-s4-account.sh COMMIT(40 hex) SOURCE_REPO [RUN006_SOURCE]"; exit 2; }
[ -d "$SOURCE/.git" ] || { say "SOURCE_REPO is not a git clone: $SOURCE"; exit 2; }
git -C "$SOURCE" cat-file -e "$COMMIT^{commit}" || { say "commit $COMMIT is not in $SOURCE"; exit 2; }
command -v python3 >/dev/null || { say "python3 is required"; exit 2; }
say "mode: $([ "$APPLY" = "1" ] && echo APPLY || echo DRY_RUN) ; account $ACCOUNT uid/gid $UID_GID ; root $ROOT"

# the registered layout must be on native ext4 (rename and hard-link semantics); /srv inside WSL2 is ext4, /mnt/c is not
FSTYPE="$(stat -f -c %T /srv)"
[ "$FSTYPE" = "ext2/ext3" ] || [ "$FSTYPE" = "ext4" ] || { say "/srv is on $FSTYPE, not native ext4; refusing"; exit 2; }

# 1. account: a unique unprivileged uid/gid, no login shell, no password, no extra group members
if ! getent group "$ACCOUNT" >/dev/null; then run groupadd --gid 62411 "$ACCOUNT"; fi
if ! getent passwd "$ACCOUNT" >/dev/null; then
  run useradd --uid 62411 --gid 62411 --no-create-home --home-dir "$ROOT/home" --shell "$SHELL_PATH" --comment "IRACS S4 scoring service" "$ACCOUNT"
fi
run passwd -l "$ACCOUNT"
say "group members (must be empty): $(getent group "$ACCOUNT" | cut -d: -f4)"
say "account groups: $(id -nG "$ACCOUNT" 2>/dev/null || echo '(not yet created in DRY_RUN)')"

# 2. layout: every ancestor root-owned and not group or world writable; exact modes from the registered configuration
run install -d -o root -g root -m 0755 /srv
run install -d -o root -g root -m 0755 "$ROOT"
run install -d -o root -g root -m 0755 "$ROOT/code"
run install -d -o root -g "$ACCOUNT" -m 0750 "$ROOT/inputs"
run install -d -o root -g "$ACCOUNT" -m 0750 "$ROOT/inputs/run006"
run install -d -o root -g "$ACCOUNT" -m 0750 "$ROOT/inputs/values"
run install -d -o "$ACCOUNT" -g "$ACCOUNT" -m 0700 "$ROOT/runs"
run install -d -o "$ACCOUNT" -g "$ACCOUNT" -m 0700 "$ROOT/work"
run install -d -o "$ACCOUNT" -g "$ACCOUNT" -m 0700 "$ROOT/home"

# 3. immutable code: a clean checkout of exactly COMMIT, owned by root, never writable by the service account
if [ "$APPLY" = "1" ]; then
  if [ -e "$ROOT/code/.git" ]; then say "code tree already present; refusing to overwrite (remove it deliberately first)"; exit 2; fi
  git clone --quiet --no-hardlinks "$SOURCE" "$ROOT/code"
  git -C "$ROOT/code" -c advice.detachedHead=false checkout --quiet "$COMMIT"
  [ "$(git -C "$ROOT/code" rev-parse HEAD)" = "$COMMIT" ]
  chown -R root:root "$ROOT/code"
  chmod -R go-w "$ROOT/code"
else
  say "[DRY_RUN] git clone --no-hardlinks $SOURCE $ROOT/code && git -C $ROOT/code checkout $COMMIT ; chown -R root:root ; chmod -R go-w"
fi
# git refuses a repository owned by another user unless it is declared safe; the service account reads (never writes) this checkout
run git config --system --add safe.directory "$ROOT/code"

# 4. sealed outcome-free RUN-006 decision files (optional). Root-owned, group-readable by the service account only, 0440, one name each.
if [ -n "$RUN006_SOURCE" ]; then
  [ -d "$RUN006_SOURCE" ] || { say "RUN006_SOURCE is not a directory"; exit 2; }
  if [ "$APPLY" = "1" ]; then
    cp -a --no-preserve=ownership "$RUN006_SOURCE"/. "$ROOT/inputs/run006/"
    chown -R root:"$ACCOUNT" "$ROOT/inputs/run006"
    find "$ROOT/inputs/run006" -type d -exec chmod 0550 {} +
    find "$ROOT/inputs/run006" -type f -exec chmod 0440 {} +
    chmod 0750 "$ROOT/inputs/run006"
  else
    say "[DRY_RUN] copy $RUN006_SOURCE into $ROOT/inputs/run006 ; chown root:$ACCOUNT ; dirs 0550 ; files 0440"
  fi
fi
say "NOT PROVISIONED: $ROOT/inputs/values (authorized value files). Scoring is unauthorized; staging real values is a separate owner decision."

# 5. verify (APPLY only): ownership and modes of the whole layout
if [ "$APPLY" = "1" ]; then
  stat -c '%U:%G %a %n' /srv "$ROOT" "$ROOT/code" "$ROOT/inputs" "$ROOT/inputs/run006" "$ROOT/inputs/values" "$ROOT/runs" "$ROOT/work" "$ROOT/home"
  say "next: run tools/deploy/s4-service-selftest.sh as the service account and tools/deploy/s4-operator-denial-probe.sh as the interactive operator"
else
  say "DRY_RUN complete: nothing was changed. Re-run with APPLY=1 after review."
fi
