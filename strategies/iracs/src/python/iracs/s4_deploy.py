"""IR011-S4 deployment admission (Final Execution Controls closure, audit FC-A2 and FC-A5).

The locked children confine the *code*. They do not confine the *account* that owns the parent, the staged copies and the sealed roots: an
interactive operator who shares that account can read every protected byte. This module makes the deployment itself a checked, bound
precondition. The registered configuration (``config/ir011-s4-production-roots.json``, schema ROOTS-2) names:

  * a dedicated unprivileged service account (name, uid, gid, no-login shell, home, no other group members), and
  * the fixed layout under one root-owned deployment root:

        /srv/iracs-s4                  root:root        0755   (every ancestor root-owned and not group or world writable)
        /srv/iracs-s4/code             root:root        0755   immutable checkout of the implementation commit; the service cannot write it
        /srv/iracs-s4/inputs/run006    root:service     0750   sealed RUN-006 files, root-owned, 0440, no hard links
        /srv/iracs-s4/inputs/values    root:service     0750   authorized value files, root-owned, 0440 (provisioned only after authorization)
        /srv/iracs-s4/runs             service:service  0700   reservations, staging, published runs, failures (protected exports live here)
        /srv/iracs-s4/work             service:service  0700   private staging of the confined children

``measure_deployment`` raises ``DeploymentError`` unless the running process IS that account and every path matches the layout exactly, with
no symbolic link, alias, bind mount, ACL or group that would give another principal access. It returns the measured block that becomes part
of the execution-environment identity, so a preflight and an owner authorization bind the account, ownership, permissions and mounts that were
actually present, and any later difference changes the identity and refuses the launch.

The kernel (file ownership and mode) is the boundary here: an interactive operator is a different uid with no membership in the service group.
A root or OS administrator remains trusted and is an accepted limitation. Outcome-free: no value file is opened or listed beyond its metadata.
"""
from __future__ import annotations

import errno
import json
import os
import posixpath
import stat
import sys
from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import Any

try:                                    # the account and group databases exist on Linux only
    import grp
    import pwd
except ImportError:                     # pragma: no cover (Windows decoy tests)
    grp = pwd = None

SCHEMA = "IRACS-IR011-S4-PRODUCTION-ROOTS-2"
SPEC_KEYS = {"schema", "filesystem", "service_account", "deployment_root", "code", "run006", "values", "runs", "work", "min_free_bytes", "layout"}
ACCOUNT_KEYS = {"name", "uid", "gid", "shell", "home"}
LAYOUT_KEYS = ("deployment_root", "code", "run006", "values", "runs", "work")
NO_LOGIN_SHELLS = ("/usr/sbin/nologin", "/sbin/nologin", "/bin/false", "/usr/bin/false")
ACL_ATTRIBUTES = ("system.posix_acl_access", "system.posix_acl_default")
ADMISSION_FIXED = "FIXED_ROOTS"
ADMISSION_DIAGNOSTIC = "DIAGNOSTIC_OVERRIDE"


class DeploymentError(RuntimeError):
    """The deployment is not the registered one: wrong account, layout, owner, permission, mount, alias or access path."""


def _sha(data: bytes) -> str:
    return sha256(data).hexdigest()


