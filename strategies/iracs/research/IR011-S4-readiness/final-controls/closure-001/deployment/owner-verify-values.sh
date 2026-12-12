#!/bin/bash
# Owner-side independent verification of the staged PROTECTED value tree. Run with sudo AFTER owner-stage-values.sh APPLY. Read-only except that the
# service self-test creates and removes its own probe files inside runs/ and work/. It reads each staged file only to compute length and sha256; it
# never parses, prints or classifies any value, and prints file NAMES only when a check fails.
#   sudo bash owner-verify-values.sh OUTPUT_FILE
# OUTPUT_FILE is created exclusively (noclobber / O_EXCL). Exit status: 0 only if every check and the self-test passed; 2 usage/refusal;
# 3 a verification check failed (self-test NOT run); 4 the report could not be written; otherwise the self-test's own status.
set -u
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
OUT=${1:?usage: sudo bash owner-verify-values.sh OUTPUT_FILE}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export PLAN=$HERE/staging-plan-inventory.json
export PLAN_SHA=e10ea3b25c358d501826cf13501b6192a3b0b9162f99f6ec7450e6fcd43d4cf7
R=/srv/iracs-s4
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
echo "# staged value-tree verification, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname)"
echo "== plan"; echo "plan sha256: $(sha256sum "$PLAN" | cut -d' ' -f1) (expected $PLAN_SHA)"
echo "deployed checkout: $(git -C $R/code rev-parse HEAD)"
echo "== independent verification of inputs/values (python, bytecode off; plan, deployed scoring manifest, launcher pins and recomputed census inventory)"
python3 -B - <<'PY'
import grp, hashlib, json, os, stat, sys
sys.dont_write_bytecode = True
ROOT = "/srv/iracs-s4/inputs/values"
CODE = "/srv/iracs-s4/code/strategies/iracs"
plan_raw = open(os.environ["PLAN"], "rb").read()
problems = []
if hashlib.sha256(plan_raw).hexdigest() != os.environ["PLAN_SHA"]:
    problems.append("plan digest differs from the reviewed plan")
section = json.loads(plan_raw)["values"]
planned = {f["path"]: f for f in section["files"]}
gid = grp.getgrnam("iracs-s4").gr_gid
sys.path.insert(0, CODE + "/src/python")
from iracs import s4_launcher as L
pins = L.PRODUCTION_PINS
# the expected directory set: the root plus every ancestor of a planned file
expected_dirs = {ROOT}
for rel in planned:
    parts = rel.split("/")[:-1]
    for i in range(1, len(parts) + 1):
        expected_dirs.add(os.path.join(ROOT, *parts[:i]))


def sha_and_length(path):
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


seen, dirs_seen, total = {}, set(), 0
for dirpath, dirnames, filenames in os.walk(ROOT, followlinks=False):
    st = os.lstat(dirpath)
    want = 0o750 if dirpath == ROOT else 0o550
    dirs_seen.add(dirpath)
    if not (stat.S_ISDIR(st.st_mode) and st.st_uid == 0 and st.st_gid == gid and stat.S_IMODE(st.st_mode) == want):
        problems.append(f"directory {os.path.relpath(dirpath, ROOT)}: not root:iracs-s4 {want:04o}")
    if os.listxattr(dirpath, follow_symlinks=False):
        problems.append(f"directory {os.path.relpath(dirpath, ROOT)}: carries extended attributes or an ACL")
    for name in dirnames + filenames:
        if os.path.islink(os.path.join(dirpath, name)):
            problems.append(f"{os.path.relpath(os.path.join(dirpath, name), ROOT)}: symbolic link")
    for name in filenames:
        path = os.path.join(dirpath, name)
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        st = os.lstat(path)
        if rel not in planned:
            problems.append(f"{rel}: not in the plan")
            continue
        seen[rel] = True
        total += st.st_size
        if not (stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == 0 and st.st_gid == gid and stat.S_IMODE(st.st_mode) == 0o440):
            problems.append(f"{rel}: not a single-name root:iracs-s4 0440 regular file")
        if os.listxattr(path, follow_symlinks=False):
            problems.append(f"{rel}: carries extended attributes or an ACL")
        digest, length = sha_and_length(path)
        if length != planned[rel]["bytes"] or st.st_size != length or digest != planned[rel]["sha256"]:
            problems.append(f"{rel}: length or sha256 differs from the plan")
