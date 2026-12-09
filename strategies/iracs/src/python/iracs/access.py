"""Trusted-provisioning checks. This module is not an OS security boundary."""
from pathlib import Path
import re
import stat

from .artifacts import sha, strict_json
from .support import read_validity

DATE_FILE = re.compile(r"\d{4}-\d{2}-\d{2}\.json")


def read_support_projection(root, requested, expected_dates, approved_digests, *, open_session):
    if (not isinstance(requested, str) or not DATE_FILE.fullmatch(requested)
            or requested not in approved_digests or requested[:-5] not in expected_dates
            or requested[:-5] != open_session):
        raise PermissionError("projection path or phase denied")
    root = Path(root).absolute()
    path = root / requested
    for item in (*reversed(root.parents), root, path):
        info = item.lstat()
        if item.is_symlink() or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
            raise PermissionError("linked or redirected input denied")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise PermissionError("projection is not a singly linked file")
    with path.open("rb") as stream:
        import os
        if not os.path.samestat(before, os.fstat(stream.fileno())):
            raise PermissionError("projection changed while opening")
        payload = stream.read()
    if sha(payload) != approved_digests[requested]:
        raise PermissionError("projection bytes do not match approved identity")
    obj = strict_json(payload)
    if not isinstance(obj, dict) or obj.get("day") != open_session:
        raise PermissionError("projection session mismatch")
    return read_validity(obj, expected_dates)