def load_spec(raw: bytes) -> dict[str, Any]:
    """The registered fixed-root and account configuration, validated against its schema. A caller cannot supply or change it."""
    try:
        spec = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DeploymentError(f"production roots configuration is not valid JSON: {exc}") from None
    if not isinstance(spec, dict) or spec.get("schema") != SCHEMA or set(spec) != SPEC_KEYS:
        raise DeploymentError("production roots configuration differs from its schema")
    account = spec["service_account"]
    if not isinstance(account, dict) or set(account) != ACCOUNT_KEYS:
        raise DeploymentError("service account block differs from its schema")
    if not (isinstance(account["uid"], int) and isinstance(account["gid"], int) and account["uid"] >= 1000 and account["gid"] >= 1000):
        raise DeploymentError("the service account must be an unprivileged account outside the interactive uid range")
    if account["shell"] not in NO_LOGIN_SHELLS:
        raise DeploymentError("the service account must have a no-login shell")
    if spec["filesystem"] != "ext4" or not isinstance(spec["min_free_bytes"], int):
        raise DeploymentError("the fixed roots are on native ext4 with a declared minimum free space")
    for key in LAYOUT_KEYS + ("deployment_root",):
        value = str(spec[key])
        if not value.startswith("/") or ".." in PurePosixPath(value).parts or value != posixpath.normpath(value):
            raise DeploymentError(f"deployment path {key} is not a normalised absolute path")
    root = Path(spec["deployment_root"])
    for key in ("code", "run006", "values", "runs", "work"):
        if root not in Path(spec[key]).parents:
            raise DeploymentError(f"deployment path {key} is not below the deployment root")
    if Path(account["home"]) != root / "home" and root not in Path(account["home"]).parents:
        raise DeploymentError("the service home is not below the deployment root")
    if len({spec[k] for k in ("code", "run006", "values", "runs", "work")}) != 5:
        raise DeploymentError("deployment paths are not distinct")
    layout = spec["layout"]
    expected_layout = set(LAYOUT_KEYS) | {"home"}
    if not isinstance(layout, dict) or set(layout) != expected_layout:
        raise DeploymentError("layout block differs from its schema")
    for key, row in layout.items():
        if set(row) != {"owner", "group", "mode"} or row["owner"] not in ("root", "service") or row["group"] not in ("root", "service"):
            raise DeploymentError(f"layout entry {key} differs from its schema")
        if not isinstance(row["mode"], int) or row["mode"] & ~0o777:
            raise DeploymentError(f"layout entry {key} has an invalid mode")
    return spec


def spec_identity(raw: bytes) -> str:
    return _sha(raw)


# ------------------------------------------------------------------------------------------------------------ pure access analysis
def principal_access(st: os.stat_result | Mapping[str, int], uid: int, gids: set[int] | frozenset[int]) -> dict[str, bool]:
    """What the classic owner, group and other mode bits grant a principal on one object. POSIX ACLs are not evaluated here: the admission
    check refuses any object that carries one, so mode analysis is exact. Root (uid 0) bypasses the bits and is the accepted trusted party."""
    mode = st.st_mode if hasattr(st, "st_mode") else st["mode"]
    owner = st.st_uid if hasattr(st, "st_uid") else st["uid"]
    group = st.st_gid if hasattr(st, "st_gid") else st["gid"]
    if uid == 0:
        return {"read": True, "write": True, "search": True}
    triple = (mode >> 6) & 7 if uid == owner else (mode >> 3) & 7 if group in gids else mode & 7
    return {"read": bool(triple & 4), "write": bool(triple & 2), "search": bool(triple & 1)}


def _account_gids(name: str, gid: int) -> set[int]:
    """The groups the OS would give that account: its primary group and every group listing it as a member."""
    gids = {gid}
    for entry in grp.getgrall():
        if name in entry.gr_mem:
            gids.add(entry.gr_gid)
    return gids


def operator_denied(path: Path, uid: int, gid: int, *, name: str | None = None) -> dict[str, Any]:
    """Whether a principal (an interactive operator with this uid, primary gid and the groups ``name`` belongs to) can read, write, search or
    list this path, by mode and ownership alone. Used by the deployment self-test to state the denial that the kernel then enforces."""
    st = os.lstat(path)
    gids = _account_gids(name, gid) if name else {gid}
    access = principal_access(st, uid, gids)
    return {"path": str(path), "uid": uid, "gids": sorted(gids), **access, "denied": not any(access.values())}


