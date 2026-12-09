"""Atomic storage migration and separately authorized IR009-S01 resume."""
from contextlib import contextmanager
import ctypes
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from .artifacts import canonical, read_verified, sha, strict_json
from .census_contract import digest
from .release import validate_support
from .support import VERSION

RUN_ID = "IR009-S01-001"
ORIGINAL_ROOT = Path("/mnt/c/Workspaces/sharedData/IRACS")
ORIGINAL_AUTH = "5e6f81bc0ab3346e53bfedf5465f5fdb1fea1bb00062603a3a1e94e8be4bdf87"
PARTIAL_AUDIT = "28191fbcacb3490e32e992d4e7c51344acd8a5e4f653dc4703d5979ef890dd01"
MIGRATION = "IRACS-STORAGE-MIGRATION-0.1"
RESUME = "IRACS-OWNER-STORAGE-RESUME-AUTHORIZATION-0.1"


def linux_root():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise PermissionError("storage recovery requires non-root Linux")
    import pwd

    return Path(pwd.getpwuid(os.geteuid()).pw_dir) / "iracs-data"


def private_directory(path, *, create=False):
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    if (not path.is_absolute() or path.resolve(strict=True) != path or not path.is_dir()
            or path.stat().st_uid != os.geteuid() or stat.S_IMODE(path.stat().st_mode) != 0o700):
        raise PermissionError("expected owned canonical 0700 directory")
    return path


def native_storage(path, *, create=False):
    if path != linux_root():
        raise PermissionError("storage root is outside the approved location")
    private_directory(path, create=create)
    fs = subprocess.run(["/usr/bin/findmnt", "-n", "-T", str(path), "-o", "FSTYPE"],
                        check=True, text=True, capture_output=True).stdout.strip()
    if fs != "ext4" or path.is_relative_to("/mnt") or path.is_relative_to("/tmp"):
        raise PermissionError("active artifacts require native Linux ext4")
    space = os.statvfs(path)
    available = space.f_bavail * space.f_frsize
    if available < 10 * 1024**3:
        raise OSError("insufficient native storage headroom")
    return {"filesystem": fs, "free_bytes": available, "directory_mode": "0700", "uid": os.geteuid()}


@contextmanager
def regular_input(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError(f"not a regular artifact: {path}")
        yield stream


def inventory(root):
    if root.resolve(strict=True) != root or not root.is_dir():
        raise ValueError("run inventory requires a canonical directory")
    directories, files = [], {}

    def walk(directory):
        for path in sorted(directory.iterdir()):
            name = path.relative_to(root).as_posix()
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                directories.append(name)
                walk(path)
            elif stat.S_ISREG(mode):
                with regular_input(path) as stream:
                    h = hashlib.sha256()
                    size = 0
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        h.update(block)
                        size += len(block)
                files[name] = {"bytes": size, "sha256": h.hexdigest()}
            else:
                raise ValueError(f"unsupported run entry: {name}")

    walk(root)
    return {"directories": sorted(directories), "files": files}


def verify_inventory(root, expected, *, allow_extensions=False):
    observed = inventory(root)
    equal = observed == expected if not allow_extensions else (
        set(expected["directories"]) <= set(observed["directories"])
        and all(observed["files"].get(k) == v for k, v in expected["files"].items()))
    if not equal:
        raise ValueError(f"artifact inventory mismatch: {root}")


def _sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _publish_directory(stage, destination):
    # No fallback to a rename that can replace an existing empty directory.
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    if rename(-100, os.fsencode(stage), -100, os.fsencode(destination), 1) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(destination))
    _sync_directory(destination.parent)


