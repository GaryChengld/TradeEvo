"""Fail-closed runtime inventory for the WSL2 non-root research roles."""
import ctypes
import os
from pathlib import Path
import platform
import sys
from zoneinfo import ZoneInfo



def preflight():
    kernel = platform.release()
    if (sys.platform != "linux" or platform.machine() != "x86_64" or os.geteuid() == 0
            or "microsoft-standard-wsl2" not in kernel.lower()):
        raise RuntimeError("IRACS census roles require non-root x86-64 WSL2")
    distro = platform.freedesktop_os_release()
    if distro.get("ID") != "ubuntu":
        raise RuntimeError("IRACS census roles require Ubuntu")
    from .sandbox import CREATE, LIBC, _checked

    abi = _checked(LIBC.syscall(CREATE, 0, 0, 1))
    if abi < 3 or not hasattr(ctypes.CDLL("libseccomp.so.2"), "seccomp_load"):
        raise RuntimeError("required Linux confinement unavailable")
    ZoneInfo("America/New_York")
    tzdata = Path("/usr/share/zoneinfo/tzdata.zi").read_text(encoding="utf-8").splitlines()[0]
    return {"distribution": distro["PRETTY_NAME"], "kernel": kernel, "python": platform.python_version(),
            "tzdata": tzdata, "uid": os.geteuid(), "gid": os.getegid(), "landlock_abi": abi,
            "seccomp": "libseccomp.so.2", "worker": "read exact staged input; create/write private output"}