# ------------------------------------------------------------------------------------------------------------ measurement
def _mounts() -> list[tuple[str, str, str]]:
    rows = []
    with open("/proc/self/mounts", encoding="utf-8") as handle:
        for line in handle:
            parts = line.split()
            rows.append((parts[1].replace("\\040", " "), parts[2], parts[3]))
    return rows


def _mount_of(real: str, mounts: list[tuple[str, str, str]]) -> tuple[str, str, str]:
    best = ("/", "unknown", "")
    for mount, kind, options in mounts:
        if (real == mount or real.startswith(mount.rstrip("/") + "/")) and len(mount) >= len(best[0]):
            best = (mount, kind, options)
    return best


def _acl_present(path: Path) -> bool:
    try:
        return any(name in ACL_ATTRIBUTES for name in os.listxattr(path, follow_symlinks=False))
    except OSError as exc:
        if exc.errno in (errno.ENOTSUP, errno.ENODATA):
            return False
        raise


def _expect(condition: bool, message: str) -> None:
    if not condition:
        raise DeploymentError(message)


def _identity(spec: Mapping[str, Any], *, exact: bool = True) -> dict[str, Any]:
    account = spec["service_account"]
    uid, gid = account["uid"], account["gid"]
    _expect(os.geteuid() == os.getuid() == uid and os.getegid() == os.getgid() == gid,
            f"the locked launch runs only as the dedicated service account {account['name']} ({uid}:{gid}), not as uid {os.geteuid()}")
    _expect(set(os.getgroups()) <= {gid}, "the service account process holds supplementary groups")
    try:
        entry = pwd.getpwuid(uid)
    except KeyError:
        raise DeploymentError("the service account is not in the account database") from None
    _expect(entry.pw_name == account["name"] and entry.pw_gid == gid, "the service account database entry differs from the registered account")
    _expect(entry.pw_shell == account["shell"] and entry.pw_dir == account["home"], "the service account has a login shell or another home")
    try:
        members = grp.getgrgid(gid).gr_mem
    except KeyError:
        raise DeploymentError("the service group is not in the group database") from None
    _expect(not [m for m in members if m != account["name"]], "another account is a member of the service group")
    return {"name": entry.pw_name, "uid": uid, "gid": gid, "shell": entry.pw_shell, "home": entry.pw_dir, "supplementary_groups": [],
            "group_members_other_than_service": []}


def _ancestors(path: Path) -> list[Path]:
    return list(reversed([p for p in path.parents])) if path.is_absolute() else []


def _owner_of(row: Mapping[str, str], service_uid: int, service_gid: int, root_uid: int = 0, root_gid: int = 0) -> tuple[int, int]:
    return (service_uid if row["owner"] == "service" else root_uid, service_gid if row["group"] == "service" else root_gid)


def _check_object(path: Path, row: Mapping[str, Any], service: Mapping[str, Any], mounts, *, kind: str, spec: Mapping[str, Any],
                  root_uid: int = 0, root_gid: int = 0) -> dict[str, Any]:
    st = os.lstat(path)
    _expect(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode), f"{kind}: {path} is not a real directory")
    _expect(os.path.realpath(path) == str(path), f"{kind}: {path} is reached through an alias or symbolic link")
    uid, gid = _owner_of(row, service["uid"], service["gid"], root_uid, root_gid)
    _expect((st.st_uid, st.st_gid) == (uid, gid), f"{kind}: {path} is owned by {st.st_uid}:{st.st_gid}, not {uid}:{gid}")
    _expect(stat.S_IMODE(st.st_mode) == row["mode"], f"{kind}: {path} has mode {stat.S_IMODE(st.st_mode):04o}, not {row['mode']:04o}")
    _expect(not _acl_present(path), f"{kind}: {path} carries a POSIX ACL")
    mount, fstype, options = _mount_of(os.path.realpath(path), mounts)
    _expect(fstype == spec["filesystem"], f"{kind}: {path} is on {fstype}, not native {spec['filesystem']}")
    return {"owner_uid": st.st_uid, "owner_gid": st.st_gid, "mode": stat.S_IMODE(st.st_mode), "device": st.st_dev, "filesystem": fstype,
            "mount_options": sorted(o for o in options.split(",") if o in ("ro", "rw", "nosuid", "nodev", "noexec"))}