missing = sorted(set(planned) - set(seen))
if missing:
    problems.append(f"missing planned files: {missing[:5]} (+{max(0, len(missing) - 5)})")
if dirs_seen != expected_dirs:
    problems.append(f"directory set differs from the plan: {len(dirs_seen - expected_dirs)} extra, {len(expected_dirs - dirs_seen)} missing")
# binding to the launcher: the inventory recomputed from the census manifest in the deployed checkout is the pinned one and equals the plan and
# the deployed scoring manifest entry for entry
census = json.load(open(os.path.join(CODE, L.REPO_PATHS["census_manifest"]), "rb"))
inventory = L.value_inventory(census, tuple(census["calendar"]))
inventory_pin_ok = hashlib.sha256(L.canonical(inventory)).hexdigest() == pins["value_inventory_sha256"]
if not inventory_pin_ok:
    problems.append("the recomputed census value inventory is not the pinned value_inventory_sha256")
as_plan = [{"path": e["path"], "day": e["day"], "sha256": e["sha256"], "bytes": e["length_bytes"]} for e in inventory]
if as_plan != section["files"]:
    problems.append("the plan's value entries differ from the recomputed census inventory")
manifest = json.load(open(os.path.join(CODE, L.REPO_PATHS["scoring_manifest"]), "rb"))
if manifest["outcome_inputs"]["files"] != inventory:
    problems.append("the deployed scoring manifest's outcome inputs differ from the recomputed census inventory")
scoring_flag = L.SCORING_EXECUTION_ENABLED
if scoring_flag is not False:
    problems.append("SCORING_EXECUTION_ENABLED is not False")
ok = not problems and len(seen) == 148 and total == 7614421
summary = {"files": len(seen), "planned_files": len(planned), "bytes": total, "planned_bytes": section["total_bytes"], "directories": len(dirs_seen),
           "expected_directories": len(expected_dirs), "inventory_pin_equals_recomputed_census_inventory": inventory_pin_ok,
           "scoring_manifest_equals_inventory": manifest["outcome_inputs"]["files"] == inventory, "SCORING_EXECUTION_ENABLED": scoring_flag,
           "problems": problems[:20], "problem_count": len(problems)}
print(json.dumps(summary, indent=1, sort_keys=True))
print("VALUES VERIFICATION " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
PY
PY_RC=$?
echo "== census of entries under inputs/values (type owner:group mode links: count)"
find $R/inputs/values -printf '%y %u:%g %m links=%n\n' | sort | uniq -c
echo "== other roots"
echo "run006 entries: $(find $R/inputs/run006 -mindepth 1 | wc -l) (expected 300)   runs entries: $(find $R/runs -mindepth 1 | wc -l)   work entries: $(find $R/work -mindepth 1 | wc -l)"
if [ "$PY_RC" -ne 0 ]; then echo "ABORT: verification failed (exit $PY_RC); the self-test was NOT run. Preserve this report; do not retry into this destination."; exit 3; fi
echo "== service-account self-test with the staged values (as iracs-s4)"
runuser -u iracs-s4 -- bash $R/code/strategies/iracs/tools/deploy/s4-service-selftest.sh
SELFTEST_RC=$?
echo "self-test exit: $SELFTEST_RC"
echo "after self-test: runs entries $(find $R/runs -mindepth 1 | wc -l), work entries $(find $R/work -mindepth 1 | wc -l)"
if [ "$SELFTEST_RC" -eq 0 ]; then echo "RESULT: staged values verified; self-test passed; SCORING_EXECUTION_ENABLED remains False"; else echo "RESULT: SELF-TEST FAILED (exit $SELFTEST_RC)"; fi
exit "$SELFTEST_RC"
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
