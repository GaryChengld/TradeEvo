"""Kernel confinement for the synthetic support worker on Linux x86-64.

The trusted launcher prepares a single projection and a fresh output folder.
Apply restrictions after importing the worker, before reading role data.
"""
import ctypes as c
import errno
import os
from pathlib import Path
import platform

LIBC = c.CDLL(None, use_errno=True)
LIBC.syscall.restype = c.c_long
CREATE, ADD, RESTRICT = 444, 445, 446
FS_ABI3 = (1 << 15) - 1
READ_FILE = 1 << 2
WRITE_FILE = 1 << 1
MAKE_REG = 1 << 8
TRUNCATE = 1 << 14


class Ruleset(c.Structure):
    _fields_ = [("handled_access_fs", c.c_uint64)]


class PathRule(c.Structure):
    _pack_ = 1
    _fields_ = [("allowed_access", c.c_uint64), ("parent_fd", c.c_int32)]


def _checked(ret):
    if ret < 0:
        error = c.get_errno()
        raise OSError(error, os.strerror(error))
    return ret


def _network_policy():
    # Filter socket creation and socketpair. The launcher passes no inherited
    # sockets or extra descriptors (close_fds=True).
    sec = c.CDLL("libseccomp.so.2", use_errno=True)
    sec.seccomp_init.argtypes = [c.c_uint32]
    sec.seccomp_init.restype = c.c_void_p
    sec.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
    sec.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
    sec.seccomp_load.argtypes = [c.c_void_p]
    sec.seccomp_release.argtypes = [c.c_void_p]
    context = sec.seccomp_init(0x7fff0000)
    if not context:
        raise RuntimeError("cannot initialize seccomp")
    try:
        for name in (b"socket", b"socketpair", b"io_uring_setup", b"ptrace", b"process_vm_readv",
                     b"process_vm_writev", b"pidfd_getfd"):
            number = sec.seccomp_syscall_resolve_name(name)
            if number < 0 or sec.seccomp_rule_add(context, 0x00050000 | errno.EPERM, number, 0) != 0:
                raise RuntimeError("cannot restrict worker syscalls")
        if sec.seccomp_load(context) != 0:
            raise RuntimeError("cannot load worker restrictions")
    finally:
        sec.seccomp_release(context)


def restrict(input_files, output):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("reviewed support confinement requires Linux x86-64")
    if _checked(LIBC.syscall(CREATE, 0, 0, 1)) < 3:
        raise RuntimeError("Landlock ABI 3 required")
    if any(not Path(file).is_file() for file in input_files) or not Path(output).is_dir():
        raise ValueError("bad provisioned role files")
    attr = Ruleset(FS_ABI3)
    fd = _checked(LIBC.syscall(CREATE, c.byref(attr), c.sizeof(attr), 0))
    try:
        for path, rights in [*((file, READ_FILE) for file in input_files),
                             (output, WRITE_FILE | MAKE_REG | TRUNCATE)]:
            parent = os.open(path, os.O_PATH | os.O_CLOEXEC | os.O_NOFOLLOW)
            try:
                rule = PathRule(rights, parent)
                _checked(LIBC.syscall(ADD, fd, 1, c.byref(rule), 0))
            finally:
                os.close(parent)
        _checked(LIBC.prctl(38, 1, 0, 0, 0))  # PR_SET_NO_NEW_PRIVS
        _network_policy()
        _checked(LIBC.syscall(RESTRICT, fd, 0))
    finally:
        os.close(fd)


READ_DIR = 1 << 3
CREATE_ONLY_DIR_RIGHTS = WRITE_FILE | MAKE_REG | TRUNCATE   # no remove, rename, link, mkdir or symlink right is ever granted


def restrict_policy(*, read_files=(), read_dirs=(), write_dirs=()):
    """Landlock (ABI 3) plus the network policy for one locked child (Final Execution Controls).

    ``read_files`` are readable single files, ``read_dirs`` readable directory trees (read and list only), ``write_dirs`` directory trees in
    which files may be created and written but never removed, renamed, linked or replaced by a directory or symbolic link. Every right not
    named is denied, so the child can open nothing else. Rules attach to the opened inode (``O_PATH`` + ``O_NOFOLLOW``), not to a path
    string, so replacing a path afterwards does not move the rule. Call after every import the child needs; imports are file reads.
    """
    if sys_platform() != "linux" or platform.machine() != "x86_64":
        raise RuntimeError("reviewed locked-execution confinement requires Linux x86-64")
    if _checked(LIBC.syscall(CREATE, 0, 0, 1)) < 3:
        raise RuntimeError("Landlock ABI 3 required")
    rules = [(p, READ_FILE, False) for p in read_files] + [(p, READ_FILE | READ_DIR, True) for p in read_dirs] + \
            [(p, CREATE_ONLY_DIR_RIGHTS | READ_DIR, True) for p in write_dirs]
    for path, _rights, directory in rules:
        if directory and not Path(path).is_dir() or not directory and not Path(path).is_file():
            raise ValueError(f"locked policy path is not the expected kind: {path}")
    attr = Ruleset(FS_ABI3)
    fd = _checked(LIBC.syscall(CREATE, c.byref(attr), c.sizeof(attr), 0))
    try:
        for path, rights, _directory in rules:
            parent = os.open(path, os.O_PATH | os.O_CLOEXEC | os.O_NOFOLLOW)
            try:
                rule = PathRule(rights, parent)
                _checked(LIBC.syscall(ADD, fd, 1, c.byref(rule), 0))
            finally:
                os.close(parent)
        _checked(LIBC.prctl(38, 1, 0, 0, 0))  # PR_SET_NO_NEW_PRIVS
        _network_policy()
        _checked(LIBC.syscall(RESTRICT, fd, 0))
    finally:
        os.close(fd)


def sys_platform() -> str:
    import sys
    return sys.platform