def copy_verified(source, destination, expected):
    """Copy to private quarantine, verify both sides, then publish by atomic rename."""
    private_directory(destination.parent)
    if (source.is_relative_to(destination) or destination.is_relative_to(source)
            or destination.exists() or destination.is_symlink()):
        raise FileExistsError(destination)
    verify_inventory(source, expected)
    stage = Path(tempfile.mkdtemp(prefix=".quarantine-migration-", dir=destination.parent))
    for name in expected["directories"]:
        (stage / name).mkdir(mode=0o700)
    for name in expected["files"]:
        fd = os.open(stage / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as output, regular_input(source / name) as incoming:
            for block in iter(lambda: incoming.read(1024 * 1024), b""):
                output.write(block)
            output.flush()
            os.fsync(output.fileno())
    verify_inventory(stage, expected)
    verify_inventory(source, expected)
    for name in reversed(expected["directories"]):
        _sync_directory(stage / name)
    _sync_directory(stage)
    _publish_directory(stage, destination)
    verify_inventory(destination, expected)


def published_inventory(contents):
    return {name: file["sha256"] for name, file in contents["files"].items()
            if name.startswith("journal/") and not any(part.startswith(".quarantine")
                                                      for part in name.split("/"))}


def checkpoint(journal, day, support_identity, *, blocked=True):
    """Verify the released prefix and pending decision without publishing anything."""
    history = journal.history(day)
    decision = journal.committed_decide(day)
    if not history or not decision:
        raise ValueError("expected a committed DECIDE after a released prefix")
    rows = journal._artifact(day, "support", support_identity, VERSION)
    validate_support(rows, day, journal.contract)
    opened = journal._receipt(day, "OPEN")
    released = journal._receipt(day, "RELEASE")
    if blocked and (opened or released):
        raise ValueError("blocked checkpoint unexpectedly advanced")
    if opened and (opened[1]["parent"] != decision[0] or opened[1]["payload"]["support"] != support_identity):
        raise ValueError("checkpoint OPEN does not bind preserved support")
    if released and (not opened or released[1]["parent"] != opened[0]
                     or released[1]["payload"]["support"] != support_identity):
        raise ValueError("checkpoint RELEASE does not bind preserved OPEN")
    return {"last_release_date": history[-1]["day"], "last_release": history[-1]["release"],
            "decide_date": day, "decide": decision[0], "availability": decision[1], "support": support_identity}


def open_existing_support(journal, day, identity):
    return journal.open_support(day, lambda: journal._artifact(day, "support", identity, VERSION),
                                expected_support=identity)


def resume_claim(migration, migration_id, commit):
    bindings = ("original_authorization_sha256", "configuration_sha256", "effective_configuration_sha256",
                "source_manifest_sha256", "journal_lineage", "published_inventory_sha256",
                "complete_inventory_sha256", "new_storage_root")
    return {"schema": RESUME, "status": "OWNER_AUTHORIZED", "task": "IR009-S01", "run_id": RUN_ID,
            **{key: migration[key] for key in bindings}, "recovery_implementation_commit": commit,
            "verified_migration_id": migration_id, "migration_receipt_sha256": sha(canonical(migration))}


def validate_resume(claim, migration, migration_id, approval, journal, root, commit):
    if (claim != resume_claim(migration, migration_id, commit)
            or approval["run_id"] != RUN_ID or sha(canonical(approval)) != ORIGINAL_AUTH
            or migration["original_authorization_sha256"] != ORIGINAL_AUTH
            or migration["configuration_sha256"] != approval["configuration_sha256"]
            or migration["source_manifest_sha256"] != approval["source_manifest_sha256"]
            or migration["effective_configuration_sha256"] != journal.lineage["configuration"]
            or migration["journal_lineage"] != journal.root.name or migration["new_storage_root"] != str(root)
            or migration["destination_run"] != str(root / "runs" / RUN_ID)
            or migration["status"] != "COPIED_AND_VERIFIED" or migration["run_id"] != RUN_ID
            or sha(canonical(migration["inventory"])) != migration["complete_inventory_sha256"]
            or sha(canonical(published_inventory(migration["inventory"]))) != migration["published_inventory_sha256"]):
        raise PermissionError("supplemental authority does not bind the preserved run and configuration")


def authorize_resume(args, approval, journal_factory, repo):
    """Called by the historical runner before it accesses historical sources."""
    root = linux_root()
    native_storage(root)
    authorization = private_directory(root / "authorization")
    receipt = Path(args.storage_resume)
    if receipt != authorization / f"{RUN_ID}-resume.json":
        raise PermissionError("unexpected supplemental authorization path")
    with regular_input(receipt) as stream:
        info = os.fstat(stream.fileno())
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600:
            raise PermissionError("supplemental receipt must be private")
        payload = stream.read()
    if sha(payload) != digest(args.storage_resume_sha256):
        raise PermissionError("supplemental authorization pin mismatch")
    claim = strict_json(payload)

    def git(*args):
        # Match the Windows checkout's CRLF conversion without writing Git configuration.
        command = ["git", "--no-optional-locks", "-c", "core.autocrlf=true", "-C", str(repo), *args]
        return subprocess.run(command, check=True, text=True, capture_output=True).stdout.strip()

    if git("status", "--porcelain") or git("symbolic-ref", "--short", "HEAD") != "strategy/iracs":
        raise PermissionError("recovery requires a clean strategy/iracs checkout")
    run = private_directory(private_directory(root / "runs") / RUN_ID)
    journal = journal_factory(run)
    migration_id = digest(claim["verified_migration_id"])
    receipt_root = private_directory(private_directory(root / "recovery") / RUN_ID)
    manifest, rows = read_verified(receipt_root, migration_id, MIGRATION, key_fields=("run_id",))
    if manifest["lineage"] != journal.lineage or len(rows) != 1:
        raise ValueError("migration lineage mismatch")
    migration = rows[0]
    validate_resume(claim, migration, migration_id, approval, journal, root, git("rev-parse", "HEAD"))
    verify_inventory(run, migration["inventory"], allow_extensions=True)
    pinned = migration["checkpoint"]
    if checkpoint(journal, pinned["decide_date"], pinned["support"], blocked=False) != pinned:
        raise ValueError("migrated checkpoint changed")
    return root, journal, pinned
