"""Stand-in deployment trees for the closure tests and the deployment self-test (invented data only, no outcome file).

The registered production layout needs a root-owned tree and a dedicated account, which only the owner can provision. These helpers build the
SAME layout, modes and structure under a private directory, with the current account standing in for both root and the service account. That
exercises every ownership, mode, ancestor, alias, mount, ACL, input and work-area rule of ``s4_deploy.measure_deployment`` on the real
filesystem; what it cannot show is separation between two accounts, which is demonstrated only after the owner provisions the account
(``tools/deploy``). Nothing here is evidence of that separation.
"""
from __future__ import annotations

import copy
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src/python"), str(HERE)]

from iracs import s4_deploy, s4_launcher as L  # noqa: E402

PRODUCTION_ROOT = "/srv/iracs-s4"


def standin_spec(base: Path, *, real: dict | None = None) -> dict:
    """The registered spec re-rooted below ``base``, with the current account as the service account and every root-owned object owned by it
    too; objects that the service must not write carry no owner write bit, as in production."""
    spec = copy.deepcopy(real or L.production_spec())
    root = Path(base) / "srv-iracs-s4"

    def move(path: str) -> str:
        return str(root / Path(path).relative_to(PRODUCTION_ROOT)) if path != PRODUCTION_ROOT else str(root)
    for key in ("deployment_root", "code", "run006", "values", "runs", "work"):
        spec[key] = move(spec[key])
    spec["service_account"] = dict(spec["service_account"], uid=os.geteuid(), gid=os.getegid(), home=move(spec["service_account"]["home"]))
    spec["min_free_bytes"] = 1 << 20
    spec["layout"]["code"]["mode"] = 0o555                    # the account that owns it must not be able to write it (as root-owned code in production)
    return spec


def standin_kwargs() -> dict:
    return {"trusted_owner_uids": (0, os.geteuid()), "check_identity": False, "root_uid": os.geteuid(), "root_gid": os.getegid()}


def build_standin(base: Path, *, inputs: bool = True) -> dict:
    """Create the layout with exact production modes; optional invented input files (decoys, never real data)."""
    spec = standin_spec(base)
    root = Path(spec["deployment_root"])
    root.mkdir(parents=True, mode=0o755, exist_ok=True)
    os.chmod(root, 0o755)
    code = Path(spec["code"])
    code.mkdir(mode=0o755)
    (code / "README").write_text("immutable code stand-in\n")
    os.chmod(code / "README", 0o444)
    os.chmod(code, 0o555)
    inputs_dir = Path(spec["run006"]).parent
    inputs_dir.mkdir(mode=0o750)
    os.chmod(inputs_dir, 0o750)
    for key in ("run006", "values"):
        directory = Path(spec[key])
        directory.mkdir(mode=0o750)
        os.chmod(directory, 0o750)
        if inputs:
            sub = directory / "ledger"
            sub.mkdir(mode=0o700)
            (sub / "decoy-input.json").write_text('{"invented": true}\n')
            os.chmod(sub / "decoy-input.json", 0o440)
            os.chmod(sub, 0o550)
    for key in ("runs", "work"):
        Path(spec[key]).mkdir(mode=0o700)
        os.chmod(spec[key], 0o700)
    home = Path(spec["service_account"]["home"])
    home.mkdir(mode=0o700)
    os.chmod(home, 0o700)
    return spec


def make_removable(base: Path) -> None:
    for dirpath, dirs, files in os.walk(base):
        os.chmod(dirpath, 0o700)
        for name in files:
            try:
                os.chmod(Path(dirpath) / name, 0o600)
            except OSError:
                pass


def remove_standin(base: Path) -> None:
    if Path(base).exists():
        make_removable(base)
        shutil.rmtree(base, ignore_errors=True)
