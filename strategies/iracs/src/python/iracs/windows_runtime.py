"""Native Windows Standard Research Mode storage and integrity helpers.

Standard Research Mode does not sandbox or constrain child processes. These
helpers check NTFS storage and artifact integrity only.
"""
import ctypes
import hashlib
import os
from pathlib import Path
import re
import stat
import uuid

from .artifacts import canonical, read_verified, sha, strict_json

FILE_ATTRIBUTE_REPARSE_POINT = 0x400
INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF
MIN_FREE_BYTES = 10 * 1024**3
WINDOWS_MARKER_SCHEMA = "IRACS-WINDOWS-COMMIT-MARKER-0.1"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _kernel32():
    if os.name != "nt":
        raise RuntimeError("native Windows storage backend requires Windows")
    return ctypes.WinDLL("kernel32", use_last_error=True)


def _attributes(path):
    kernel = _kernel32()
    kernel.GetFileAttributesW.argtypes = [ctypes.c_wchar_p]
    kernel.GetFileAttributesW.restype = ctypes.c_uint32
    result = kernel.GetFileAttributesW(str(path))
    if result == INVALID_FILE_ATTRIBUTES:
        raise ctypes.WinError(ctypes.get_last_error())
    return result


def assert_no_reparse_components(path, *, allow_missing=False):
    """Reject junctions/symlinks at every existing path component."""
    path = Path(path)
    if not path.is_absolute() or not path.drive:
        raise ValueError("Windows paths must be absolute drive paths")
    current = Path(path.anchor)
    parts = list(path.parts[1:])
    missing = False
    for index, part in enumerate(parts):
        current = current / part
        if missing:
            continue
        if not current.exists() and not current.is_symlink():
            if allow_missing:
                missing = True
                continue
            raise FileNotFoundError(current)
        if _attributes(current) & FILE_ATTRIBUTE_REPARSE_POINT:
            raise PermissionError(f"reparse point is not allowed in an IRACS path: {current}")
        if index < len(parts) - 1 and not current.is_dir():
            raise NotADirectoryError(current)
    return path


def ntfs_preflight(root, *, create=False, min_free_bytes=MIN_FREE_BYTES):
    """Check canonical local NTFS storage and current-user directory access."""
    root = Path(root)
    assert_no_reparse_components(root, allow_missing=create)
    if create:
        root.mkdir(parents=True, exist_ok=True)
    if not root.is_dir() or root.resolve(strict=True) != root:
        raise PermissionError("artifact root must be an existing canonical directory")

    kernel = _kernel32()
    volume_path = ctypes.create_unicode_buffer(32768)
    kernel.GetVolumePathNameW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
    kernel.GetVolumePathNameW.restype = ctypes.c_int
    if not kernel.GetVolumePathNameW(str(root), volume_path, len(volume_path)):
        raise ctypes.WinError(ctypes.get_last_error())
    fs_name = ctypes.create_unicode_buffer(64)
    serial = ctypes.c_uint32()
    max_component = ctypes.c_uint32()
    flags = ctypes.c_uint32()
    kernel.GetVolumeInformationW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32,
                                              ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint32),
                                              ctypes.POINTER(ctypes.c_uint32), ctypes.c_wchar_p, ctypes.c_uint32]
    kernel.GetVolumeInformationW.restype = ctypes.c_int
    if not kernel.GetVolumeInformationW(volume_path, None, 0, ctypes.byref(serial), ctypes.byref(max_component),
                                        ctypes.byref(flags), fs_name, len(fs_name)):
        raise ctypes.WinError(ctypes.get_last_error())
    if fs_name.value.upper() != "NTFS":
        raise OSError(f"IRACS active artifacts require local NTFS, observed {fs_name.value}")

    free_to_caller = ctypes.c_ulonglong()
    total = ctypes.c_ulonglong()
    free_total = ctypes.c_ulonglong()
    kernel.GetDiskFreeSpaceExW.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulonglong),
                                           ctypes.POINTER(ctypes.c_ulonglong), ctypes.POINTER(ctypes.c_ulonglong)]
    kernel.GetDiskFreeSpaceExW.restype = ctypes.c_int
    if not kernel.GetDiskFreeSpaceExW(str(root), ctypes.byref(free_to_caller), ctypes.byref(total),
                                      ctypes.byref(free_total)):
        raise ctypes.WinError(ctypes.get_last_error())
    if free_to_caller.value < min_free_bytes:
        raise OSError("insufficient free space on the approved NTFS volume")
    if not os.access(root, os.R_OK | os.W_OK | os.X_OK):
        raise PermissionError("current user lacks artifact-root access")
    return {"filesystem": fs_name.value, "volumeSerial": f"{serial.value:08x}",
            "freeBytesForCaller": free_to_caller.value, "root": str(root),
            "runtimeMode": "STANDARD_RESEARCH_MODE_NO_OS_ENFORCED_FILESYSTEM_ISOLATION"}