def _check_inputs(directory: Path, service: Mapping[str, Any], root_uid: int = 0) -> dict[str, Any]:
    """Sealed inputs: root-owned, group-readable by the service only, no write bit anywhere, no link, device or alias; names and sizes listed."""
    rows, directories = [], 0
    for dirpath, dirnames, filenames in os.walk(directory, followlinks=False):
        here = os.lstat(dirpath)
        if Path(dirpath) != directory:                           # the root itself is checked against the layout row
            _expect(here.st_uid == root_uid and here.st_gid == service["gid"] and stat.S_IMODE(here.st_mode) == 0o550,
                    f"inputs: directory {dirpath} is not root:service 0550")
        _expect(not _acl_present(Path(dirpath)), f"inputs: {dirpath} carries a POSIX ACL")
        directories += 1
        for name in list(dirnames) + list(filenames):
            _expect(not os.path.islink(Path(dirpath) / name), f"inputs: {dirpath}/{name} is a symbolic link")
        for name in sorted(filenames):
            path = Path(dirpath) / name
            st = os.lstat(path)
            _expect(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, f"inputs: {path} is not a regular file with one name")
            _expect(st.st_uid == root_uid and st.st_gid == service["gid"] and stat.S_IMODE(st.st_mode) == 0o440,
                    f"inputs: {path} is not root:service 0440")
            _expect(not _acl_present(path), f"inputs: {path} carries a POSIX ACL")
            rows.append([path.relative_to(directory).as_posix(), st.st_size])
    return {"files": len(rows), "directories": directories, "listing_sha256": _sha(json.dumps(sorted(rows), separators=(",", ":")).encode())}


