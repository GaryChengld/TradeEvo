#!/usr/bin/env python3
"""Owner-side staging of the fixed-root inputs from the exact plan (staging-plan-inventory.json). Default is a dry run that changes nothing.

  --kind run006   outcome-free sealed decisions (151 files). May be run once the account and layout exist.
  --kind values   PROTECTED historical outcome values (148 files). REFUSES unless IRACS_VALUE_PROVISIONING_AUTHORIZATION names the owner's
                  provisioning authorization record AND the record is bound to this plan, value listing, source, destination and tool, lists exactly
                  the permitted and not-authorized operations, and is set by the owner to AUTHORIZED with a name and a validity window. A dry run
                  of this kind never opens or stats a source file; it reports the binding and authorization checks.
                  A failed copy removes everything that run created. Files are created root-only (umask 077) until set to 0440.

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


AUTHORIZATION_SCHEMA = "IRACS-IR011-S4-VALUE-PROVISIONING-AUTHORIZATION-1"
PERMITTED_VALUE_OPERATIONS = [
    "copy the files listed in the plan, byte for byte, from the recorded source into the empty recorded destination",
    "compute the sha256 and length of each file while copying and compare them with the plan, stopping at the first difference",
    "set owner root, group iracs-s4, file mode 0440, directory mode 0550 and destination mode 0750",
    "re-read the staged files only to verify length and sha256 against the plan",
]
NOT_AUTHORIZED_VALUE_OPERATIONS = [
    "parse, decode, classify, summarize, score or otherwise interpret any value record",
    "copy any file that is not listed in the plan, or from any other source",
    "enable scientific scoring or run the launcher in production mode",
    "change the scientific implementation, protocol, matrix or receipt",
    "export, print or log the content of any value file",
]


def _utc(text: object):
    from datetime import datetime, timezone
    try:
        value = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def check_authorization(plan_path: str, section: dict, source, dest: Path) -> dict:
    """Historical values need the owner's authorization RECORD, not just a file: it must be bound to this plan, this value inventory, this source,
    this destination, this tool and exactly the permitted operations, and the owner must have set it to AUTHORIZED, with a name and dates."""
    from datetime import datetime, timezone
    path = os.environ.get("IRACS_VALUE_PROVISIONING_AUTHORIZATION", "")
    if not path or not Path(path).is_file():
        fail("historical value provisioning needs the owner's authorization record: set IRACS_VALUE_PROVISIONING_AUTHORIZATION to it")
    raw = Path(path).read_bytes()
    try:
        rec = json.loads(raw)
    except ValueError:
        fail("the authorization record is not valid JSON")
    listing = hashlib.sha256(json.dumps(section["files"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    expected = {"schema": AUTHORIZATION_SCHEMA, "kind": "values", "classification": "PROTECTED_HISTORICAL_OUTCOME_VALUES",
                "plan_sha256": hashlib.sha256(Path(plan_path).read_bytes()).hexdigest(), "values_listing_sha256": listing,
                "file_count": section["file_count"], "total_bytes": section["total_bytes"], "destination": str(dest),
                "tool_sha256": sha_file(Path(__file__).resolve()), "permitted_operations": PERMITTED_VALUE_OPERATIONS,
                "not_authorized": NOT_AUTHORIZED_VALUE_OPERATIONS}
    if source is not None:
        expected["source"] = str(source)
    binding = [key for key, want in expected.items() if rec.get(key) != want]
    now = datetime.now(timezone.utc)
    start, end = _utc(rec.get("authorized_at_utc")), _utc(rec.get("valid_until_utc"))
    authorization = []
    if rec.get("status") != "AUTHORIZED":
        authorization.append("status is not AUTHORIZED")
    if not str(rec.get("owner", "")).strip():
        authorization.append("owner is empty")
    if start is None or start > now:
        authorization.append("authorized_at_utc is missing or in the future")
    if end is None or end <= now:
        authorization.append("valid_until_utc is missing or expired")
    return {"record": path, "record_sha256": hashlib.sha256(raw).hexdigest(), "binding_mismatches": binding, "authorization_problems": authorization,
            "authorized": not binding and not authorization}


def require_authorization(report: dict) -> None:
    if not report["authorized"]:
        fail(f"the authorization record does not authorize this operation: binding mismatches {report['binding_mismatches']}, "
             f"{report['authorization_problems']}")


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
    os.umask(0o077)                                             # created files are root-only until they are set to 0440
    section = load(a.plan, a.kind)
    uid, gid = pwd.getpwnam(a.owner).pw_uid, grp.getgrnam(a.group).gr_gid
    dest = Path(a.dest)
    auth = check_authorization(a.plan, section, a.source and Path(a.source), dest) if a.kind == "values" else None
    if a.verify_only:
        if auth:
            require_authorization(auth)
        print(json.dumps({"verified": verify(dest, section, uid, gid)}))
        return
    if not a.source:
        fail("--source is required")
    src = Path(a.source)
    if a.kind == "values" and not a.apply:
        print(json.dumps({"dry_run": True, "kind": "values", "planned_files": section["file_count"], "planned_bytes": section["total_bytes"],
                          "authorization": auth, "note": "no source file was opened or stat-ed; apply needs authorized=true"}))
        return
    if auth:
        require_authorization(auth)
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
    made, created = [], []

    def roll_back(reason: str) -> None:                         # a failed copy leaves nothing behind in the destination
        for path in reversed(created):
            path.unlink(missing_ok=True)
        for directory in sorted(set(made), key=lambda p: len(p.parts), reverse=True):
            directory.rmdir()
        fail(f"{reason} (everything copied by this run was removed)")

    for f in section["files"]:
        target = dest / f["path"]
        for parent in reversed([p for p in target.parents if p != dest and dest in p.parents]):
            if not parent.exists():
                parent.mkdir(mode=0o700)
                made.append(parent)
        digest = hashlib.sha256()
        try:
            with open(src / f["path"], "rb") as inp, open(target, "xb") as out:
                created.append(target)
                for chunk in iter(lambda: inp.read(1 << 20), b""):
                    digest.update(chunk)
                    out.write(chunk)
                out.flush()
                os.fsync(out.fileno())
        except OSError as error:
            roll_back(f"{f['path']}: {error.strerror or error}")
        if digest.hexdigest() != f["sha256"]:
            roll_back(f"{f['path']}: source digest differs from the plan")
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
