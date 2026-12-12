"""Safe path resolution for the S4 launcher and verifier (Final Execution Controls, delta audit A04).

A check on a path (``lstat``) followed by an open of the same path leaves a window in which a directory or file can be replaced by a symbolic
link or another file. Here a path is resolved by the kernel in one step, below a root directory whose descriptor is already open:

  * ``openat2(2)`` with ``RESOLVE_BENEATH | RESOLVE_NO_SYMLINKS | RESOLVE_NO_MAGICLINKS`` refuses any ``..``, absolute component, symbolic link or
    magic link anywhere on the path, and returns a descriptor for the object that was resolved;
  * every later test (regular file, size) is made on that descriptor (``fstat``), and the bytes are read from that same descriptor.

Where ``openat2`` is unavailable (older kernel), the same guarantee is built from one ``openat`` per component with ``O_NOFOLLOW`` relative to the
previous descriptor. On Windows there is no such facility; the launcher keeps its ``lstat`` containment check there, and only decoy tests run there.

The root path itself is opened once with ``O_NOFOLLOW`` and then pinned by its descriptor. Ancestors above the root are not pinned: the roots are
fixed by the registered configuration and must be private (owned by the operator, not group or world writable), which ``check_private_root``
enforces. This module is an access-control improvement over path strings, not a substitute for the OS confinement in ``s4_locked``.
"""
from __future__ import annotations

import contextlib
import ctypes
import errno
import os
import stat
import sys
from pathlib import Path

RESOLVE_NO_MAGICLINKS = 0x02
RESOLVE_NO_SYMLINKS = 0x04
RESOLVE_BENEATH = 0x08
SYS_OPENAT2 = 437            # x86-64
O_PATH = getattr(os, "O_PATH", 0o10000000)
_AVAILABLE = sys.platform == "linux"
_libc = ctypes.CDLL(None, use_errno=True) if _AVAILABLE else None


class _OpenHow(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint64), ("mode", ctypes.c_uint64), ("resolve", ctypes.c_uint64)]


def available() -> bool:
    return _AVAILABLE


def check_private_root(root: Path) -> None:
    """A fixed root must be a real directory owned by the running account with no group or other access bit at all (not merely no write bit)
    and no POSIX ACL (closure audit FC-A5: read and search bits were accepted before)."""
    st = os.lstat(root)
    if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode):
        raise OSError(errno.ENOTDIR, f"root is not a real directory: {root}")
    if st.st_uid != os.geteuid() or st.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise PermissionError(errno.EPERM, f"root is not private to the running account: {root}")
    try:
        if any(name in ("system.posix_acl_access", "system.posix_acl_default") for name in os.listxattr(root, follow_symlinks=False)):
            raise PermissionError(errno.EPERM, f"root carries a POSIX ACL: {root}")
    except OSError as exc:
        if exc.errno not in (errno.ENOTSUP, errno.ENODATA):
            raise


def open_root(root: Path) -> int:
    return os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)


def _walk(root_fd: int, rel: str, flags: int) -> int:
    parts = rel.split("/")
    current, opened = root_fd, []
    try:
        for index, part in enumerate(parts):
            last = index == len(parts) - 1
            fd = os.open(part, (flags if last else os.O_RDONLY | os.O_DIRECTORY) | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=current)
            opened.append(fd)
            current = fd
        keep = opened.pop()
        return keep
    finally:
        for fd in opened:
            os.close(fd)


def open_beneath(root_fd: int, rel: str, flags: int = os.O_RDONLY) -> int:
    """Descriptor for ``rel`` strictly below ``root_fd`` (no symbolic link, magic link or escape on the way), or OSError."""
    if not rel or rel.startswith("/") or any(part in ("", ".", "..") for part in rel.split("/")):
        raise OSError(errno.EINVAL, f"not a plain relative path: {rel!r}")
    how = _OpenHow(flags | os.O_CLOEXEC, 0, RESOLVE_BENEATH | RESOLVE_NO_SYMLINKS | RESOLVE_NO_MAGICLINKS)
    fd = _libc.syscall(SYS_OPENAT2, root_fd, os.fsencode(rel), ctypes.byref(how), ctypes.sizeof(how))
    if fd >= 0:
        return fd
    error = ctypes.get_errno()
    if error == errno.ENOSYS:
        return _walk(root_fd, rel, flags)
    raise OSError(error, os.strerror(error), rel)


def stat_beneath(root: Path, rel: str) -> os.stat_result:
    """Metadata of the object ``rel`` resolves to, taken from the resolved descriptor (nothing is read)."""
    root_fd = open_root(root)
    try:
        fd = open_beneath(root_fd, rel, O_PATH)
        try:
            return os.fstat(fd)
        finally:
            os.close(fd)
    finally:
        os.close(root_fd)


def read_beneath(root: Path, rel: str, *, length: int | None = None) -> bytes:
    """Read one regular file below ``root`` through a single resolved descriptor. The size is checked on that descriptor before any byte is read."""
    root_fd = open_root(root)
    try:
        fd = open_beneath(root_fd, rel)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise OSError(errno.EINVAL, f"not a regular file: {rel}")
            if length is not None and st.st_size != length:
                raise OSError(errno.EIO, f"{rel} has {st.st_size} bytes, expected {length}")
            chunks = []
            while chunk := os.read(fd, 1 << 20):
                chunks.append(chunk)
            return b"".join(chunks)
        finally:
            os.close(fd)
    finally:
        os.close(root_fd)


@contextlib.contextmanager
def pinned_root(root: Path):
    fd = open_root(root)
    try:
        yield fd
    finally:
        os.close(fd)
