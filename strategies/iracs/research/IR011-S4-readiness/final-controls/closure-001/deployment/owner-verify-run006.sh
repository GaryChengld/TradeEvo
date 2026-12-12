#!/bin/bash
# Owner-side independent verification of the staged OUTCOME-FREE RUN-006 tree. Run with sudo. Read-only except that the service self-test creates and
# removes its own probe files inside runs/ and work/. It reads only inputs/run006 (outcome-free sealed decisions); inputs/values is checked empty by
# name count only and nothing in it is opened.
#   sudo bash owner-verify-run006.sh OUTPUT_FILE
# OUTPUT_FILE is created exclusively (noclobber / O_EXCL). Exit status: 0 only if every check and the self-test passed; 2 usage/refusal;
# 3 a verification check failed or inputs/values is not empty (self-test NOT run); 4 the report could not be written; otherwise the self-test's status.
set -u
[ "$(id -u)" = 0 ] || { echo "STOP: run with sudo"; exit 2; }
OUT=${1:?usage: sudo bash owner-verify-run006.sh OUTPUT_FILE}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export PLAN=$HERE/staging-plan-inventory.json
export PLAN_SHA=e10ea3b25c358d501826cf13501b6192a3b0b9162f99f6ec7450e6fcd43d4cf7
R=/srv/iracs-s4
set -C
exec 3>"$OUT" || { echo "STOP: cannot create $OUT exclusively (it exists, or the path is not writable); evidence is never overwritten"; exit 2; }
set +C
{
echo "# RUN-006 staged-tree verification, $(date -u +%Y-%m-%dT%H:%M:%SZ), host $(hostname)"
echo "== plan"; echo "plan sha256: $(sha256sum "$PLAN" | cut -d' ' -f1) (expected $PLAN_SHA)"
echo "deployed checkout: $(git -C $R/code rev-parse HEAD)"
echo "== independent verification of inputs/run006 (python, bytecode off, own implementation; plan, staged inventory and launcher pins)"
python3 -B - <<'PY'
import grp, hashlib, json, os, stat, sys
sys.dont_write_bytecode = True
ROOT = "/srv/iracs-s4/inputs/run006"
plan_raw = open(os.environ["PLAN"], "rb").read()
problems = []
if hashlib.sha256(plan_raw).hexdigest() != os.environ["PLAN_SHA"]:
    problems.append("plan digest differs from the reviewed plan")
section = json.loads(plan_raw)["run006"]
planned = {f["path"]: f for f in section["files"]}
gid = grp.getgrnam("iracs-s4").gr_gid
sys.path.insert(0, "/srv/iracs-s4/code/strategies/iracs/src/python")
from iracs import s4_launcher as L
pins = L.PRODUCTION_PINS


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


seen, dirs, total = {}, 0, 0
for dirpath, dirnames, filenames in os.walk(ROOT, followlinks=False):
    st = os.lstat(dirpath)
    want = 0o750 if dirpath == ROOT else 0o550
    if not (stat.S_ISDIR(st.st_mode) and st.st_uid == 0 and st.st_gid == gid and stat.S_IMODE(st.st_mode) == want):
        problems.append(f"directory {dirpath}: not root:iracs-s4 {want:04o}")
    if os.listxattr(dirpath, follow_symlinks=False):
        problems.append(f"directory {dirpath}: carries extended attributes or an ACL")
    dirs += 1
    for name in dirnames + filenames:
        if os.path.islink(os.path.join(dirpath, name)):
            problems.append(f"{dirpath}/{name}: symbolic link")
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
        if st.st_size != planned[rel]["bytes"] or sha(path) != planned[rel]["sha256"]:
            problems.append(f"{rel}: size or sha256 differs from the plan")
missing = sorted(set(planned) - set(seen))
if missing:
    problems.append(f"missing planned files: {missing[:5]} (+{max(0, len(missing) - 5)})")
# the staged inventory is the pinned run006 inventory, and every other planned digest equals the line it lists
inv_raw = open(os.path.join(ROOT, "inventory.sha256"), "rb").read()
if hashlib.sha256(inv_raw).hexdigest() != pins["run006_inventory_sha256"]:
    problems.append("staged inventory.sha256 is not the pinned run006 inventory")
listed = {}
for line in inv_raw.decode("ascii").splitlines():
    digest, name = line.split(" *./", 1)
    listed[name] = digest
cross = sum(1 for p, f in planned.items() if p != "inventory.sha256" and listed.get(p) == f["sha256"])
if cross != len(planned) - 1:
    problems.append(f"staged inventory lists a different digest for {len(planned) - 1 - cross} planned file(s)")
if sha(os.path.join(ROOT, "decision-seal.json")) != pins["census_decision_seal_sha256"]:
    problems.append("decision-seal.json is not the pinned census decision seal")
result = json.load(open(os.path.join(ROOT, "census-result.json"), "rb"))
for key, pin in (("decision_seal_sha256", "census_decision_seal_sha256"), ("census_receipt_identity_sha256", "census_receipt_identity_sha256"),
                 ("normalized_record_chain_sha256", "normalized_record_chain_sha256")):
    if result.get(key) != pins[pin]:
        problems.append(f"census-result.json {key} differs from the launcher pin {pin}")
summary = {"files": len(seen), "planned_files": len(planned), "bytes": total, "planned_bytes": section["total_bytes"], "directories": dirs,
           "inventory_sha256_equals_pin": hashlib.sha256(inv_raw).hexdigest() == pins["run006_inventory_sha256"],
           "inventory_cross_checked_files": cross, "problems": problems[:20], "problem_count": len(problems)}
print(json.dumps(summary, indent=1, sort_keys=True))
print("RUN006 VERIFICATION " + ("PASS" if not problems and len(seen) == 151 and total == 379006034 and dirs == 150 else "FAIL"))
sys.exit(0 if not problems and len(seen) == 151 and total == 379006034 and dirs == 150 else 1)
PY
PY_RC=$?
echo "== census of entries under inputs/run006 (type owner:group mode links: count)"
find $R/inputs/run006 -printf '%y %u:%g %m links=%n\n' | sort | uniq -c
echo "== other roots"
echo "values entries: $(find $R/inputs/values -mindepth 1 | wc -l)   runs entries: $(find $R/runs -mindepth 1 | wc -l)   work entries: $(find $R/work -mindepth 1 | wc -l)"
VALUES_LISTING=$(find $R/inputs/values -mindepth 1 2>&1); VALUES_RC=$?
if [ "$PY_RC" -ne 0 ]; then echo "ABORT: verification failed (exit $PY_RC); the self-test was NOT run"; exit 3; fi
if [ "$VALUES_RC" -ne 0 ] || [ -n "$VALUES_LISTING" ]; then echo "ABORT: inputs/values is not an empty directory; the self-test was NOT run"; exit 3; fi
echo "== service-account self-test with the staged run006 (as iracs-s4)"
runuser -u iracs-s4 -- bash $R/code/strategies/iracs/tools/deploy/s4-service-selftest.sh
SELFTEST_RC=$?
echo "self-test exit: $SELFTEST_RC"
echo "after self-test: runs entries $(find $R/runs -mindepth 1 | wc -l), work entries $(find $R/work -mindepth 1 | wc -l), values entries $(find $R/inputs/values -mindepth 1 | wc -l)"
if [ "$SELFTEST_RC" -eq 0 ]; then echo "RESULT: staged run006 verified; self-test passed; values empty"; else echo "RESULT: SELF-TEST FAILED (exit $SELFTEST_RC)"; fi
exit "$SELFTEST_RC"
} 2>&1 | tee /dev/fd/3
RCS=("${PIPESTATUS[@]}")
[ "${RCS[1]}" -eq 0 ] || { echo "STOP: the report could not be written completely (tee exit ${RCS[1]})"; exit 4; }
exit "${RCS[0]}"
