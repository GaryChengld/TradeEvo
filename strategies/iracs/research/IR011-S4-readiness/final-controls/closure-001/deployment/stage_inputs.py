#!/usr/bin/env python3
"""Owner-side staging of the fixed-root inputs from the exact plan (staging-plan-inventory.json). Default is a dry run that changes nothing.

  --kind run006   outcome-free sealed decisions (151 files). May be run once the account and layout exist.
  --kind values   PROTECTED historical outcome values (148 files). REFUSES unless IRACS_VALUE_PROVISIONING_AUTHORIZATION names the owner's
                  provisioning authorization record (an existing file); a dry run of this kind never opens or stats a source file.

  sudo python3 stage_inputs.py --kind run006 --source SRC --dest /srv/iracs-s4/inputs/run006 --plan staging-plan-inventory.json            # dry run
  sudo python3 stage_inputs.py --kind run006 --source SRC --dest /srv/iracs-s4/inputs/run006 --plan staging-plan-inventory.json --apply
  python3 stage_inputs.py --kind run006 --dest DEST --plan PLAN --verify-only                                                           # re-verify

Each file is copied once into a new name (O_EXCL), hashed while copying and compared with the plan before it is kept; directories are created
0550, files 0440, owner root (or --owner), group iracs-s4 (or --group), the destination root 0750. The destination must be empty. After copying
the whole tree is re-verified: exactly the planned set, no extra file, link or alias, one name per file, modes, owner, group and digests.
"""
import argparse
import grp
import hashlib
import json
import os
import pwd
import stat
import sys
from pathlib import Path


def fail(message: str) -> None:
    raise SystemExit(f"STOP: {message}")


def load(plan_path: str, kind: str) -> dict:
    plan = json.loads(Path(plan_path).read_bytes())
    if plan.get("schema") != "IRACS-IR011-S4-STAGING-PLAN-1" or kind not in plan:
        fail("not a staging plan for this kind")
    return plan[kind]


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def guard_values(kind: str) -> None:
    if kind == "values":
        record = os.environ.get("IRACS_VALUE_PROVISIONING_AUTHORIZATION", "")
        if not record or not Path(record).is_file():
            fail("historical value provisioning needs the owner's authorization record: set IRACS_VALUE_PROVISIONING_AUTHORIZATION to it")


def verify(dest: Path, section: dict, uid: int, gid: int) -> dict:
    planned = {f["path"]: f for f in section["files"]}
    seen = {}
    for dirpath, dirnames, filenames in os.walk(dest, followlinks=False):
        here = os.lstat(dirpath)
        mode = 0o750 if Path(dirpath) == dest else 0o550
        if not stat.S_ISDIR(here.st_mode) or (here.st_uid, here.st_gid) != (uid, gid) or stat.S_IMODE(here.st_mode) != mode:
            fail(f"directory {dirpath} is not {uid}:{gid} {mode:04o}")
        for name in dirnames + filenames:
            if os.path.islink(Path(dirpath) / name):
                fail(f"symbolic link {Path(dirpath) / name}")
        for name in filenames:
            path = Path(dirpath) / name
            st = os.lstat(path)
            rel = path.relative_to(dest).as_posix()
            if rel not in planned or rel in seen:
                fail(f"unplanned file {rel}")
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or (st.st_uid, st.st_gid) != (uid, gid) or stat.S_IMODE(st.st_mode) != 0o440:
                fail(f"{rel}: not a regular, single-name {uid}:{gid} 0440 file")
            if st.st_size != planned[rel]["bytes"] or sha_file(path) != planned[rel]["sha256"]:
                fail(f"{rel}: size or digest differs from the plan")
            seen[rel] = True
    if set(seen) != set(planned):
        fail(f"missing planned files: {sorted(set(planned) - set(seen))[:5]}")
    return {"files": len(seen), "bytes": sum(f["bytes"] for f in planned.values())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", required=True, choices=("run006", "values"))
    ap.add_argument("--source")
    ap.add_argument("--dest", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--owner", default="root")
    ap.add_argument("--group", default="iracs-s4")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    a = ap.parse_args()
    guard_values(a.kind)
    section = load(a.plan, a.kind)
    uid, gid = pwd.getpwnam(a.owner).pw_uid, grp.getgrnam(a.group).gr_gid
    dest = Path(a.dest)
    if a.verify_only:
        print(json.dumps({"verified": verify(dest, section, uid, gid)}))
        return
    if not a.source:
        fail("--source is required")
    src = Path(a.source)
    if a.kind == "values" and not a.apply:
        print(json.dumps({"dry_run": True, "kind": "values", "planned_files": section["file_count"], "planned_bytes": section["total_bytes"],
                          "note": "no source file was opened or stat-ed"}))
        return
    if not dest.is_dir() or any(dest.iterdir()):
        fail("the destination must be an existing empty directory")
    if not a.apply:
        for f in section["files"]:                              # run006 only: existence and size, nothing opened
            st = os.lstat(src / f["path"])
            if not stat.S_ISREG(st.st_mode) or st.st_size != f["bytes"]:
                fail(f"{f['path']}: missing or a different size")
        print(json.dumps({"dry_run": True, "kind": a.kind, "planned_files": section["file_count"], "planned_bytes": section["total_bytes"],
                          "owner": a.owner, "group": a.group}))
        return
    if os.geteuid() != 0 and (uid, gid) != (os.geteuid(), os.getegid()):
        fail("only root can create files owned by another account")
    made = []
    for f in section["files"]:
        target = dest / f["path"]
        for parent in reversed([p for p in target.parents if p != dest and dest in p.parents]):
            if not parent.exists():
                parent.mkdir(mode=0o700)
                made.append(parent)
        digest = hashlib.sha256()
        with open(src / f["path"], "rb") as inp, open(target, "xb") as out:
            for chunk in iter(lambda: inp.read(1 << 20), b""):
                digest.update(chunk)
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        if digest.hexdigest() != f["sha256"]:
            fail(f"{f['path']}: source digest differs from the plan (nothing further was copied)")
        os.chmod(target, 0o440)
        os.chown(target, uid, gid)
    for directory in sorted(set(made), key=lambda p: len(p.parts), reverse=True):
        os.chown(directory, uid, gid)
        os.chmod(directory, 0o550)
    os.chown(dest, uid, gid)
    os.chmod(dest, 0o750)
    print(json.dumps({"staged": verify(dest, section, uid, gid)}))


if __name__ == "__main__":
    sys.exit(main())