def ntfs_inventory(root):
    """Hash a complete tree while rejecting reparse points and multiply-linked files."""
    root = Path(root)
    if root.resolve(strict=True) != root or not root.is_dir():
        raise ValueError("inventory root must be a canonical directory")
    directories, files = [], {}

    def walk(directory):
        for entry in sorted(os.scandir(directory), key=lambda item: item.name):
            path = Path(entry.path)
            attrs = _attributes(path)
            if attrs & FILE_ATTRIBUTE_REPARSE_POINT:
                raise PermissionError(f"reparse point in artifact inventory: {path}")
            # DirEntry.stat may report st_nlink=0 on Windows even for ordinary
            # NTFS files. Path.stat uses the opened file metadata needed here.
            info = path.stat(follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                directories.append(path.relative_to(root).as_posix())
                walk(path)
            elif stat.S_ISREG(info.st_mode):
                if info.st_nlink != 1:
                    raise PermissionError(f"hard-linked artifact is not accepted: {path}")
                digest = hashlib.sha256()
                with open(path, "rb") as stream:
                    before = os.fstat(stream.fileno())
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                    after = os.fstat(stream.fileno())
                if (before.st_ino, before.st_size, before.st_mtime_ns) != \
                        (after.st_ino, after.st_size, after.st_mtime_ns):
                    raise OSError(f"artifact changed while inventory was hashing it: {path}")
                files[path.relative_to(root).as_posix()] = {"bytes": after.st_size,
                                                              "sha256": digest.hexdigest()}
            else:
                raise ValueError(f"unsupported artifact entry: {path}")

    walk(root)
    return {"directories": sorted(directories), "files": files}


def verify_ntfs_inventory(root, expected):
    observed = ntfs_inventory(root)
    if observed != expected:
        raise ValueError("native Windows artifact inventory mismatch")
    return observed


class UncommittedPublicationError(ValueError):
    pass


class ConflictingCommitMarkersError(ValueError):
    pass


def _payload(records, schema, key_fields, lineage):
    if not schema or not key_fields or len(set(key_fields)) != len(key_fields):
        raise ValueError("missing schema or invalid key")
    checked = []
    for row in records:
        if row.get("schema") != schema:
            raise ValueError("record schema mismatch")
        key = tuple(row[name] for name in key_fields)
        if any(type(value) not in (str, int) or value == "" for value in key):
            raise ValueError("invalid or missing semantic key")
        checked.append((key, canonical(row)))
    checked.sort(key=lambda item: item[0])
    if len({key for key, _ in checked}) != len(checked):
        raise ValueError("duplicate semantic identity")
    rows = b"".join(value for _, value in checked)
    manifest = canonical({"schema": "IRACS-MANIFEST-0.1", "recordSchema": schema,
                          "keyFields": list(key_fields), "rowsSha256": sha(rows),
                          "bytes": len(rows), "count": len(checked), "lineage": lineage})
    return sha(manifest), manifest, rows


def _marker_dir(root, identity):
    return Path(root) / ".iracs-commits" / identity


def _read_marker_artifact(root, identity, schema=None, key_fields=None):
    root = Path(root)
    marker_root = _marker_dir(root, identity)
    markers = sorted(marker_root.glob("commit-*.json")) if marker_root.is_dir() else []
    claims = []
    decoded = []
    for marker_path in markers:
        assert_no_reparse_components(marker_path)
        match = re.fullmatch(r"commit-([0-9a-f]{32})-([0-9a-f]{64})\.json", marker_path.name)
        if not match:
            raise ValueError(f"unrecognized marker filename: {marker_path}")
        raw = marker_path.read_bytes()
        if sha(raw) != match.group(2):
            # An interrupted exclusive-create marker is uncommitted. A marker
            # whose own filename digest verifies but whose payload is invalid
            # is a committed-integrity failure below.
            continue
        marker = strict_json(raw)
        if canonical(marker) != raw:
            raise ValueError("commit marker is not canonical")
        expected_fields = {"schema", "artifactIdentity", "attemptId", "attemptPath",
                           "manifestSha256", "rowsSha256", "recordSchema", "keyFields"}
        if set(marker) != expected_fields or marker["schema"] != WINDOWS_MARKER_SCHEMA:
            raise ValueError("unsupported commit marker schema")
        if marker["artifactIdentity"] != identity or marker["attemptId"] != match.group(1):
            raise ValueError("commit marker identity mismatch")
        if (type(marker["keyFields"]) is not list or not marker["keyFields"]
                or any(type(field) is not str for field in marker["keyFields"])
                or len(set(marker["keyFields"])) != len(marker["keyFields"])
                or not _HEX64.fullmatch(marker["rowsSha256"])):
            raise ValueError("invalid marker key or row digest")
        expected_path = f".iracs-attempts/{identity}/{marker['attemptId']}"
        if marker["attemptPath"] != expected_path or marker["manifestSha256"] != identity:
            raise ValueError("commit marker path or manifest identity mismatch")
        claims.append((marker["manifestSha256"], marker["rowsSha256"], marker["recordSchema"],
                       tuple(marker["keyFields"])))
        decoded.append((marker_path, marker))
    if len(set(claims)) > 1:
        raise ConflictingCommitMarkersError(f"conflicting valid commit markers for {identity}")
    if not decoded:
        raise UncommittedPublicationError(f"no complete marker-backed publication for {identity}")

    # Marker-backed and legacy content-addressed records may coexist during
    # migration. Both must describe the same immutable artifact.
    results = []
    for marker_path, marker in decoded:
        if schema is not None and marker["recordSchema"] != schema:
            raise ValueError("marker record schema differs from requested schema")
        if key_fields is not None and list(key_fields) != marker["keyFields"]:
            raise ValueError("marker key fields differ from requested keys")
        attempt = root / marker["attemptPath"]
        assert_no_reparse_components(attempt)
        manifest_bytes = (attempt / "manifest.json").read_bytes()
        rows_bytes = (attempt / "records.jsonl").read_bytes()
        if sha(manifest_bytes) != marker["manifestSha256"] or sha(rows_bytes) != marker["rowsSha256"]:
            raise ValueError("marker-backed payload hash mismatch")
        manifest = strict_json(manifest_bytes)
        manifest_fields = {"schema", "recordSchema", "keyFields", "rowsSha256", "bytes", "count", "lineage"}
        if (set(manifest) != manifest_fields or canonical(manifest) != manifest_bytes
                or manifest.get("schema") != "IRACS-MANIFEST-0.1"
                or manifest.get("recordSchema") != marker["recordSchema"]
                or manifest.get("keyFields") != marker["keyFields"]
                or manifest.get("rowsSha256") != marker["rowsSha256"]):
            raise ValueError("marker-backed manifest mismatch")
        rows = [strict_json(line) for line in rows_bytes.splitlines()]
        keys = [tuple(row[field] for field in marker["keyFields"]) for row in rows]
        if (len(rows) != manifest.get("count") or len(rows_bytes) != manifest.get("bytes")
                or rows_bytes != b"".join(canonical(row) for row in rows)
                or keys != sorted(set(keys)) or any(row.get("schema") != marker["recordSchema"] for row in rows)):
            raise ValueError("marker-backed records are invalid")
        results.append((manifest, rows))
    if len({(canonical(manifest), tuple(canonical(row) for row in rows))
            for manifest, rows in results}) != 1:
        raise ConflictingCommitMarkersError(f"valid markers resolve to different payloads for {identity}")
    result = results[0]
    legacy = root / identity
    if legacy.exists():
        legacy_result = read_verified(root, identity, result[0]["recordSchema"],
                                      key_fields=result[0]["keyFields"])
        if (canonical(legacy_result[0]), [canonical(row) for row in legacy_result[1]]) != \
                (canonical(result[0]), [canonical(row) for row in result[1]]):
            raise ConflictingCommitMarkersError("legacy and marker-backed artifacts conflict")
    return result


def read_ntfs_verified(root, identity, schema, *, key_fields=None):
    """Read either a compatible legacy artifact or a verified Windows commit-marker artifact."""
    legacy = Path(root) / identity
    marker_root = _marker_dir(root, identity)
    has_markers = marker_root.is_dir() and any(marker_root.glob("commit-*.json"))
    if legacy.is_dir():
        legacy_result = read_verified(root, identity, schema, key_fields=key_fields)
        if not has_markers:
            return legacy_result
        marker_result = _read_marker_artifact(root, identity, schema, key_fields)
        if (canonical(legacy_result[0]), [canonical(row) for row in legacy_result[1]]) != \
                (canonical(marker_result[0]), [canonical(row) for row in marker_result[1]]):
            raise ConflictingCommitMarkersError("legacy and marker-backed artifacts conflict")
        return legacy_result
    return _read_marker_artifact(root, identity, schema, key_fields)


def _write_exclusive(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def _publish_ntfs_attempt(root, identity, manifest, rows):
    attempt_id = uuid.uuid4().hex
    relative = f".iracs-attempts/{identity}/{attempt_id}"
    attempt = root / relative
    assert_no_reparse_components(attempt, allow_missing=True)
    attempt.mkdir(parents=True, exist_ok=False)
    _write_exclusive(attempt / "records.jsonl", rows)
    _write_exclusive(attempt / "manifest.json", manifest)
    # Verify the completed payload before making its marker visible.
    if sha((attempt / "manifest.json").read_bytes()) != identity:
        raise ValueError("staged manifest identity mismatch")
    if sha((attempt / "records.jsonl").read_bytes()) != strict_json(manifest)["rowsSha256"]:
        raise ValueError("staged rows identity mismatch")
    marker = {"schema": WINDOWS_MARKER_SCHEMA, "artifactIdentity": identity,
              "attemptId": attempt_id, "attemptPath": relative,
              "manifestSha256": identity, "rowsSha256": strict_json(manifest)["rowsSha256"],
              "recordSchema": strict_json(manifest)["recordSchema"],
              "keyFields": strict_json(manifest)["keyFields"]}
    marker_bytes = canonical(marker)
    marker_hash = sha(marker_bytes)
    marker_path = _marker_dir(root, identity) / f"commit-{attempt_id}-{marker_hash}.json"
    assert_no_reparse_components(marker_path, allow_missing=True)
    _write_exclusive(marker_path, marker_bytes)
    return attempt_id


def publish_ntfs(root, records, *, schema, key_fields, lineage):
    """Write a Windows artifact via immutable payload attempts and exclusive commit markers."""
    root = Path(root)
    ntfs_preflight(root, create=True)
    identity, manifest, rows = _payload(records, schema, key_fields, lineage)
    try:
        existing = read_ntfs_verified(root, identity, schema, key_fields=key_fields)
    except UncommittedPublicationError:
        existing = None
    if existing is not None:
        if (canonical(existing[0]) != manifest or b"".join(canonical(row) for row in existing[1]) != rows):
            raise ConflictingCommitMarkersError("existing artifact identity resolves to different content")
        return identity
    # Legacy compatibility: an existing artifact identity is validated and
    # returned without copying it into the marker store.
    legacy = root / identity
    if legacy.is_dir():
        existing = read_verified(root, identity, schema, key_fields=key_fields)
        if canonical(existing[0]) != manifest or b"".join(canonical(row) for row in existing[1]) != rows:
            raise ConflictingCommitMarkersError("legacy artifact conflicts with requested payload")
        return identity
    _publish_ntfs_attempt(root, identity, manifest, rows)
    read_ntfs_verified(root, identity, schema, key_fields=key_fields)
    return identity


def publish_geometry_ntfs(root, records, *, lineage):
    """Validate C-S2 geometry records, then publish through the Windows marker protocol."""
    from .package_c import GEOMETRY_FIELDS, GEOMETRY_SCHEMA, normalize_geometry_record
    checked = [normalize_geometry_record(row) for row in records]
    if any(set(row) != GEOMETRY_FIELDS or row.get("schema") != GEOMETRY_SCHEMA for row in checked):
        raise ValueError("geometry schema mismatch or prohibited field")
    return publish_ntfs(root, checked, schema=GEOMETRY_SCHEMA,
                        key_fields=("day", "minute", "side"), lineage=lineage)


def begin_ntfs_attempt_for_test(root, records, *, schema, key_fields, lineage, stop_before_marker=False):
    """Internal synthetic fault-injection hook; never used by the production runner."""
    root = Path(root)
    identity, manifest, rows = _payload(records, schema, key_fields, lineage)
    attempt_id = uuid.uuid4().hex
    relative = f".iracs-attempts/{identity}/{attempt_id}"
    attempt = root / relative
    attempt.mkdir(parents=True, exist_ok=False)
    _write_exclusive(attempt / "records.jsonl", rows)
    _write_exclusive(attempt / "manifest.json", manifest)
    if not stop_before_marker:
        _publish_marker(root, identity, attempt_id, relative, manifest)
    return identity


def _publish_marker(root, identity, attempt_id, relative, manifest):
    parsed = strict_json(manifest)
    marker_bytes = canonical({"schema": WINDOWS_MARKER_SCHEMA, "artifactIdentity": identity,
                              "attemptId": attempt_id, "attemptPath": relative,
                              "manifestSha256": identity, "rowsSha256": parsed["rowsSha256"],
                              "recordSchema": parsed["recordSchema"], "keyFields": parsed["keyFields"]})
    marker_path = _marker_dir(root, identity) / f"commit-{attempt_id}-{sha(marker_bytes)}.json"
    assert_no_reparse_components(marker_path, allow_missing=True)
    _write_exclusive(marker_path, marker_bytes)


def ntfs_publication_inventory(root):
    """Return a complete filesystem inventory plus verified commits and retained incomplete attempts."""
    root = Path(root)
    snapshot = ntfs_inventory(root)
    committed, uncommitted = [], []
    publication_roots = []
    all_directories = [root]
    for current, dirs, _files in os.walk(root, followlinks=False):
        current_path = Path(current)
        dirs[:] = [name for name in dirs if not (current_path / name).is_symlink()]
        all_directories.extend(current_path / name for name in dirs)
    for candidate in all_directories:
        has_publication_dirs = ((candidate / ".iracs-commits").is_dir() or
                                (candidate / ".iracs-attempts").is_dir())
        # Legacy publication roots have no marker/attempt directories. Detect
        # them by their content-addressed children so original date partitions
        # and preflight artifacts remain part of the complete inventory.
        has_legacy_artifact = False
        try:
            if candidate.name not in (".iracs-commits", ".iracs-attempts"):
                for child in candidate.iterdir():
                    if child.is_dir() and _HEX64.fullmatch(child.name):
                        has_legacy_artifact = True
                        break
        except (PermissionError, OSError):
            raise
        if has_publication_dirs or has_legacy_artifact:
            publication_roots.append(candidate)
    for publication_root in sorted(set(publication_roots)):
        local = publication_root.relative_to(root).as_posix()
        local = "." if local == "." else local
        marker_root = publication_root / ".iracs-commits"
        marker_ids = set()
        attempts_with_valid_markers = {}
        if marker_root.is_dir():
            for identity_dir in sorted(marker_root.iterdir()):
                identity = identity_dir.name
                if not identity_dir.is_dir() or not _HEX64.fullmatch(identity):
                    uncommitted.append({"path": identity_dir.relative_to(root).as_posix(), "reason": "UNRECOGNIZED_MARKER_DIRECTORY"})
                    continue
                marker_paths = sorted(identity_dir.glob("commit-*.json"))
                valid_marker_attempts = set()
                for path in marker_paths:
                    match = re.fullmatch(r"commit-([0-9a-f]{32})-([0-9a-f]{64})\.json", path.name)
                    raw = path.read_bytes()
                    if match and sha(raw) == match.group(2):
                        valid_marker_attempts.add(match.group(1))
                    else:
                        uncommitted.append({"path": path.relative_to(root).as_posix(),
                                            "reason": "INCOMPLETE_OR_CORRUPT_MARKER"})
                attempts_with_valid_markers[identity] = valid_marker_attempts
                try:
                    manifest, _ = _read_marker_artifact(publication_root, identity)
                except UncommittedPublicationError:
                    continue
                committed.append({"root": local, "identity": identity, "protocol": WINDOWS_MARKER_SCHEMA,
                                  "recordSchema": manifest["recordSchema"], "markerCount": len(valid_marker_attempts)})
                marker_ids.add(identity)
        # Legacy artifacts remain readable and are reported as committed.
        for child in sorted(publication_root.iterdir()):
            if child.is_dir() and _HEX64.fullmatch(child.name):
                manifest_path, rows_path = child / "manifest.json", child / "records.jsonl"
                if not manifest_path.is_file() or not rows_path.is_file():
                    raise ValueError(f"incomplete content-addressed legacy artifact at {child}")
                legacy_manifest_raw = manifest_path.read_bytes()
                legacy_manifest = strict_json(legacy_manifest_raw)
                if (canonical(legacy_manifest) != legacy_manifest_raw or
                        legacy_manifest.get("schema") != "IRACS-MANIFEST-0.1" or
                        type(legacy_manifest.get("recordSchema")) is not str):
                    raise ValueError(f"invalid legacy manifest at {child}")
                manifest, _ = read_ntfs_verified(publication_root, child.name,
                                                  legacy_manifest["recordSchema"],
                                                  key_fields=legacy_manifest.get("keyFields"))
                if child.name in marker_ids:
                    for item in committed:
                        if item["root"] == local and item["identity"] == child.name:
                            item["protocol"] = "IRACS-MANIFEST-0.1-LEGACY+" + WINDOWS_MARKER_SCHEMA
                            break
                else:
                    committed.append({"root": local, "identity": child.name,
                                      "protocol": "IRACS-MANIFEST-0.1-LEGACY",
                                      "recordSchema": manifest["recordSchema"], "markerCount": 0})
        attempts_root = publication_root / ".iracs-attempts"
        if attempts_root.is_dir():
            for artifact_dir in sorted(attempts_root.iterdir()):
                for attempt in sorted(artifact_dir.iterdir()) if artifact_dir.is_dir() else []:
                    artifact_identity = artifact_dir.name
                    attempt_id = attempt.name
                    has_marker = attempt_id in attempts_with_valid_markers.get(artifact_identity, set())
                    if not has_marker:
                        uncommitted.append({"path": attempt.relative_to(root).as_posix(), "reason": "NO_COMMIT_MARKER"})
    for current, dirs, _files in os.walk(root, followlinks=False):
        for name in dirs:
            child = Path(current) / name
            if name.startswith(".quarantine-") or name == "quarantine":
                uncommitted.append({"path": child.relative_to(root).as_posix(), "reason": "RETAINED_QUARANTINE"})
    committed.sort(key=lambda x: (x["identity"], x["protocol"]))
    uncommitted.sort(key=lambda x: (x["path"], x["reason"]))
    return {"filesystem": snapshot, "committedArtifacts": committed,
            "uncommittedAttempts": uncommitted, "protocol": WINDOWS_MARKER_SCHEMA}
