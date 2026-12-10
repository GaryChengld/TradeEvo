"""Native Windows Standard Research Mode storage and integrity helpers.

Standard Research Mode does not sandbox or constrain child processes. These
helpers check NTFS storage and artifact integrity only.
"""
import ctypes
import hashlib
import os
from pathlib import Path
import stat

from .artifacts import publish, read_verified

FILE_ATTRIBUTE_REPARSE_POINT = 0x400
INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF
MIN_FREE_BYTES = 10 * 1024**3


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


def publish_ntfs(root, records, *, schema, key_fields, lineage):
    """Use the shared write-once publisher after NTFS and volume preflight."""
    root = Path(root)
    ntfs_preflight(root, create=True)
    identity = publish(root, records, schema=schema, key_fields=key_fields, lineage=lineage)
    read_verified(root, identity, schema, key_fields=key_fields)
    return identity