def measure_deployment(spec: Mapping[str, Any], *, trusted_owner_uids: tuple[int, ...] = (0,), check_identity: bool = True,
                       inputs_present: bool = True, root_uid: int = 0, root_gid: int = 0) -> dict[str, Any]:
    """Measure the registered deployment exactly or raise. ``trusted_owner_uids``, ``check_identity`` and ``root_uid`` exist for the stand-in
    deployment and the invented-tree tests only (they stand one account in for root); the launcher calls this with its defaults, so ancestors
    must be root-owned and the process must be the service account."""
    if sys.platform != "linux":
        raise DeploymentError("the deployment is measured on Linux")
    account = spec["service_account"]
    identity = _identity(spec) if check_identity else {"name": account["name"], "uid": account["uid"], "gid": account["gid"]}
    mounts = _mounts()
    layout = spec["layout"]
    measured: dict[str, Any] = {}
    for key in LAYOUT_KEYS:
        path = Path(spec[key])
        for ancestor in _ancestors(path):
            if str(ancestor) == "/":
                continue
            st = os.lstat(ancestor)
            _expect(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode), f"ancestor {ancestor} of {key} is not a real directory")
            _expect(st.st_uid in trusted_owner_uids, f"ancestor {ancestor} of {key} is owned by uid {st.st_uid}, not a trusted owner")
            _expect(not st.st_mode & (stat.S_IWGRP | stat.S_IWOTH), f"ancestor {ancestor} of {key} is writable by a group or others")
            _expect(not _acl_present(ancestor), f"ancestor {ancestor} of {key} carries a POSIX ACL")
        measured[key] = _check_object(path, layout[key], {"uid": account["uid"], "gid": account["gid"]}, mounts, kind=key, spec=spec, root_uid=root_uid, root_gid=root_gid)
    home = Path(account["home"])
    if home.exists():
        measured["home"] = _check_object(home, layout["home"], {"uid": account["uid"], "gid": account["gid"]}, mounts, kind="home", spec=spec,
                                         root_uid=root_uid, root_gid=root_gid)
    root = spec["deployment_root"]
    stray = sorted(mount for mount, _kind, _opts in mounts if mount != root and mount.startswith(root + "/"))
    _expect(not stray, f"a separate mount lies below the deployment root (bind or alias): {stray}")
    _expect(measured["runs"]["device"] == measured["work"]["device"], "runs and work are not on one filesystem (the publication rename is not atomic)")
    for row in measured.values():                                  # device numbers are not stable across mounts: used for the check, not the identity
        row.pop("device", None)
    entries = sorted(p.name for p in Path(root).iterdir())
    allowed = {"code", "inputs", "runs", "work"} | ({"home"} if home.exists() else set())
    _expect(set(entries) <= allowed and {"code", "inputs", "runs", "work"} <= set(entries),
            f"the deployment root holds entries other than its layout: {entries}")
    inputs_parent = Path(spec["run006"]).parent
    _expect(Path(spec["values"]).parent == inputs_parent, "run006 and values do not share one inputs directory")
    ist = os.lstat(inputs_parent)
    _expect(stat.S_ISDIR(ist.st_mode) and not stat.S_ISLNK(ist.st_mode) and ist.st_uid == root_uid
            and ist.st_gid == account["gid"] and stat.S_IMODE(ist.st_mode) == 0o750 and not _acl_present(inputs_parent),
            f"{inputs_parent} is not a root:service 0750 inputs directory")
    _expect(sorted(p.name for p in inputs_parent.iterdir()) == sorted([Path(spec["run006"]).name, Path(spec["values"]).name]),
            "the inputs directory holds entries other than run006 and values")
    inputs = {key: _check_inputs(Path(spec[key]), {"gid": account["gid"]}, root_uid) for key in ("run006", "values")} if inputs_present else {}
    for key in ("code", "run006", "values"):
        if root_uid == os.geteuid():          # only a stand-in tree has the service account as its own "root"; its write access cannot be refused
            continue
        _expect(not os.access(spec[key], os.W_OK, effective_ids=True), f"the service account can write {key}")
    for key in ("runs", "work"):
        _expect(os.access(spec[key], os.R_OK | os.W_OK | os.X_OK, effective_ids=True), f"the service account cannot use {key}")
        free = os.statvfs(spec[key])
        _expect(free.f_bavail * free.f_frsize >= spec["min_free_bytes"], f"{key} has less than the required free space")
    work_entries = sorted(p.name for p in Path(spec["work"]).iterdir())
    _expect(not work_entries, f"the work area is not empty (an interrupted run needs audited recovery first): {work_entries}")
    interpreter = Path(os.path.realpath(sys.executable))
    ist = os.stat(interpreter)
    _expect(ist.st_uid in trusted_owner_uids and not ist.st_mode & (stat.S_IWGRP | stat.S_IWOTH),
            "the interpreter is not owned by a trusted owner or is writable by others")
    return {"schema": "IRACS-IR011-S4-DEPLOYMENT-MEASUREMENT-1", "service_account": identity, "layout": measured, "inputs": inputs,
            "denied_by_construction": ["every uid other than the service account and root: no owner, group or other bit reaches runs, work "
                                       "or inputs; no member of the service group other than the account; no ACL; no alias or bind mount"]}


def denial_report(spec: Mapping[str, Any], operator_uid: int, operator_gid: int, operator_name: str | None = None) -> dict[str, Any]:
    """The mode analysis of every protected path for one named interactive operator: nothing may be readable, writable or searchable."""
    rows = []
    for key in ("run006", "values", "runs", "work"):
        rows.append({"root": key, **operator_denied(Path(spec[key]), operator_uid, operator_gid, name=operator_name)})
    return {"operator_uid": operator_uid, "all_denied": all(r["denied"] for r in rows), "paths": rows}
