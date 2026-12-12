"""IR011-S4 shared operations lock (closeout AC-A1, AC-A3): refresh, preflight, launch and recovery never overlap.

One root-owned lock file, ``/run/lock/iracs-s4-operations.lock`` (mode 0644, created by the owner's root scripts). Every operation takes an
exclusive, non-blocking ``flock`` on it: the owner's checkout refresh (``flock -n`` in the shell script, the same kernel lock), and the service
account's preflight, authorized launch and recovery (this module). A busy lock REFUSES the operation immediately; nothing waits, nothing
overlaps. The kernel drops the lock when the holder dies, so a crash never leaves a stale lock.

The lock file is a trust anchor and is checked as one: it is opened without following links, must be a regular file owned by root and not
writable by group or other (the service account can lock it but cannot replace or edit it), and a missing file refuses the operation (the owner's
scripts create it; the service account cannot).

Scope (the registered trust model): root and the owner's escalation are trusted and are the only writers of this file. This is mutual exclusion
between the registered operations, not a defence against a hostile root.
"""
from __future__ import annotations

import os
import stat
from contextlib import contextmanager
from typing import Iterator

try:
    import fcntl
except ImportError:                       # pragma: no cover (Windows: the operations that need the lock run only on Linux)
    fcntl = None

LOCK_PATH = "/run/lock/iracs-s4-operations.lock"
REQUIRE_ROOT_OWNER = True              # tests stand a private file in for the root-owned lock; production never changes this
_HELD: dict[str, int] = {}                # lock path -> nesting depth in this process (one operation may call another that also locks)


class OperationsLockError(RuntimeError):
    """The operations lock is absent, not trustworthy, or held by another operation. The requested operation did not start."""


@contextmanager
def operations_lock(purpose: str, *, path: str | None = None, require_root_owner: bool = True) -> Iterator[None]:
    if fcntl is None:
        raise OperationsLockError("the operations lock needs Linux")
    target = path or LOCK_PATH
    if _HELD.get(target):                 # this operation already holds the lock: a nested step of the same operation, not a second operation
        _HELD[target] += 1
        try:
            yield
        finally:
            _HELD[target] -= 1
        return
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(target, flags)
    except FileNotFoundError:
        raise OperationsLockError(f"{purpose}: the operations lock {target} does not exist (the owner's root script creates it)") from None
    except OSError as exc:
        raise OperationsLockError(f"{purpose}: the operations lock {target} cannot be opened safely: {exc.strerror or exc}") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or (require_root_owner and info.st_uid != 0) or info.st_mode & 0o022:
            raise OperationsLockError(f"{purpose}: the operations lock is not a root-owned regular file closed to group and other writers")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise OperationsLockError(f"{purpose}: another operation (refresh, preflight, launch or recovery) holds the operations lock") from None
        _HELD[target] = 1
        try:
            yield
        finally:
            _HELD.pop(target, None)
    finally:
        os.close(fd)                      # closing the descriptor releases the lock
